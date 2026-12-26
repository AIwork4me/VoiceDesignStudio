"""Offline checks for Mandarin narration. No speaker vectors are written to disk."""

import re
import subprocess
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np
import soundfile as sf

from .engine import require

RATE = 24000


def read_audio(path):
    y, sr = sf.read(path, dtype="float32")
    require(sr == RATE and y.ndim == 1 and len(y) > 0, "请使用 24 kHz 单声道 WAV")
    require(np.isfinite(y).all() and np.max(np.abs(y)) > 0.001, "静音或非有限值")
    return y


def ffmpeg(y, *args, rate=RATE):
    return subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-f",
            "f32le",
            "-ar",
            str(rate),
            "-ac",
            "1",
            "-i",
            "pipe:0",
            "-af",
            *args,
            "pipe:1",
        ],
        input=y.astype("<f4").tobytes(),
        capture_output=True,
        check=True,
    )


def level(y, rate=RATE):
    raw = ffmpeg(y, "ebur128=peak=true", "-f", "null", rate=rate).stderr
    summary = raw.decode(errors="replace").split("Summary:")[-1]
    i = float(re.search(r"I:\s+([+-]?[\d.]+) LUFS", summary)[1])
    peak = float(re.search(r"Peak:\s+([+-]?[\d.]+) dBFS", summary)[1])
    require(i > -65, "未检测到有效人声响度")
    return i, peak


def normalize_text(s):
    return "".join(c for c in s.casefold() if c.isalnum())


def compare(script, decoded):
    a, b = map(normalize_text, [script, decoded])
    require(bool(a), "正文不能为空")
    row = list(range(len(b) + 1))
    for i, c in enumerate(a, start=1):
        prev, row = row, [i]
        for j, d in enumerate(b, start=1):
            row.append(min(prev[j] + 1, row[-1] + 1, prev[j - 1] + (c != d)))
    changes = [
        [a[i:j], b[k:end]]
        for op, i, j, k, end in SequenceMatcher(
            None, a, b, autojunk=False
        ).get_opcodes()
        if op != "equal"
    ]
    return dict(edits=row[-1], chars=len(a), differences=changes)


def unit(vec):
    x = np.asarray(vec, dtype=np.float64)
    n = np.linalg.norm(x)
    require(np.isfinite(n) and n > 0, "声纹提取失败")
    return x / n


class Meter:
    def __init__(self, cam, asr, tokens):
        import sherpa_onnx as sh
        from scipy.signal import resample_poly

        for path in (cam, asr, tokens):
            require(Path(path).is_file(), f"缺失音频分析文件 {path}")
        self.resample = resample_poly
        cfg = sh.SpeakerEmbeddingExtractorConfig(
            model=str(cam), num_threads=2, provider="cpu", debug=False
        )
        require(cfg.validate(), "CAM++ 模型无效")
        self.cam = sh.SpeakerEmbeddingExtractor(cfg)
        self.asr = sh.OfflineRecognizer.from_paraformer(
            str(asr), str(tokens), num_threads=2
        )

    def embed(self, y):
        stream = self.cam.create_stream()
        stream.accept_waveform(16000, self.resample(y, 2, 3))
        stream.input_finished()
        require(self.cam.is_ready(stream), "声纹窗口过短")
        return unit(self.cam.compute(stream))

    def recognize(self, y):
        stream = self.asr.create_stream()
        stream.accept_waveform(16000, self.resample(y, 2, 3))
        self.asr.decode_stream(stream)
        return stream.result.text
