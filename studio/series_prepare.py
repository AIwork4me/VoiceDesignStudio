"""Separate and cut two non-overlapping speech excerpts from local, licensed audio."""

import argparse
import math
from pathlib import Path

import numpy as np
import soundfile as sf

from .engine import pcm_hash, require
from .runtime import save, sha
from .series_qa import RATE, read_audio

UVR_SHA = "e411182ce2c53541fefdcc99a8f46f2fe03978eb22038b9497c1d9d95a00fad4"


def ranges(anchor, holdout, frames):
    cuts = [(round(a * RATE), round(b * RATE)) for a, b in (anchor, holdout)]
    require(all(0 <= a < b <= frames for a, b in cuts), "片段超出本地音频范围")
    (a, b), (c, d) = cuts
    require(b <= c or d <= a, "参考与留出人声必须分开")
    return cuts


def separate(y, uvr):
    import sherpa_onnx as sh
    from scipy.signal import resample_poly

    require(sha(uvr) == UVR_SHA, "请核对 UVR-MDX-NET-Voc_FT.onnx")
    model = sh.OfflineSourceSeparationModelConfig(
        uvr=sh.OfflineSourceSeparationUvrModelConfig(model=str(uvr)), num_threads=3
    )
    separator = sh.OfflineSourceSeparation(
        sh.OfflineSourceSeparationConfig(model=model)
    )
    output = separator.process(
        sample_rate=RATE, samples=np.ascontiguousarray(y[None, :])
    )
    vocals = output.stems[0].data.mean(axis=0)
    divisor = math.gcd(output.sample_rate, RATE)
    return resample_poly(vocals, RATE // divisor, output.sample_rate // divisor)


def prepare(source, uvr, anchor, holdout, out):
    y = read_audio(source)
    cuts = ranges(anchor, holdout, len(y))
    out.mkdir(parents=True, exist_ok=False)
    voice = separate(y, uvr) if uvr else y
    receipt = dict(input_sha256=sha(source), separator=UVR_SHA if uvr else None)
    for name, (start, end) in zip(("anchor", "holdout"), cuts):
        require(end <= len(voice), "分离结果过短")
        dest = out / f"{name}.wav"
        sf.write(dest, voice[start:end], RATE, subtype="FLOAT")
        receipt[name] = dict(
            start=start,
            end=end,
            sha256=sha(dest),
            pcm_f32_sha256=pcm_hash(read_audio(dest)),
        )
    save(out / "cuts.json", receipt)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--uvr", type=Path, help="Skip for clean, dry speech")
    parser.add_argument("--anchor", type=float, nargs=2, required=True)
    parser.add_argument("--holdout", type=float, nargs=2, required=True)
    parser.add_argument("--out", type=Path, required=True)
    prepare(**vars(parser.parse_args()))
