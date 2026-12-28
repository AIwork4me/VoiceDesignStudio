"""Run a new script locally and compare it to a previous episode, if provided."""

import argparse
from pathlib import Path

from .engine import require
from .runtime import load
from .series import generate
from .series_mix import DEFAULT_TAIL_MS, assemble
from .series_report import report


def build(config, script, out, baseline, tail_ms=DEFAULT_TAIL_MS):
    settings = load(config)
    require(
        settings and all(Path(v).is_absolute() for v in settings.values()),
        "请在本机配置中填写绝对路径",
    )
    paths = {k: Path(v) for k, v in settings.items()}
    work = paths["work"]
    profile = load(work / "profile.json")
    require(profile and profile["mode"] == "icl", "先用 studio.series 建立 ICL 系列")
    plans = generate(
        work, paths["ref"], paths["transcript"], "icl", profile["seed"], [script]
    )
    dest = out / plans[0].stem
    result = out / (plans[0].stem + ".review.json")
    require(not result.exists(), "已保存本次报告，请换用新的输出目录")
    if dest.exists():
        # A mix can be reviewed again without regenerating or overwriting it.
        receipt = load(dest / "mix.json")
        require(
            receipt and receipt.get("tail_ms") == tail_ms,
            "已有混音不完整或片尾设置不同，请换用新的输出目录",
        )
    else:
        assemble(work, plans[0], out, paths.get("uvr"), tail_ms=tail_ms)
    report(
        work,
        paths["ref"],
        paths["holdout"],
        paths["cam"],
        paths["asr"],
        paths["tokens"],
        [baseline, dest] if baseline else [dest],
        result,
    )
    print("AI 合成，待听审", dest / "video-48k.wav", result, sep="\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--baseline", type=Path)
    p.add_argument("--tail-ms", type=int, default=DEFAULT_TAIL_MS, help="片尾停留毫秒")
    p.add_argument("script", type=Path)
    build(**vars(p.parse_args()))
