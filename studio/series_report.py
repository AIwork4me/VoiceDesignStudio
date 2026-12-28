"""Compare disjoint windows, joins and independent scripts without exporting embeddings."""

import argparse
from itertools import combinations
from pathlib import Path

import numpy as np
import soundfile as sf

from .engine import pcm_hash, require
from .runtime import load, save, sha
from .series import fingerprint
from .series_mix import FRAME, read_plan
from .series_qa import RATE, Meter, compare, level, normalize_text, read_audio, unit

WINDOW = 10 * RATE
STEP = WINDOW // 2


def window_starts(samples):
    """Cover the final sample even when it falls between regular window ends."""
    last = max(0, samples - WINDOW)
    starts = list(range(0, last + 1, STEP))
    if starts[-1] != last:
        starts.append(last)
    return starts


def disjoint(starts):
    # An extra overlapping tail window must not change the cross-episode scores.
    return [i for i, start in enumerate(starts) if start % WINDOW == 0]


def summary(values):
    x = np.asarray(values)
    return dict(
        mean=round(float(x.mean()), 4),
        min=round(float(x.min()), 4),
        max=round(float(x.max()), 4),
        sd=round(float(x.std()), 4),
    )


def similarities(v, anchor, holdout, starts=None):
    if starts is None:
        starts = range(0, len(v) * STEP, STEP)
    independent = v[disjoint(starts)]
    adjacent = np.sum(independent[:-1] * independent[1:], axis=1)
    checks = v @ holdout
    return dict(
        reference=summary(independent @ anchor),
        holdout=summary(independent @ holdout),
        adjacent=summary(adjacent) if adjacent.size else None,
        first_last=round(float(independent[0] @ independent[-1]), 4)
        if adjacent.size
        else None,
        weakest_start_s=round(starts[checks.argmin()] / RATE, 3),
        all_windows_min=round(float(checks.min()), 4),
    )


def pitch(y):
    import parselmouth

    track = parselmouth.Sound(y, sampling_frequency=RATE).to_pitch_ac(
        time_step=0.01, pitch_floor=65, pitch_ceiling=330
    )
    hz = track.selected_array["frequency"]
    require(np.any(hz > 0), "未检测到有声基频")
    return round(float(np.median(hz[hz > 0])), 1)


def audit(work, folder, meter, anchor, holdout):
    info = load(folder / "mix.json")
    require(
        info and info["profile"] == fingerprint(load(work / "profile.json")),
        "声线发生变化",
    )
    plan = work / "plans" / (folder.name + ".json")
    require(info["plan"] == plan.name, "成品文件夹应与合成计划同名")
    master = folder / "narration.wav"
    require(
        sha(master) == info["sha256"]
        and sha(folder / "video-48k.wav") == info["video_sha256"],
        "成品 WAV 已变化",
    )
    y = read_audio(master)
    samples = info.get("samples")
    require(
        type(samples) is int
        and samples == len(y)
        and samples % FRAME == 0
        and info["rate"] == RATE,
        "成品时间轴已变化",
    )
    loud, peak = level(y)
    require(-19.6 <= loud <= -18.4 and peak <= -1.0, "响度或真峰值超限")
    video, sr = sf.read(folder / "video-48k.wav", dtype="float32")
    require(
        sr == 2 * RATE and video.shape == (2 * samples,) and np.isfinite(video).all(),
        "剪辑音频格式有误",
    )
    video_loud, video_peak = level(video, sr)
    require(-19.6 <= video_loud <= -18.4 and video_peak <= -1.0, "剪辑音频电平超限")
    pieces = []
    flags = []
    cursor = None
    for i, (part, (_, take)) in enumerate(
        zip(info["parts"], read_plan(work, plan), strict=True), 1
    ):
        start, stop, gap = part["start"], part["end"], part.get("following_gap")
        require(
            all(type(n) is int for n in (start, stop, gap))
            and (cursor is None or cursor == start)
            and 0 <= start < stop < stop + gap <= samples
            and part["text"] == take["spoken_text"]
            and part["sha256"] == take["sha256"],
            "时间轴与读稿不符",
        )
        cursor = stop + gap
        clip = y[start:stop]
        v = meter.embed(clip)
        text = meter.recognize(clip)
        diff = compare(part["text"], text)
        if diff["edits"]:
            flags.append(f"ASR {i}")
        pieces.append(
            dict(
                start_s=round(start / RATE, 3),
                end_s=round(stop / RATE, 3),
                chars_per_s=round(diff["chars"] * RATE / len(clip), 2),
                decoded=text,
                **diff,
                reference=round(float(v @ anchor), 4),
                holdout=round(float(v @ holdout), 4),
                backend=take["trace"]["qtt"]["actual"],
                fallbacks=take["trace"]["qtt"]["fallbacks"],
                eos=take["trace"]["eos"],
                raw_seconds=take["seconds"],
                generation_s=round(take["elapsed"], 2),
            )
        )
    require(cursor == samples, "末段和尾部停顿未覆盖成品时间轴")
    if "tail_ms" in info:  # Historical mixes only stored the actual final gap.
        tail_ms = info["tail_ms"]
        tail = info["parts"][-1]["following_gap"]
        require(
            type(tail_ms) is int
            and tail_ms > 0
            and 0 <= tail - tail_ms * RATE // 1000 < FRAME,
            "片尾停顿与指定时长不符",
        )
    starts = window_starts(samples)
    windows = [y[i : i + WINDOW] for i in starts]
    vectors = np.stack([meter.embed(w) for w in windows])
    scores = similarities(vectors, anchor, holdout, starts)
    rows = [
        dict(
            start_s=round(start / RATE, 3),
            end_s=round(min(start + WINDOW, samples) / RATE, 3),
            reference=round(float(v @ anchor), 4),
            holdout=round(float(v @ holdout), 4),
        )
        for start, v in zip(starts, vectors)
    ]
    independent = disjoint(starts)
    for i in independent:
        rows[i].update(lufs=level(windows[i])[0], f0_hz=pitch(windows[i]))
    scores.update(
        lufs=summary([rows[i]["lufs"] for i in independent]),
        f0_hz=summary([rows[i]["f0_hz"] for i in independent]),
    )
    if scores["adjacent"] and (
        scores["adjacent"]["min"] < 0.65 or scores["first_last"] < 0.65
    ):
        flags.append("speaker drift")
    if scores["all_windows_min"] < 0.40 or scores["holdout"]["mean"] < 0.5:
        flags.append("review against holdout")
    if scores["lufs"]["max"] - scores["lufs"]["min"] > 4:
        flags.append("level")
    total = sum(p["chars"] for p in pieces)
    edits = sum(p["edits"] for p in pieces)
    result = dict(
        episode=folder.name,
        seconds=len(y) / RATE,
        tempo=round(info["tempo"], 6),
        integrated_lufs=loud,
        true_peak_dbtp=peak,
        video_lufs=video_loud,
        video_dbtp=video_peak,
        chars=total,
        edits=edits,
        cer=round(edits / total, 5),
        scores=scores,
        windows=rows,
        parts=pieces,
        flags=flags,
    )
    texts = {normalize_text(p["text"]) for p in info["parts"]}
    return result, vectors[independent], texts


def cross_episode(first, second):
    a, av, at = first
    b, bv, bt = second
    require(not (at & bt), "存在共用段落，不能作为独立稿件对比")
    return dict(
        episodes=[a["episode"], b["episode"]],
        centroid=round(float(unit(av.mean(0)) @ unit(bv.mean(0))), 4),
        all_pairs=summary(av @ bv.T),
    )


def report(work, ref, holdout, cam, asr, tokens, episodes, out):
    require(not out.exists(), "请换用新报告文件名")
    settings = load(work / "profile.json")
    ref_pcm, holdout_pcm = read_audio(ref), read_audio(holdout)
    require(
        sha(ref) == settings["reference"]
        and pcm_hash(holdout_pcm) != pcm_hash(ref_pcm),
        "参考或留出人声不正确",
    )
    meter = Meter(cam, asr, tokens)
    anchor = meter.embed(ref_pcm)
    check = meter.embed(holdout_pcm)
    data = []
    for folder in episodes:
        item = audit(work, folder, meter, anchor, check)
        data.append(item)
        print(folder.name, item[0]["scores"], item[0]["flags"], flush=True)
    pairs = [cross_episode(a, b) for a, b in combinations(data, 2)]
    print(pairs)
    save(
        out,
        dict(
            status="PENDING_HUMAN",
            profile=fingerprint(settings),
            cam=sha(cam),
            asr=sha(asr),
            tokens=sha(tokens),
            holdout=sha(holdout),
            ref_pcm=pcm_hash(ref_pcm),
            holdout_pcm=pcm_hash(holdout_pcm),
            real_pair=round(float(anchor @ check), 4),
            episodes=[d[0] for d in data],
            cross=pairs,
            review_pairs=[p["episodes"] for p in pairs if p["centroid"] < 0.85],
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("work", "ref", "holdout", "cam", "asr", "tokens", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("episodes", nargs="+", type=Path)
    report(**vars(parser.parse_args()))
