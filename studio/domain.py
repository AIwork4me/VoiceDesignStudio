"""Voice state, revision rules and per-occurrence human review gates."""

import re

from .engine import (
    DICT,
    EXAMPLE,
    MODELS,
    REVS,
    TERMS,
    defaults,
    label,
    require,
    spec,
    uid,
    verify,
)
from .narration import paragraphs

DEFAULTS = defaults() or dict(
    temperature=0.9,
    top_k=50,
    top_p=1.0,
    do_sample=True,
    repetition_penalty=1.05,
    subtalker_dosample=True,
    subtalker_temperature=0.9,
    subtalker_top_k=50,
    subtalker_top_p=1.0,
    max_new_tokens=8192,
)

DEFAULT_VOICE = {
    "name": "女工程师 · 科技讲解",
    "description": (
        "一位三十岁左右的女工程师，热爱技术，思维敏捷，善于把复杂问题讲明白。"
        "中低音，声线温暖通透，带自然的胸腔共鸣。"
        "你正和身边的同事一起看屏幕，兴致勃勃地解释刚发现的规律。"
        "用日常交谈的音量，语速明快，顺着思路往前讲。"
        "问完就接着说，相关的词一气呵成，讲到关键差别才稍作停顿，轻轻强调那个词。"
        "句尾利落收住。"
        "普通话自然，英文术语和数字清楚地融进句子里。"
    ),
}


def blank():
    return dict(
        id=uid(),
        revision=1,
        name=DEFAULT_VOICE["name"],
        status="DRAFT",
        step=1,
        description=DEFAULT_VOICE["description"],
        text=EXAMPLE["text"],
        dictionary=DICT,
        params=DEFAULTS | dict(language="Auto", non_streaming_mode=True),
        count=3,
        seed=None,
        candidates=[],
        feedback={},
        tests=EXAMPLE["tests"].copy(),
        results={},
        reviews={},
        history=[],
        checks=[],
        scores=[],
        notes="",
        purpose="科技讲解",
        transcript="",
        repairs={},
    )


def available(k):
    return all(
        (MODELS / REVS[k] / f).is_file()
        for f in [
            "model.safetensors",
            "config.json",
            "generation_config.json",
            "speech_tokenizer/model.safetensors",
            "tokenizer_config.json",
            "vocab.json",
        ]
    )


def check_params(p):
    c = p["params"]
    require(
        c.keys() == DEFAULTS.keys() | {"language", "non_streaming_mode"}
        and c["non_streaming_mode"] is True,
        "采样配置字段不匹配",
    )
    require(
        c["language"].lower()
        in [
            "auto",
            "chinese",
            "english",
            "japanese",
            "french",
            "german",
            "italian",
            "korean",
            "portuguese",
            "russian",
            "spanish",
        ],
        "语言不可用",
    )
    for k in DEFAULTS:
        x = c[k]
        if k in ("do_sample", "subtalker_dosample"):
            require(type(x) is bool, k + " 必须为开关")
        elif k.endswith("top_k"):
            require(type(x) is int and 0 <= x <= 2048, "Top-k 应为 0–2048 的整数")
        elif k == "max_new_tokens":
            require(x == DEFAULTS[k], "生成预算不匹配")
        else:
            require(
                type(x) in (int, float) and 0 < x <= (1 if k.endswith("top_p") else 10),
                k + " 超出范围",
            )
    require(type(p["count"]) is int and 1 <= p["count"] <= 5, "候选数量为 1–5")
    require(
        p["seed"] is None or type(p["seed"]) is int and 0 <= p["seed"] < 2**32,
        "随机编号请填 0 到 4294967295 的整数",
    )


def pick(p, id=None):
    r = next((r for r in p["candidates"] if r["id"] == (id or p.get("selected"))), None)
    require(r, "请先选择候选")
    verify(r)
    return r


def reference(p):
    return pick(p) | dict(transcript=label(p["transcript"]))


def stale(p, k):
    r = p["results"].pop(k, None)
    if r:
        p["history"].append(
            dict(
                status="STALE",
                key=k,
                result=r,
                review=p["reviews"].pop(k, {}),
                scores=p["scores"],
            )
        )
        p.update(scores=[], repairs={}, status="REVIEW_PENDING")


def invalidate(p):
    for k in list(p["results"]):
        stale(p, k)
    if p.get("confirmed"):
        p["history"].append(
            dict(
                status="STALE",
                ref=p["selected"],
                transcript=p["transcript"],
                confirmed=p["confirmed"],
            )
        )
        p["revision"] += 1
    p.update(
        confirmed=None,
        identity=False,
        checks=[],
        repairs={},
        extras=[],
        status="CAST_SELECTED",
    )


def occurrences(text):
    return {
        term: [
            m.start()
            for m in re.finditer(
                r"(?<![a-zA-Z0-9_])" + re.escape(term) + r"(?![a-zA-Z0-9_])", text
            )
        ]
        for term in TERMS
        if term in text
        and re.search(
            r"(?<![a-zA-Z0-9_])" + re.escape(term) + r"(?![a-zA-Z0-9_])", text
        )
    }


def summary(p):
    covered = set()
    todo = []
    hits = {}
    passed = set()
    bad = set()
    review_status = {}
    if not p["name"].strip():
        todo.append("填写声音名称")
    if not p.get("confirmed") or not p.get("identity"):
        todo.append("在第 3 步确认样音和朗读内容")
    for k in "012":
        title = "ABC"[int(k)]
        r = p["results"].get(k)
        if not r:
            review_status[k] = "待生成"
            todo.append("生成新稿 " + title)
            continue
        v = p["reviews"].get(k, {})
        incomplete = (
            v.get("answers") != [1, 1, 1]
            or not v.get("complete")
            or not v.get("pause")
            or v.get("sha") != r["sha256"]
        )
        if incomplete:
            todo.append("听完新稿 " + title + "，完成三项评价和两项确认")
        unchecked = 0
        hits[k] = occurrences(r["display_text"])
        for term, positions in hits[k].items():
            covered.add(term)
            if all(
                v.get("terms", {}).get(str(pos) + "-" + term) == 1 for pos in positions
            ):
                passed.add(term)
            else:
                bad.add(term)
                unchecked += 1
        review_status[k] = (
            "待评价" if incomplete else "待核对读音" if unchecked else "已核对"
        )
    have_all = all(k in p["results"] for k in "012")
    if have_all and len({p["results"][k]["spoken_text"].strip() for k in "012"}) < 3:
        todo.append("三篇新稿的朗读内容需要互不相同")
    passed -= bad
    if bad:
        todo.append(f"{len(bad)} 项术语或停顿待逐次核对")
    if have_all and len(covered) < len(TERMS):
        todo.append("未覆盖 " + "、".join(t for t in TERMS if t not in covered))
    score = None
    if p["scores"]:
        score = (
            sum(
                x * w
                for x, w in zip(p["scores"], [20, 15, 20, 10, 10, 15, 10], strict=True)
            )
            / 100
        )
        if score < 90 and not (p.get("rechecked") and p["notes"].strip()):
            todo.append("评分低于建议值 90，请记录说明并复审")
    return dict(
        ready=not todo,
        review_status=review_status,
        todo=todo,
        hits=hits,
        passed=len(passed),
        covered=len(covered),
        score=score,
    )


def clone_item(p, text, *, continuous=False):
    return spec(text, p["dictionary"]) | dict(
        segment=not continuous and len(paragraphs(text)) > 1,
        params=defaults("Base")
        | dict(language=p["params"]["language"], non_streaming_mode=True),
        seed=97 if pick(p).get("type") == "engineer-v1" else 42,
    )


def update_dictionary(p, d):
    p.update(dictionary=d, repairs={})
    for key, r in list(p["results"].items()):
        if spec(r["display_text"], d)["spoken_text"] != r["spoken_text"]:
            stale(p, key)
