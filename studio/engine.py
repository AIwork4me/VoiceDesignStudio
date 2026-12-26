"""Local, single GPU batch. Run in a fresh process so model switches release HIP."""

import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

from .narration import paragraphs, pause_samples
from .runtime import (
    capture_backend,
    gpu_model,
    load,
    rewrite,
    save,
    selected_backend,
    sha,
)

HERE = Path(__file__).resolve().parent.parent
ROOT = Path(os.getenv("VDS_HOME", HERE / "voice_assets")).resolve()
MEDIA = ROOT / "media"
MODELS = Path(os.getenv("VDS_MODELS", HERE / ".models")).resolve()
REVS = {
    "VoiceDesign": "5ecdb67327fd37bb2e042aab12ff7391903235d3",
    "Base": "fd4b254389122332181a7c3db7f27e918eec64e3",
}
IDS = {k: "Qwen/Qwen3-TTS-12Hz-1.7B-" + k for k in REVS}
EXAMPLE = load(HERE / "studio" / "example.json")
DICT = EXAMPLE["dictionary"]
TERMS = [
    *DICT["replacements"],
    *DICT["verified_passthrough"],
    *DICT["verified_prosody_rules"],
]


def uid():
    return secrets.token_hex(12)


def hash_text(s):
    return hashlib.sha256(s.encode()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def label(s):
    require(isinstance(s, str) and s.strip(), "请填写非空文本")
    return s


def unique(pairs):
    data = {}
    for k, v in pairs:
        require(label(k) not in data, "重复字段 " + k)
        data[k] = v
    return data


def parse(raw):
    return json.loads(
        raw,
        object_pairs_hook=unique,
        parse_constant=lambda x: require(False, "非法数字"),
    )


def rules(d):
    require(isinstance(d, dict) and d, "需要非空发音词典")

    def mapping(obj):
        require(isinstance(obj, dict), "词典格式有误")
        return {label(k): label(v) for k, v in obj.items()}

    if not d.keys() & DICT.keys():
        return mapping(d)
    required = {
        "version",
        "strategy",
        "validated_voice",
        "preserve_subtitle_original",
        "replacements",
        "verified_passthrough",
        "verified_prosody_rules",
    }
    require(
        required <= d.keys() <= DICT.keys()
        and d["strategy"] == "minimal_correction"
        and d["preserve_subtitle_original"] is True
        and d.get("validation_level", "human_listening") == "human_listening",
        "只接受已确认的平面映射或 minimal_correction 词典",
    )
    label(d["version"])
    label(d["validated_voice"])
    for k in d:
        if k.endswith("_alternatives"):
            require(isinstance(d[k], dict), "候选格式错误")
            for v in d[k].values():
                require(
                    isinstance(v, list) and all(label(x) for x in v), "候选格式错误"
                )
    keep = d["verified_passthrough"]
    require(isinstance(keep, list), "直读列表格式错误")
    a, b = mapping(d["replacements"]), mapping(d["verified_prosody_rules"])
    result = a | b | {label(t): t for t in keep}
    require(len(result) == len(a) + len(b) + len(keep) > 0, "词典规则重复或为空")
    return result


def spec(text, d):
    spoken, hits = rewrite(label(text), rules(d))
    return dict(display_text=text, spoken_text=spoken, hits=hits, dictionary=d)


def path(id, ext=".wav"):
    require(isinstance(id, str) and re.fullmatch("[a-f0-9]{24}", id), "声音编号无效")
    return MEDIA / (id + ext)


def verify(r):
    p = path(r["id"])
    require(
        p.is_file() and sha(p) == r["sha256"],
        "原始 WAV 缺失或校验失败，请恢复备份或重新生成",
    )
    return p


def defaults(kind="VoiceDesign"):
    return load(MODELS / REVS[kind] / "generation_config.json", {})


def inspect_audio(p):
    import numpy as np
    import soundfile as sf

    a, sr = sf.read(p)
    require(
        sf.info(p).format == "WAV"
        and a.ndim == 1
        and len(a) == sf.info(p).frames
        and len(a) > 0
        and np.isfinite(a).all(),
        "WAV 解码失败",
    )
    rms = float(np.mean(a * a) ** 0.5)
    clipped = float(np.mean(abs(a) >= 0.9999))
    require(rms > 0.0005 and clipped < 0.01, "音频静音或明显削波，请重试")
    return dict(
        sha256=sha(p),
        rate=sr,
        samples=len(a),
        seconds=len(a) / sr,
        channels=1,
        finite=True,
        rms=rms,
        clipped=clipped,
        peak=float(abs(a).max()),
    )


def record(samples, sr):
    import numpy as np
    import soundfile as sf

    require(np.isfinite(samples).all(), "音频出现非有限值")
    id = uid()
    p = path(id)
    tmp = path(id, ".tmp")
    sf.write(tmp, samples, sr, format="WAV", subtype="FLOAT")
    info = inspect_audio(tmp)
    tmp.rename(p)
    return dict(id=id, **info)


def pcm_hash(samples):
    import numpy as np

    return hashlib.sha256(
        np.ascontiguousarray(samples, dtype="<f4").tobytes()
    ).hexdigest()


def compare_original(source, digest, rate):
    """Compare the original float samples, independent of WAV headers and listen copies."""
    import soundfile as sf

    try:
        samples, sr = sf.read(verify(source), dtype="float32")
    except (OSError, ValueError, RuntimeError):
        return "unavailable"
    return (
        "identical"
        if rate == sr and samples.ndim == 1 and pcm_hash(samples) == digest
        else "different"
    )


def normalize(r):
    ff = (
        str(HERE / ".tools" / "ffmpeg.exe")
        if (HERE / ".tools" / "ffmpeg.exe").exists()
        else shutil.which("ffmpeg")
    )

    def run(*args):
        return subprocess.run(
            [ff, "-nostats", "-i", path(r["id"]), "-af", *args],
            capture_output=True,
            check=True,
        ).stderr

    loud = float(
        re.findall(rb"I:\s+([\d.-]+) LUFS", run("ebur128", "-f", "null", "-"))[-1]
    )
    out = path(r["id"], ".listen.wav")
    run(f"volume={-18 - loud}dB,alimiter=limit=0.78:level=false:latency=true", out)
    info = inspect_audio(out)
    require(info["samples"] == r["samples"], "试听副本长度变化")
    return info


@contextmanager
def engine_session(kind, ref=None, *, accelerate=True):
    MEDIA.mkdir(parents=True, exist_ok=True)
    report = ROOT / (kind + ".json")
    model = gpu_model(REVS[kind], report, MODELS)
    # Encode Base ICL on the official path before any asynchronous graph or
    # decoder setup. Keep a single shared prompt for the batch.
    host = load(report)
    prompt = prepare_prompt(model, ref, host) if ref else None
    with selected_backend(model, REVS[kind], accelerate=accelerate) as selection:
        # Trace the selected implementation, including its official retry.
        talker = model.model.talker
        original = talker.generate
        try:
            yield Engine(kind, ref, model, host, selection, prompt)
        finally:
            talker.generate = original


def prepare_prompt(model, ref, host):
    import torch

    require(
        ref["host"]["revision"] == REVS["VoiceDesign"],
        "参考模型 revision 不兼容",
    )
    start = time.perf_counter()
    prompt = model.create_voice_clone_prompt(
        ref_audio=str(verify(ref)),
        ref_text=label(ref["transcript"]),
        x_vector_only_mode=False,
    )
    torch.cuda.synchronize()
    host.update(
        icl=True,
        prompt_s=time.perf_counter() - start,
        ref_sha=ref["sha256"],
        ref_text_sha=hash_text(ref["transcript"]),
    )
    return prompt


class Engine:
    def __init__(self, kind, ref, model, host, selection, prompt):
        self.kind = kind
        self.model = model
        self.host = host
        self.selection = selection
        talker = self.model.model.talker
        self.host.update(
            model=IDS[kind],
            attention=talker.config._attn_implementation,
            precision=str(next(talker.parameters()).dtype),
            context=talker.config.max_position_embeddings,
        )
        original = talker.generate

        def traced(**kw):
            n = kw["inputs_embeds"].shape[1]
            require(
                n + kw["max_new_tokens"] <= self.host["context"],
                f"输入已保存。上下文 {n} + 生成预算 {kw['max_new_tokens']} 超过 {self.host['context']} tokens，请缩短或分段",
            )
            out = original(**kw)
            self.trace.update(
                input_tokens=n,
                generated_tokens=out.sequences.shape[-1],
                eos=out.sequences[0, -1].item() == talker.config.codec_eos_token_id,
                device=str(out.sequences.device),
                effective={k: v for k, v in kw.items() if k in defaults(kind)},
            )
            return out

        talker.generate = traced
        self.ref = ref
        self.prompt = prompt

    def generate(self, s):
        import torch

        cfg = s["params"].copy()
        torch.manual_seed(s["seed"])
        torch.cuda.reset_peak_memory_stats()
        t = time.perf_counter()
        text = s["spoken_text"]
        self.trace = {}
        with capture_backend(self.selection, self.trace):
            if self.ref:
                require(
                    text.strip() != self.ref["transcript"].strip(),
                    "请用与参考录音不同的新文案",
                )
                wavs, sr = self.model.generate_voice_clone(
                    text=text, voice_clone_prompt=self.prompt, **cfg
                )
            else:
                label(s["description"])
                wavs, sr = self.model.generate_voice_design(
                    text=text, instruct=s["description"], **cfg
                )
                self.trace["instruct_sha256"] = hash_text(s["description"])
        torch.cuda.synchronize()
        elapsed = time.perf_counter() - t
        self.trace["pcm_f32_sha256"] = pcm_hash(wavs[0])
        if s.get("compare_to"):
            self.trace["original_match"] = compare_original(
                s["compare_to"], self.trace["pcm_f32_sha256"], sr
            )
        qtt = self.trace["qtt"]
        if qtt.get("profile") == "860m-f4-v2" and qtt["actual"] == "full_graph":
            # The 12 Hz decoder sees the reference before it is trimmed.
            code = self.prompt[0].ref_code if self.prompt else None
            prefix = len(code) if code is not None else 0
            qtt["decoder_frames"] = prefix + self.trace["generated_tokens"] - 1
            qtt["target_convs"] = 8 * ((qtt["decoder_frames"] + 299) // 300)
        self.model.check_device()
        r = record(wavs[0], sr)
        r.update(
            s,
            host=self.host,
            trace=self.trace,
            elapsed=elapsed,
            rtf=elapsed / r["seconds"],
            speed=r["seconds"] / elapsed,
            peak_allocated=torch.cuda.max_memory_allocated(),
            peak_reserved=torch.cuda.max_memory_reserved(),
            created=time.time(),
            review="PENDING_HUMAN",
        )
        if not self.ref:
            try:
                r["listen"] = normalize(r)
            except Exception as exc:
                r["listen_error"] = str(exc)
        save(path(r["id"], ".json"), r)
        print(r["id"], r["seconds"], elapsed, self.trace, flush=True)
        require(
            self.trace["eos"],
            "未检测到结束标记，疑似截断。请缩短或按段重试。记录 " + r["id"],
        )
        return r


def generate_items(m, folder, job, stage, checkpoint):
    for i, item in enumerate(job["items"]):
        checkpoint()
        stage(f"正在生成{job['title']} {i + 1}/{len(job['items'])}")
        if item.get("segment"):
            import numpy as np
            import soundfile as sf

            pieces = paragraphs(item["display_text"])
            require(len(pieces) > 1, "请用换行标出自然段")
            parts, waves = [], []
            cursor = 0
            for n, t in enumerate(pieces):
                checkpoint()
                stage(f"按段合成 {n + 1}/{len(pieces)}")
                p = m.generate(item | spec(t, item["dictionary"]) | dict(segment=False))
                rate = p["rate"]
                require(not parts or parts[0]["rate"] == rate, "分段采样率不一致")
                gap = pause_samples(n, len(pieces), rate)
                if gap:
                    waves.append(np.zeros(gap, dtype=np.float32))
                p.update(start_sample=cursor + gap, pause_samples=gap)
                parts.append(p)
                wave, _ = sf.read(verify(p), dtype="float32")
                waves.append(wave)
                cursor += gap + len(wave)
            r = record(np.concatenate(waves), parts[0]["rate"]) | item
            r.update(
                parts=parts,
                host=m.host,
                elapsed=sum(x["elapsed"] for x in parts),
                mode="segmented synthesis",
            )
            save(path(r["id"], ".json"), r)
        else:
            r = m.generate(item)
        save(folder / f"{i}.json", r)


def worker(folder):
    import traceback

    job = load(folder / "request.json")

    def stage(message):
        save(folder / "progress.json", dict(message=message))

    def checkpoint():
        if (folder / "cancel").exists():
            raise InterruptedError("已取消，完成的录音已保留")

    try:
        kind = job["kind"]
        title = "声音设计" if kind == "VoiceDesign" else "新稿试读"
        if job.get("download"):
            from huggingface_hub import snapshot_download

            stage("正在下载" + title + "模型，下载完成后才能停止")
            snapshot_download(
                IDS[kind],
                revision=REVS[kind],
                local_dir=MODELS / REVS[kind],
                allow_patterns=["*.json", "*.txt", "*.safetensors"],
                token=False,
            )
        else:
            stage("正在检查 GPU")
            import torch

            require(
                torch.version.hip and torch.cuda.is_available(),
                "未找到 AMD GPU，请检查 ROCm 和驱动",
            )
            checkpoint()
            stage("正在准备" + title + "模型" + ("和样音" if job.get("ref") else ""))
            with engine_session(
                kind, job.get("ref"), accelerate=job.get("accelerate", True)
            ) as m:
                generate_items(m, folder, job, stage, checkpoint)
        save(folder / "end.json", dict(state="DONE", message="已完成"))
    except InterruptedError as e:
        save(folder / "end.json", dict(state="CANCELLED", message=str(e)))
    except Exception as e:
        traceback.print_exc()
        save(folder / "end.json", dict(state="FAILED", message=str(e)))


if __name__ == "__main__":
    import sys

    worker(Path(sys.argv[1]))
