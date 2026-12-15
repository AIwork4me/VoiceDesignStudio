"""The published, edited reference is never recreated from a random seed."""

import hashlib

from . import engine
from .domain import blank
from .narration import paragraphs

NAME = "女工程师 · 像同事聊天"
FILE = engine.HERE / "voice-gallery" / "engineer-conversation" / "sample.wav"
DIGEST = "862494f3283eb13c1872aec3a79396c9a477d6c2139a29b278b70fe98f83d65a"
TRANSCRIPT = (
    "你有没有想过，我们的个人电脑，也可以成为一个人工智能实验室？"
    "借助 AMD Ryzen 处理器、AMD Ray-dee-on 显卡，以及开源 GPU 计算平台 Rock 'em，"
    "我们可以一起探索人工智能背后的计算原理。"
)


def sample():
    data = FILE.read_bytes()

    engine.require(
        hashlib.sha256(data).hexdigest() == DIGEST, "内置样音已变化，请恢复原文件"
    )
    return data


def matches(ref):
    return (
        ref.get("type") == "engineer-v1"
        and ref["sha256"] == DIGEST
        and ref["samples"] == 347520
        and ref["rate"] == 24000
        and ref["spoken_text"] == TRANSCRIPT
    )


def draft():
    # Always create a separate draft. Keep the original recording available for
    # repeated use even after this draft is archived or a new cast is chosen.
    p = blank()
    spoken = engine.spec(p["text"], p["dictionary"])
    engine.require(spoken["spoken_text"] == TRANSCRIPT, "内置样音与朗读文字不一致")
    data = sample()
    key = engine.uid()
    ref = dict(
        **spoken,
        id=key,
        type="engineer-v1",
        description=p["description"],
        host=dict(model=engine.IDS["VoiceDesign"], revision=engine.REVS["VoiceDesign"]),
        params=p["params"].copy(),
        seed=4049559934,
        sha256=DIGEST,
        rate=24000,
        samples=347520,
        seconds=14.48,
        channels=1,
    )
    engine.MEDIA.mkdir(parents=True, exist_ok=True)
    with engine.path(key).open("xb") as out:
        out.write(data)
    engine.verify(ref)
    engine.save(engine.path(key, ".json"), ref)
    p.update(
        name=NAME,
        candidates=[ref],
        selected=key,
        transcript=TRANSCRIPT,
        status="CAST_SELECTED",
        step=3,
    )
    return p


LONG = engine.HERE / "voice-gallery" / "engineer-90s"
LONG_SHA = "d78c7c8daa4247e351f863607bfe2ede590f56d8e3743c35c056a81ae58d1533"


def narration_sample():
    wav = LONG / "sample.wav"
    engine.require(engine.sha(wav) == LONG_SHA, "请恢复分段讲解原文件")
    return wav


def narration_draft():
    body = (LONG / "body.txt").read_text(encoding="utf-8").strip()
    engine.require(len(paragraphs(body)) == 3, "请恢复示例正文")
    p = draft()
    p["tests"] = [body, *p["tests"][1:]]
    return p


def with_opening(recording):
    """Export a separate copy, leaving both originals and auditable traces alone."""
    import io

    import numpy as np
    import soundfile as sf

    engine.require(
        recording.get("host", {}).get("ref_sha") == DIGEST, "请使用定版样音读稿"
    )
    opening, rate = sf.read(io.BytesIO(sample()), dtype="float32")
    body, body_rate = sf.read(engine.verify(recording), dtype="float32")
    engine.require(
        rate == body_rate == 24000 and body.ndim == 1, "正文格式与开场不一致"
    )
    audio = np.concatenate(
        (opening, np.zeros(round(rate * 0.48), dtype="float32"), body)
    )
    out = io.BytesIO()
    sf.write(out, audio, rate, format="WAV", subtype="FLOAT")
    return out.getvalue()
