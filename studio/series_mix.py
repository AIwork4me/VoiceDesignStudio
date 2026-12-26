"""Assemble model output only. Never use the conditioning audio as an intro."""

import argparse
from pathlib import Path

import numpy as np
import soundfile as sf

from .engine import require
from .runtime import load, save, sha
from .series import fingerprint, verify_take
from .series_prepare import separate
from .series_qa import RATE, ffmpeg, level, read_audio

TARGET = 90 * RATE
HEAD = round(0.06 * RATE)
TAIL = round(0.16 * RATE)
LOUDNESS = -19.0


def filter_audio(y, filters, rate=RATE):
    return np.frombuffer(
        ffmpeg(y, filters, "-ar", str(rate), "-f", "f32le").stdout, "<f4"
    ).copy()


def edges(y):
    """Trim only long quiet margins. Keep at least 80 ms on either side when present."""
    block = RATE // 100
    rms = (y[: len(y) // block * block].reshape(-1, block) ** 2).mean(axis=1)
    active = np.flatnonzero(rms > 1e-5)
    require(active.size > 0, "未检测到语音")
    start = max(0, int(active[0]) - 8) * block
    stop = min(len(y), (int(active[-1]) + 9) * block)
    clip = y[start:stop].copy()
    fade = np.linspace(0, 1, round(0.003 * RATE))
    clip[: len(fade)] *= fade
    clip[-len(fade) :] *= fade[::-1]
    return clip, [start, len(y) - stop]


def timing(frames, count):
    require(count >= 2, "一集至少两段")
    # Prefer changing pauses to changing tempo. Reserve extra space before the end.
    budget = TARGET - HEAD - TAIL - round(0.10 * RATE)
    needed = (budget - frames) / (count - 1)
    gap = int(np.clip(needed, 0.22 * RATE, 0.60 * RATE))
    goal = budget - gap * (count - 1)
    require(goal > 0, "分段过多")
    factor = frames / goal
    require(
        0.95 <= factor <= 1.05,
        f"语音 {frames / RATE:.2f} 秒，需要 {factor:.3f} 倍速。请{'增加' if factor < 1 else '精简'}稿件，原音已保留",
    )
    return factor


def fit(clips):
    count = len(clips)
    factor = timing(sum(map(len, clips)), count)
    if abs(factor - 1) < 1e-5:
        factor = 1.0
    else:
        clips = [filter_audio(y, f"atempo={factor:.9f}") for y in clips]
    extra = round(0.10 * RATE)
    free = TARGET - sum(map(len, clips)) - HEAD - TAIL - extra
    gap, rest = divmod(free, count - 1)
    require(0.15 * RATE <= gap <= 0.67 * RATE, "变速后停顿超限，请调整稿件")
    gaps = [gap + int(i < rest) for i in range(count - 1)]
    gaps[-1] += extra
    return clips, gaps, factor


def master(y):
    loud, peak = level(y)
    # The input and archive stay unchanged. Oversample the limiter on the copy.
    filters = (
        f"aresample=96000,volume={LOUDNESS - loud:.2f}dB,"
        "alimiter=limit=0.76:attack=5:release=70:level=false:latency=true,"
        "aresample=24000"
    )
    out = filter_audio(y, filters)
    require(len(out) == len(y), "限幅改变了长度")
    return out, dict(
        input_lufs=loud, input_dbtp=peak, gain_db=round(LOUDNESS - loud, 2)
    )


def read_plan(work, plan):
    settings = load(work / "profile.json")
    data = load(plan)
    require(
        settings and data and data["profile"] == fingerprint(settings),
        "计划与声线不匹配",
    )
    require(plan.stem.endswith("-" + fingerprint(data)[:12]), "分段计划已改变")
    for part in data["parts"]:
        text = part["text"]
        key = fingerprint([settings, text])
        require(part["key"] == key, "分段条件不同")
        take = load(work / "cache" / f"{key}.json")
        require(take and take["sha256"] == part["sha256"], "分段已变化")
        y = read_audio(verify_take(work, settings, text, take))
        require(len(y) == take["samples"], "采样数不符")
        yield y, take


def assemble(work, plan, out, uvr=None):
    raw = list(read_plan(work, plan))
    trimmed, cuts = zip(*(edges(y) for y, _ in raw))
    clips, gaps, factor = fit(trimmed)
    mix = np.zeros(TARGET, dtype=np.float32)
    cursor = HEAD
    parts = []
    for (src, take), clip, cut, gap in zip(
        raw, clips, cuts, gaps + [TAIL], strict=True
    ):
        y, gain = master(clip)
        end = cursor + len(y)
        mix[cursor:end] = y
        parts.append(
            dict(
                text=take["spoken_text"],
                sha256=take["sha256"],
                original_samples=len(src),
                cut_samples=cut,
                start=cursor,
                end=end,
                following_gap=gap,
                **gain,
            )
        )
        cursor = end + gap
    require(cursor == TARGET, "成品时间轴有误")
    # Account for gain reduction and the actual gaps, with true-peak headroom.
    pre_loudness, pre_peak = level(mix)
    trim_db = min(LOUDNESS - pre_loudness, -1.25 - pre_peak)
    mix *= 10 ** (trim_db / 20)
    cleanup_db = 0.0
    if uvr:
        # Remove residual backing on a copy. Do not feed the result back to TTS.
        mix = separate(mix, uvr)
        require(len(mix) == TARGET and np.isfinite(mix).all(), "分离后长度或采样异常")
        post_loudness, post_peak = level(mix)
        cleanup_db = min(LOUDNESS - post_loudness, -1.25 - post_peak)
        mix *= 10 ** (cleanup_db / 20)
    integrated, peak = level(mix)
    require(abs(integrated - LOUDNESS) <= 0.6 and peak <= -1.0, "成品响度或真峰值超限")
    dest = out / plan.stem
    dest.mkdir(parents=True, exist_ok=False)
    master_path = dest / "narration.wav"
    sf.write(master_path, mix, RATE, subtype="FLOAT")
    require(np.array_equal(read_audio(master_path), mix), "成品 WAV 复读有误")
    video_path = dest / "video-48k.wav"
    high = filter_audio(mix, "aresample=48000", RATE * 2)
    require(len(high) == 2 * TARGET and np.max(np.abs(high)) < 1, "48 kHz 转换失败")
    sf.write(video_path, high, RATE * 2, subtype="PCM_24")
    back, sr = sf.read(video_path, dtype="float32")
    require(
        sr == 2 * RATE and np.allclose(back, high, rtol=0, atol=2**-22),
        "48 kHz 复读失败",
    )
    receipt = dict(
        plan=plan.name,
        profile=load(plan)["profile"],
        rate=RATE,
        samples=len(mix),
        lufs=integrated,
        dbtp=peak,
        tempo=factor,
        trim_db=round(trim_db, 3),
        separator=sha(uvr) if uvr else None,
        cleanup_db=round(cleanup_db, 3),
        sha256=sha(master_path),
        video_sha256=sha(video_path),
        parts=parts,
        review="PENDING_HUMAN",
    )
    save(dest / "mix.json", receipt)
    print(dest.name, "90 s", round(factor, 5), integrated, peak, flush=True)
    return dest


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--uvr", type=Path, help="Optional speech cleanup on the 90 s mix")
    p.add_argument("plans", nargs="+", type=Path)
    args = p.parse_args()
    for path in args.plans:
        assemble(args.work, path, args.out, args.uvr)
