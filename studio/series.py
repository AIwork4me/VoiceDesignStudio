"""Generate local, independently replaceable takes against one pinned reference."""

import argparse
import json
from contextlib import ExitStack, contextmanager
from pathlib import Path

from . import engine
from .engine import hash_text, require
from .runtime import (
    acceleration_mode,
    gpu_model,
    load,
    save,
    selected_backend,
    sha,
)
from .series_qa import RATE, read_audio

BASE = load(Path(__file__).with_name("series_base.json"))
PARAMS = dict(
    language="Chinese",
    non_streaming_mode=True,
    do_sample=True,
    temperature=0.9,
    top_k=50,
    top_p=1.0,
    repetition_penalty=1.05,
    subtalker_dosample=True,
    subtalker_temperature=0.9,
    subtalker_top_k=50,
    subtalker_top_p=1.0,
    max_new_tokens=960,
)


def fingerprint(data):
    return hash_text(json.dumps(data, ensure_ascii=False, sort_keys=True))


def script(path):
    lines = [s.strip() for s in path.read_text("utf-8-sig").splitlines() if s.strip()]
    require(lines and all(len(s) <= 165 for s in lines), "正文每行一段，最多 165 字符")
    return lines


def profile(ref, transcript, mode, seed):
    require(mode in ("icl", "x"), "未知参考模式")
    require(
        bool(transcript) == (mode == "icl"), "ICL 需要逐字稿，仅声纹模式请省略逐字稿"
    )
    require(0 <= seed < 2**32, "种子超出范围")
    return dict(
        version=1,
        model=engine.IDS["Base"],
        revision=BASE["revision"],
        model_manifest=fingerprint(BASE),
        reference=sha(ref),
        transcript=hash_text(transcript) if transcript else None,
        mode=mode,
        seed=seed,
        params=PARAMS,
        acceleration=acceleration_mode(),
    )


def lock(path, data):
    if path.exists():
        require(load(path) == data, f"{path.name} 与原系列不一致，请另建工作目录")
    else:
        save(path, data)


def check_base():
    require(BASE["revision"] == engine.REVS["Base"], "Base 版本不匹配")
    for rel, expected in BASE["files"].items():
        require(
            sha(engine.MODELS / BASE["revision"] / rel) == expected,
            f"Base 文件变化 {rel}",
        )


def verify_take(work, settings, text, take):
    require(
        take["host"]["ref_sha"] == settings["reference"]
        and take["host"]["ref_text_sha"] == settings["transcript"]
        and take["host"]["icl"] == (settings["mode"] == "icl")
        and take["host"]["revision"] == settings["revision"]
        and take["params"] == settings["params"]
        and take["seed"] == settings["seed"]
        and take["spoken_text"] == text
        and take["trace"]["eos"]
        and take["rate"] == RATE,
        "缓存与本次合成条件不符",
    )
    path = work / "media" / engine.path(take["id"]).name
    require(sha(path) == take["sha256"], "分段原音校验失败")
    return path


def render_scripts(work, settings, scripts, synth):
    plans = []
    for source in scripts:
        lines = script(source)
        parts = []
        for n, line in enumerate(lines, 1):
            key = fingerprint([settings, line])
            receipt = work / "cache" / f"{key}.json"
            print(
                source.stem,
                n,
                "/",
                len(lines),
                "cache" if receipt.exists() else "new",
                flush=True,
            )
            take = load(receipt)
            if take is None:
                take = synth(
                    dict(
                        seed=settings["seed"],
                        params=settings["params"],
                        spoken_text=line,
                    )
                )
                verify_take(work, settings, line, take)
                save(receipt, take)
            else:
                verify_take(work, settings, line, take)
            parts.append(dict(key=key, text=line, sha256=take["sha256"]))
        plan = dict(profile=fingerprint(settings), parts=parts)
        name = f"{source.stem}-{fingerprint(plan)[:12]}.json"
        lock(work / "plans" / name, plan)
        plans.append(work / "plans" / name)
        print("Plan", name, flush=True)
    return plans


@contextmanager
def session(work, settings, reference, transcript):
    """Prepare the prompt before enabling the graph, just as in engine_session."""
    revision = settings["revision"]
    device_file = work / "device.json"
    model = gpu_model(revision, device_file, engine.MODELS)
    host = load(device_file)
    lock(
        work / "runtime.json",
        {
            k: host[k]
            for k in (
                "python",
                "torch",
                "hip",
                "rocm",
                "qwen",
                "gpu",
                "arch",
                "sdpa",
                "binary_rope",
            )
        },
    )
    icl = settings["mode"] == "icl"
    prompt = model.create_voice_clone_prompt(
        ref_audio=(reference, RATE),
        ref_text=transcript or None,
        x_vector_only_mode=not icl,
    )
    require(
        prompt[0].icl_mode == icl and (prompt[0].ref_code is not None) == icl,
        "提示模式不符",
    )
    host.update(
        icl=icl, ref_sha=settings["reference"], ref_text_sha=settings["transcript"]
    )
    with selected_backend(model, revision) as selection:
        talker = model.model.talker
        original, previous = talker.generate, engine.MEDIA
        try:
            engine.MEDIA = work / "media"
            worker = engine.Engine(
                "Base", {"transcript": transcript}, model, host, selection, prompt
            )
            yield worker.generate
        finally:
            talker.generate, engine.MEDIA = original, previous


def generate(work, ref, transcript, mode, seed, scripts):
    transcript = transcript.read_text("utf-8-sig").strip() if transcript else ""
    settings = profile(ref, transcript, mode, seed)
    y = read_audio(ref)
    require(sha(ref) == settings["reference"], "读取时参考发生变化")
    for path in scripts:
        require(transcript not in script(path), "参考文本不能作为新稿")
    for folder in ("media", "cache", "plans"):
        (work / folder).mkdir(parents=True, exist_ok=True)
    lock(work / "profile.json", settings)
    # Cached recordings are independently verified, even on a machine without a GPU.
    with ExitStack() as stack:
        worker = None

        def synth(item):
            nonlocal worker
            if worker is None:
                check_base()
                worker = stack.enter_context(session(work, settings, y, transcript))
            return worker(item)

        return render_scripts(work, settings, scripts, synth)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", required=True, type=Path)
    p.add_argument("--ref", required=True, type=Path)
    p.add_argument("--transcript", type=Path)
    p.add_argument("--mode", choices=["icl", "x"], default="icl")
    p.add_argument("--seed", default=42, type=int)
    p.add_argument("scripts", nargs="+", type=Path)
    generate(**vars(p.parse_args()))


if __name__ == "__main__":
    main()
