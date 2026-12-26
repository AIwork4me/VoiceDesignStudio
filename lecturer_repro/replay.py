"""Recreate the L01 speaker conditioning on a clean machine using qwen-tts."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GALLERY = ROOT / "voice-gallery" / "lecturer-male-engineers"


def digest(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def verify(path: Path, expected: str, label: str) -> Path:
    if not path.is_file() or digest(path) != expected:
        raise ValueError(f"Missing or changed {label}: {path}")
    return path


def load_contract(gallery: Path = GALLERY) -> dict:
    record = json.loads((gallery / "replay.json").read_text("utf8"))
    verify(
        gallery / record["reference"], record["reference_sha256"], "paired reference"
    )
    verify(
        gallery / record["sample_audio"]["file"],
        record["sample_audio"]["sha256"],
        "L01 sample",
    )
    if (
        record["icl_mode"]
        or not record["x_vector_only_mode"]
        or record["use_reference_text"]
    ):
        raise ValueError("This reproduction requires x-vector-only mode")
    if (
        record["model"] != "Qwen/Qwen3-TTS-12Hz-1.7B-Base"
        or record["qwen_tts"] != "0.1.1"
    ):
        raise ValueError("Unexpected model/library revision")
    if record["seed"] != 20261232:
        raise ValueError("Unexpected seed")
    return record


def check_model_snapshot(models: Path, record: dict) -> None:
    models = Path(models).resolve()
    if not models.is_dir():
        raise ValueError(
            "--models must point to the already-downloaded pinned model snapshot"
        )
    for filename, expected in record["model_files"].items():
        verify(models / filename, expected, filename)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        required=True,
        type=Path,
        help="not-yet-existing .wav; never overwritten",
    )
    parser.add_argument(
        "--models",
        required=True,
        type=Path,
        help="downloaded pinned official Base snapshot directory",
    )
    parser.add_argument("--device", default="cuda:0", choices=("cuda:0", "cpu"))
    parser.add_argument("--dtype", default="bfloat16", choices=("bfloat16", "float32"))
    parser.add_argument("--attn", default="sdpa", choices=("sdpa", "eager"))
    parser.add_argument(
        "--caption", default="", help="stored in receipt only, never sent to the model"
    )
    return parser


def check_device(args: argparse.Namespace) -> None:
    if args.device == "cpu" and args.dtype != "float32":
        raise ValueError("CPU reference rerun requires --dtype float32")
    if args.device == "cuda:0" and args.dtype != "bfloat16":
        raise ValueError("ROCm reproduction requires --dtype bfloat16")
    if args.device == "cpu" and args.attn == "sdpa":
        raise ValueError("For the CPU protocol check, use --attn eager")


def run(args: argparse.Namespace) -> dict:
    record = load_contract()
    out = args.out.resolve()
    if out.exists():
        raise FileExistsError(out)
    models = args.models.resolve()
    check_model_snapshot(models, record)
    check_device(args)
    import platform
    from importlib.metadata import version

    import numpy as np
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel

    gpu = args.device == "cuda:0"
    # Do not alias a CUDA alias of the ROCm package or substitute a different TTS or vocoder.
    if gpu and not (torch.version.hip and torch.cuda.is_available()):
        raise RuntimeError(
            "No ROCm GPU available; use --device cpu --dtype float32 --attn eager for a protocol check"
        )
    if version("qwen-tts") != record["qwen_tts"]:
        raise RuntimeError("Activate an environment with qwen-tts==0.1.1")
    t0 = time.monotonic()
    model = Qwen3TTSModel.from_pretrained(
        str(models),
        device_map=args.device,
        dtype=torch.bfloat16 if gpu else torch.float32,
        attn_implementation=args.attn,
        local_files_only=True,
    )
    if getattr(model.model, "tts_model_type", None) != "base":
        raise ValueError("The loaded checkpoint is not a Base voice-clone model")
    t1 = time.monotonic()
    ref, rate = sf.read(GALLERY / record["reference"], dtype="float32")
    # This public method performs the actual reference encoding at inference time.
    prompt = model.create_voice_clone_prompt((ref, rate), x_vector_only_mode=True)
    if (
        len(prompt) != 1
        or prompt[0].x_vector_only_mode is not True
        or prompt[0].icl_mode is not False
        or prompt[0].ref_code is not None
        or prompt[0].ref_text is not None
    ):
        raise ValueError(
            "The constructed prompt has the wrong mode; no generation performed"
        )
    prompt_sha = hashlib.sha256(
        prompt[0].ref_spk_embedding.detach().float().cpu().numpy().tobytes()
    ).hexdigest()
    t2 = time.monotonic()
    # Match original seed reset before synthesis. Do sample the full text without chunks.
    torch.manual_seed(record["seed"])
    settings = record["settings"].copy()
    seed = record["seed"]
    waves, audio_rate = model.generate_voice_clone(
        text=(GALLERY / "body.txt").read_text("utf8").strip(),
        voice_clone_prompt=prompt,
        **settings,
    )
    if gpu:
        torch.cuda.synchronize()
    t3 = time.monotonic()
    wav = waves[0]
    if (
        audio_rate != 24000
        or wav.ndim != 1
        or len(wav) < audio_rate
        or not np.isfinite(wav).all()
        or not np.any(wav)
    ):
        raise ValueError("Unexpected audio rate/shape/empty output")
    out.parent.mkdir(parents=True, exist_ok=True)
    temp = out.with_name(out.name + ".partial.wav")
    sf.write(temp, wav, audio_rate, subtype="FLOAT")
    temp.replace(out)
    wav_hash = digest(out)
    pcm_hash = hashlib.sha256(np.asarray(wav, dtype="<f4").tobytes()).hexdigest()
    receipt = dict(
        voice=record["id"],
        voice_sha256=record["sample_audio"]["sha256"],
        version=record["version"],
        caption=args.caption,
        status="new synthesis - audition before use",
        model=record["model"],
        revision=record["revision"],
        reference_sha256=record["reference_sha256"],
        prompt_mode="xvector-only",
        prompt_embedding_sha256_float32=prompt_sha,
        reference_embedding_equals_original_snapshot=prompt_sha
        == record["target_embedding"]["float32_after_loading_bf16_sha256"],
        reference_embedding_note="informational: different kernels can yield close but not bit-equal embeddings",
        settings=settings,
        seed=seed,
        device=args.device,
        device_name=torch.cuda.get_device_name(0) if gpu else "CPU",
        torch=torch.__version__,
        hip=torch.version.hip,
        qwen_tts=version("qwen-tts"),
        platform=platform.platform(),
        attention=args.attn,
        compute=dict(
            model_load_s=t1 - t0, prompt_s=t2 - t1, synthesis_to_wav_s=t3 - t2
        ),
        seconds=len(wav) / audio_rate,
        samples=len(wav),
        rate=audio_rate,
        wav_sha256=wav_hash,
        pcm_sha256=pcm_hash,
        matches_published_L01_bytes=wav_hash == record["sample_audio"]["sha256"],
        fixed_length_guaranteed=False,
    )
    out.with_suffix(".receipt.json").write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf8"
    )
    print(json.dumps(receipt, ensure_ascii=False, indent=2))
    return receipt


def main(argv: list[str] | None = None) -> int:
    run(build_parser().parse_args(argv))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
