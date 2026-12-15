"""The published, edited reference is never recreated from a random seed."""

import hashlib

from . import engine
from .domain import blank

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
