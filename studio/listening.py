"""Optional listening copies. Never process the reference fed back to Qwen."""

from io import BytesIO


def tighten(samples, rate, *, timing=None):
    """Shorten only the middle of long, quiet interior gaps, at original pitch."""
    import numpy as np

    hop = round(rate * 0.01)
    count = len(samples) // hop
    if count < 30:
        return samples
    # Derive the edit points from the same original at every listening volume.
    guide = samples if timing is None else timing
    blocks = guide[: count * hop].reshape(count, hop)
    rms = np.sqrt(np.mean(blocks * blocks, axis=1))
    # Keep breaths, fricatives and quiet endings. Also gate on short peaks.
    floor = min(10 ** (-50 / 20), np.percentile(rms, 95) * 10 ** (-36 / 20))
    quiet = (rms < floor) & (np.max(np.abs(blocks), axis=1) < 4 * floor)
    edges = np.flatnonzero(np.diff(np.r_[False, quiet, False])).reshape(-1, 2)
    fade = np.linspace(0, 1, hop, dtype=samples.dtype)
    start = 0
    parts = []
    for a, b in edges:
        if a == 0 or b == count or b - a < 25:
            continue
        # Leave >= 200 ms, never remove more than 300 ms from one gap.
        remove = min(30, round((b - a - 20) * 0.8)) * hop
        left = ((a + b) * hop - remove - hop) // 2
        right = left + remove
        parts.append(samples[start:left])
        parts.append(
            samples[left : left + hop] * (1 - fade)
            + samples[right : right + hop] * fade
        )
        start = right + hop
    if not parts:
        return samples
    parts.append(samples[start:])
    return np.concatenate(parts)


def small_room(samples, rate):
    """Subtle, band-limited early reflections, with no repeating echo."""
    import numpy as np
    from scipy.signal import butter, oaconvolve, sosfilt

    # Deterministic diffuse clusters model a small furnished room. Keep the
    # direct path dominant. This is a design choice, not a measured room IR.
    impulse = np.zeros(round(rate * 0.12))
    rng = np.random.default_rng(17)
    for delay, gain in ((9, 1.0), (14, 0.82), (21, 0.63), (29, 0.48), (38, 0.3)):
        i = round(rate * delay / 1000)
        size = round(rate * 0.003)
        impulse[i : i + size] += gain * rng.normal(size=size) * np.hanning(size)
    t = np.arange(len(impulse)) / rate
    impulse += (
        rng.normal(size=len(t)) * (t >= 0.024) * 0.12 * np.exp(-(t - 0.024) / 0.018)
    )
    tone = butter(2, [150, 4400], btype="bandpass", fs=rate, output="sos")
    wet = oaconvolve(samples, sosfilt(tone, impulse))[: len(samples)]
    dry_rms = np.sqrt(np.mean(samples**2))
    wet_rms = np.sqrt(np.mean(wet**2))
    if min(dry_rms, wet_rms) < 1e-8:
        return samples
    mixed = samples + wet * (dry_rms / wet_rms * 0.1)
    gain = min(dry_rms / np.sqrt(np.mean(mixed**2)), 0.98 / np.max(np.abs(mixed)))
    return (mixed * gain).astype(samples.dtype)


def render_copy(source, *, pace, room, timing_source=None):
    import numpy as np
    import soundfile as sf

    samples, rate = sf.read(source, dtype="float32")
    if (
        samples.ndim != 1
        or rate != 24000
        or not len(samples)
        or not np.isfinite(samples).all()
        or not (pace or room)
    ):
        raise ValueError("请使用工作室生成的单声道录音并选择一项调节。")
    if pace:
        timing = None
        if timing_source is not None:
            timing, sr = sf.read(timing_source, dtype="float32")
            if (
                sr != rate
                or timing.shape != samples.shape
                or not np.isfinite(timing).all()
            ):
                raise ValueError("原音和试听副本不匹配。")
        samples = tighten(samples, rate, timing=timing)
    if room:
        samples = small_room(samples, rate)
    out = BytesIO()
    sf.write(out, samples, rate, format="WAV", subtype="FLOAT")
    return out.getvalue()
