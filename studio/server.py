"""Standalone single-user Voice Design Studio. No import of the video UI."""

import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from contextlib import asynccontextmanager
from copy import deepcopy

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response

from . import gallery
from .assets import package, snapshot, unpack
from .domain import (
    DEFAULT_VOICE,
    DEFAULTS,
    available,
    blank,
    check_params,
    clone_item,
    invalidate,
    occurrences,
    pick,
    reference,
    stale,
    summary,
    update_dictionary,
)
from .engine import (
    EXAMPLE,
    HERE,
    MODELS,
    REVS,
    ROOT,
    TERMS,
    label,
    load,
    parse,
    path,
    require,
    rules,
    save,
    spec,
    uid,
    verify,
)
from .runtime import acceleration_mode, check_version

PORT = int(os.getenv("VDS_PORT", "8787"))
URL = f"http://127.0.0.1:{PORT}"
STATE = ROOT / "workspace.json"
LOCK = threading.RLock()


def workspace():
    p = blank()
    return dict(active=p["id"], voices={p["id"]: p}, job={})


state = None


@asynccontextmanager
async def lifespan(app):
    # Only a running service may inspect or create the user's workspace.
    global state
    ROOT.mkdir(exist_ok=True, parents=True)
    state = load(STATE) or workspace()
    recover_job()
    yield


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


def active():
    return state["voices"][state["active"]]


def put(p):
    state["active"] = p["id"]
    state["voices"][p["id"]] = p
    state["job"] = {}


def persist():
    save(STATE, state)


def jobdir(j):
    return ROOT / "jobs" / j["id"]


def collect():
    j = state["job"]
    if j.get("state") != "RUNNING":
        return
    folder = jobdir(j)
    p = active()
    while j["done"] < len(j["keys"]):
        i = j["done"]
        r = load(folder / f"{i}.json")
        if not r:
            break
        k = j["keys"][i]
        if k == "design":
            p["candidates"].append(r)
            if not p.get("selected"):
                p.update(status="CANDIDATES_READY")
        elif k in ("before", "after"):
            p["repairs"][k] = r
        elif k == "extra":
            p.setdefault("extras", []).append(r)
        else:
            if k in p["results"]:
                stale(p, k)
            p["results"][k] = r
            p["identity"] = True
            p.update(
                step=4,
                status="IDENTITY_READY"
                if k == "0" and len(p["results"]) == 1
                else "REVIEW_PENDING",
            )
        j["done"] += 1
        persist()
    j.update(load(folder / "progress.json", {}))
    end = load(folder / "end.json")
    if end and end["state"] == "DONE" and j["done"] < len(j["keys"]):
        # The final result may have landed between the last read and the end marker.
        if (folder / f"{j['done']}.json").exists():
            return collect()
        end = dict(state="FAILED", message="结果文件缺失，请重试")
    if end:
        j.update(end, elapsed=time.time() - j["start"])
        persist()


def run(folder):
    try:
        with (folder / "run.log").open("wb") as log:
            proc = subprocess.Popen(
                [sys.executable, "-u", "-m", "studio.engine", str(folder)],
                cwd=HERE,
                stdout=log,
                stderr=log,
                env=os.environ | {"PYTHONUTF8": "1"},
            )
            save(folder / "pid.json", proc.pid)
            proc.wait()
    finally:
        with LOCK:
            if not (folder / "end.json").exists():
                save(
                    folder / "end.json",
                    dict(
                        state="FAILED",
                        message="推理进程退出，请检查驱动、可用内存和日志后重试",
                    ),
                )
            collect()


def runtime_error():
    try:
        check_version()
    except ImportError:
        return "当前环境未安装 qwen-tts。可编辑草稿。要使用语音合成，请在支持的 Windows 电脑上运行 setup.bat。"
    except RuntimeError as exc:
        return str(exc)
    return ""


def acceleration_enabled():
    return acceleration_mode() == "auto" and state.get("accelerate", True)


def submit(kind, items, keys, title, ref=None, download=False, accelerate=None):
    error = runtime_error()
    require(not error, error)
    require(
        available(kind) or download,
        "请先下载本步骤的语音模型。已有录音会保留。",
    )
    if accelerate is None:
        accelerate = acceleration_enabled()
    accelerate = bool(accelerate and not download and acceleration_mode() == "auto")
    j = dict(
        id=uid(),
        keys=keys,
        start=time.time(),
        done=0,
        state="RUNNING",
        message="正在准备",
        seeds=[s["seed"] for s in items],
        accelerate=accelerate,
    )
    folder = jobdir(j)
    folder.mkdir(parents=True)
    save(
        folder / "request.json",
        dict(
            kind=kind,
            items=items,
            title=title,
            ref=ref,
            download=download,
            accelerate=accelerate,
        ),
    )
    state["job"] = j
    persist()
    threading.Thread(target=run, args=(folder,), daemon=True).start()


def design(p, q):
    check_params(p)
    description = label(p["description"])
    s = spec(p["text"], p["dictionary"]) | dict(
        description=description, params=p["params"]
    )
    n = p["count"]
    seed = p["seed"]
    if q["action"] == "more" or seed is None:
        used = {r["seed"] for r in p["candidates"]}
        while True:
            seed = secrets.randbits(32)
            if not any((seed + i) % 2**32 in used for i in range(n)):
                break
    seeds = [(seed + i) % 2**32 for i in range(n)]
    if q["action"] == "repeat":
        r = pick(p, q["id"])
        require(not gallery.matches(r), "这条样音已经剪辑，请直接使用定版录音")
        require(r["host"]["revision"] == REVS["VoiceDesign"], "模型版本已变化")
        seeds = [r["seed"]]
        s = {k: r[k] for k in s}
        s["compare_to"] = {"id": r["id"], "sha256": r["sha256"]}
    p["step"] = 2
    submit(
        "VoiceDesign",
        [s | dict(seed=x) for x in seeds],
        ["design"] * len(seeds),
        "声音",
    )


def edit(p, fields):
    for k, v in fields.items():
        if k in (
            "description",
            "text",
            "name",
            "transcript",
            "purpose",
            "notes",
            "custom",
        ):
            require(isinstance(v, str), "请填写文字")
        elif k == "dictionary":
            rules(v)
        elif k == "tests":
            require(len(v) == 3 and all(isinstance(t, str) for t in v), "需要三篇文案")
        elif k not in ("params", "count", "seed", "feedback", "scores", "checks"):
            raise ValueError("未知输入")
        if k == "feedback":
            require(
                isinstance(v, dict) and all(isinstance(x, str) for x in v.values()),
                "反馈应为文字",
            )
        if k == "scores":
            require(
                isinstance(v, list)
                and (
                    not v
                    or len(v) == 7
                    and all(type(n) is int and 0 <= n <= 100 for n in v)
                ),
                "评分需七项 0–100 分",
            )
            p["rechecked"] = False
        p[k] = v
    check_params(p)


def action(q):
    a = q["action"]
    p = active()
    j = state["job"]
    if a == "cancel" and j.get("state") == "RUNNING":
        (jobdir(j) / "cancel").touch()
        return
    require(j.get("state") != "RUNNING", "已有任务运行中")
    if a == "acceleration":
        require(acceleration_mode() == "auto", "当前服务未开启加速")
        require(type(q.get("enabled")) is bool, "请选择生成方式")
        state["accelerate"] = q["enabled"]
        return
    if a == "engineerDemo":
        return put(gallery.narration_draft())
    if a == "engineer":
        return put(gallery.draft())
    if a == "new":
        return put(blank())
    if a == "open":
        require(q["id"] in state["voices"], "不存在")
        return put(state["voices"][q["id"]])
    if a == "archive":
        p["archived"] = not p.get("archived")
        return
    if a == "prepare":
        require(q["kind"] in REVS, "未知模型")
        return submit(q["kind"], [], [], "下载", download=True)
    if a == "folder":
        os.startfile(str(ROOT / p.get("folder", "")))
        return
    if a == "audition":
        require(p.get("identity"), "请先确认样音并生成第一篇新稿")
        if p["status"] == "APPROVED":
            p = fork(p)
        p["custom"] = label(q["text"])
        return identity_action(p, q | {"action": "extra"})
    if a == "copy":
        return fork(p)
    require(p["status"] != "APPROVED", "正式版本不可修改。请创建新版本")
    if a == "edit":
        fields = q["fields"]
        changed = {k for k, v in fields.items() if p.get(k) != v}
        if changed == {"dictionary"} and p.get("identity"):
            d = fields["dictionary"]
            rules(d)
            p = fork(p)
            p["history"].append({"dictionary": p["dictionary"], "time": time.time()})
            update_dictionary(p, d)
            return
        if p["candidates"] and changed & {
            "description",
            "text",
            "params",
            "dictionary",
        }:
            fresh = blank()
            fresh.update(
                {
                    k: p[k]
                    for k in (
                        "description",
                        "text",
                        "params",
                        "dictionary",
                        "seed",
                        "count",
                        "name",
                    )
                }
            )
            fresh.update(parent=p["id"], revision=p["revision"] + 1)
            put(fresh)
            p = fresh
        if changed & {
            "tests",
            "transcript",
            "dictionary",
            "params",
            "description",
            "text",
        }:
            state["job"] = {}
        if p.get("confirmed") and "transcript" in changed:
            invalidate(p)
        if "tests" in changed:
            for i, t in enumerate(fields["tests"]):
                if t != p["tests"][i]:
                    stale(p, str(i))
        return edit(p, fields)
    if a == "step":
        n = q["step"]
        require(type(n) is int, "步骤无效")
        require(
            1 <= n <= 5
            and (n == 1 or p["candidates"])
            and (n < 3 or p.get("selected"))
            and (n < 4 or p.get("confirmed") and p.get("identity")),
            "请先完成前面的步骤",
        )
        p["step"] = n
    elif a in ("design", "more", "repeat"):
        design(p, q)
    elif a == "retry":
        require(j.get("state") in ("FAILED", "CANCELLED"), "没有可重试任务")
        req = load(jobdir(j) / "request.json")
        i = j["done"]
        req["items"] = req["items"][i : i + 1]
        submit(**req, keys=j["keys"][i : i + 1])
    elif a == "choose":
        r = pick(p, q["id"])
        if p.get("selected") != r["id"]:
            invalidate(p)
            state["job"] = {}
            p.update(
                selected=r["id"], transcript=r["spoken_text"], status="CAST_SELECTED"
            )
        p.update(step=3)
    else:
        identity_action(p, q)


@app.middleware("http")
async def local(req, call_next):
    if (
        req.headers.get("host") != URL[7:]
        or req.headers.get("origin", URL) != URL
        or req.method == "POST"
        and req.headers.get("x-vds") != "1"
    ):
        return JSONResponse({"error": "仅允许本机应用访问"}, 403)
    res = await call_next(req)
    res.headers["Content-Security-Policy"] = (
        "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
    )
    res.headers["Cache-Control"] = "no-store"
    return res


@app.get("/")
def home():
    return FileResponse(HERE / "studio/web/vds.html")


@app.get("/ui/{name}")
def ui(name: str):
    if name in ("vds.js", "vds.css"):
        return FileResponse(HERE / "studio/web" / name)
    return JSONResponse({}, 404)


@app.get("/engineer.wav")
def engineer_sample():
    try:
        return Response(gallery.sample(), media_type="audio/wav")
    except (OSError, ValueError):
        return JSONResponse({"error": "请恢复案例库中的定版样音"}, 409)


@app.get("/engineer-90s.wav")
def narration_sample():
    try:
        return FileResponse(gallery.narration_sample(), media_type="audio/wav")
    except (OSError, ValueError):
        return JSONResponse({"error": "请恢复案例库中的分段讲解"}, 409)


@app.get("/narration/{id}")
def narration_export(id: str):
    try:
        meta = load(path(id, ".json"), {})
        require(meta.get("id") == id, "请先生成正文")
        return Response(gallery.with_opening(meta), media_type="audio/wav")
    except (OSError, ValueError, KeyError):
        return JSONResponse({"error": "无法拼接，请检查开场和正文原文件"}, 409)


@app.get("/audio/{id}")
def audio(id: str, listen: bool = False):
    if not re.fullmatch("[a-f0-9]{24}", id):
        return JSONResponse({}, 404)
    p = path(id, ".listen.wav" if listen else ".wav")
    if not p.exists():
        return JSONResponse({}, 404)
    from .runtime import sha

    meta = load(path(id, ".json"))
    if meta and sha(p) != (meta.get("listen", {}) if listen else meta).get("sha256"):
        return JSONResponse({"error": "音频校验失败"}, 409)
    return FileResponse(p, media_type="audio/wav")


@app.get("/listening/{id}")
def listening_copy(
    id: str, pace: bool = False, room: bool = False, listen: bool = False
):
    """Use the same checked source as the player. Never replace the original."""
    if not (pace or room):
        return JSONResponse({"error": "请先选择一项调节。"}, 400)
    source = audio(id, listen)
    if not isinstance(source, FileResponse):
        return source
    timing_source = None
    if pace and listen:
        original = audio(id)
        if not isinstance(original, FileResponse):
            return original
        timing_source = original.path
    from .listening import render_copy

    try:
        content = render_copy(
            source.path, pace=pace, room=room, timing_source=timing_source
        )
    except ImportError:
        return JSONResponse({"error": "缺少音频处理组件，请检查工作室安装。"}, 503)
    except (ValueError, RuntimeError, OSError):
        return JSONResponse({"error": "这条录音暂时无法调节，可以继续听原音。"}, 422)
    return Response(content=content, media_type="audio/wav")


def comparison():
    """Optional, read-only audition set. Keep edits out of the model references."""
    try:
        bundle = load(ROOT / "comparison.json")
        if not bundle or not 2 <= len(bundle["takes"]) <= 6:
            return None
        takes = []
        for t in bundle["takes"]:
            key = t["id"]
            if not path(key).is_file() or not path(key, ".json").is_file():
                return None
            takes.append(dict(id=key, name=label(t["name"]), note=label(t["note"])))
        result = dict(title=label(bundle["title"]), takes=takes)
        cues = bundle.get("cues")
        if (
            isinstance(cues, list)
            and 1 <= len(cues) <= 8
            and all(
                isinstance(cue, list)
                and len(cue) == 2
                and type(cue[0]) in (int, float)
                and 0 <= cue[0] < 86400
                and isinstance(cue[1], str)
                and cue[1].strip()
                for cue in cues
            )
            and cues[0][0] == 0
            and all(a[0] < b[0] for a, b in zip(cues, cues[1:]))
        ):
            result["cues"] = cues
        return result
    except (KeyError, TypeError, OSError, ValueError):
        # A partial or invalid optional set must not prevent opening a draft.
        return None


@app.get("/state")
def view():
    with LOCK:
        collect()
        p = active()
        j = state["job"].copy()
        if j.get("state") == "RUNNING":
            j["elapsed"] = time.time() - j["start"]
        if j:
            log = jobdir(j) / "run.log"
            j["log"] = (
                log.read_text("utf8", errors="replace")[-4000:] if log.exists() else ""
            )
        lib = [
            {
                k: v.get(k)
                for k in (
                    "id",
                    "name",
                    "status",
                    "step",
                    "revision",
                    "selected",
                    "archived",
                    "identity",
                )
            }
            | {
                "preview": v["candidates"][0]["id"]
                if not v.get("selected") and len(v["candidates"]) == 1
                else None
            }
            for v in state["voices"].values()
        ]
        return deepcopy(
            dict(
                application="VoiceDesignStudio",
                engineer=gallery.NAME if gallery.FILE.is_file() else None,
                opening_sha=gallery.DIGEST,
                long_sample=(gallery.LONG / "sample.wav").is_file(),
                comparison=comparison(),
                acceleration=acceleration_enabled()
                if acceleration_mode() == "auto"
                else None,
                runtime_error=runtime_error(),
                p=p,
                lib=lib,
                job=j,
                example=EXAMPLE,
                default_voice=DEFAULT_VOICE,
                defaults=DEFAULTS,
                terms=TERMS,
                models={k: available(k) for k in REVS},
                revs=REVS,
                hardware=load(ROOT / "VoiceDesign.json"),
                root=str(ROOT),
                cache=str(MODELS),
                free=shutil.disk_usage(ROOT).free,
                preview=spec(p["text"], p["dictionary"])["spoken_text"]
                if p["text"].strip()
                else "",
                **summary(p),
            )
        )


@app.post("/do")
async def change(req: Request):
    global state
    body = await req.body()
    with LOCK:
        collect()
        old = deepcopy(state)
        try:
            q = parse(body.decode())
            require(
                q.get("voice", state["active"]) == state["active"],
                "工作区已切换，请刷新",
            )
            if q["action"] == "export":
                return {"id": package(active(), q["kind"])}
            if q["action"] == "dictionary":
                q = dict(action="edit", fields=dict(dictionary=parse(q["raw"])))
            action(q)
            persist()
            return {"ok": True}
        except Exception as e:
            state = old
            return JSONResponse(dict(error=str(e)), 400)


def recover_job():
    import psutil

    j = state["job"]
    if j.get("state") == "RUNNING":
        folder = jobdir(j)
        if (
            not psutil.pid_exists(load(folder / "pid.json", -1))
            and not (folder / "end.json").exists()
        ):
            save(
                folder / "end.json",
                dict(state="FAILED", message="上次任务中断，已保留完成的音频"),
            )
        collect()


def startup():
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=PORT, access_log=False)


def launch():
    with socket.socket() as sock:
        if sock.connect_ex(("127.0.0.1", PORT)):
            ROOT.mkdir(exist_ok=True, parents=True)
            log = open(ROOT / "service.log", "ab")
            subprocess.Popen(
                [sys.executable, str(HERE / "voice_design.py")],
                cwd=HERE,
                stdout=log,
                stderr=log,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            log.close()
    for i in range(80):
        try:
            with urllib.request.urlopen(URL + "/state", timeout=1) as r:
                require(b'"VoiceDesignStudio"' in r.read(), "端口被占用")
            return webbrowser.open(URL)
        except OSError:
            time.sleep(0.25)
    raise RuntimeError("本地服务未启动，请查看 voice_assets/service.log")


def fork(p):
    new = deepcopy(p)
    new.update(
        id=uid(),
        parent=p["id"],
        revision=p["revision"] + 1,
        status="DRAFT",
        archived=False,
    )
    new.pop("folder", None)
    new.pop("approved", None)
    put(new)
    return new


def identity_action(p, q):
    a = q["action"]
    k = q.get("key", "0")
    if a == "fix":
        require(
            q.get("confirm") == [True] * 3 and p["name"].strip(),
            "请填写名称并完成三项试听确认",
        )
        ref = reference(p)
        require(available("Base"), "请先下载试读新稿模型")
        p["confirmed"] = dict(
            time=time.time(),
            sha=ref["sha256"],
            original=ref["spoken_text"],
            transcript=p["transcript"],
            checks=q["confirm"],
        )
        submit(
            "Base",
            [clone_item(p, p["tests"][0], continuous=q.get("continuous") is True)],
            ["0"],
            "新稿 A",
            ref,
        )
        return
    require(p.get("confirmed"), "请先确认样音")
    ref = reference(p)
    if a in ("test", "remaining", "extra"):
        require(p.get("identity"), "请先用选好的声音生成第一篇新稿")
        keys = (
            [k]
            if a == "test"
            else ["extra"]
            if a == "extra"
            else [i for i in "012" if i not in p["results"]]
        )
        require(
            keys and all(i in ("0", "1", "2", "extra") for i in keys),
            "请选择要重试的新稿",
        )
        items = [
            clone_item(
                p,
                p["custom"] if i == "extra" else p["tests"][int(i)],
                continuous=q.get("continuous") is True,
            )
            for i in keys
        ]
        submit("Base", items, keys, "新文案", ref)
    elif a == "review":
        r = p["results"][k]
        require(q["sha"] == r["sha256"], "音频已更新，请重新试听")
        v = q["review"]
        allowed = {
            str(pos) + "-" + term
            for term, positions in occurrences(r["display_text"]).items()
            for pos in positions
        }
        require(
            v["terms"].keys() <= allowed
            and len(v["answers"]) == 3
            and all(
                type(n) is int and n in (0, 1, 2)
                for n in [*v["terms"].values(), *v["answers"]]
            )
            and type(v["complete"]) is bool
            and type(v["pause"]) is bool,
            "听审数据无效",
        )
        require(isinstance(v.get("issue", ""), str), "无效问题记录")
        p["reviews"][k] = v | dict(sha=r["sha256"], time=time.time())
        p.update(status="REVIEW_PENDING", rechecked=False)
    elif a == "repair":
        r = p["results"][k]
        term = label(q["term"])
        pos = q["pos"]
        require(
            pos in occurrences(r["display_text"]).get(term, [])
            and p["reviews"][k]["terms"][str(pos) + "-" + term] == 2,
            "请先标记错误位置",
        )
        d = rules(p["dictionary"])
        value = label(q["value"])
        t = r["display_text"]
        start = max(t.rfind(c, 0, pos) for c in "。？！\n") + 1
        end = min([n + 1 for c in "。？！\n" if (n := t.find(c, pos)) >= 0] or [len(t)])
        context = t[start:end]
        items = [
            spec(context, m) | dict(seed=r["seed"], params=r["params"])
            for m in (d, d | {term: value})
        ]
        require(
            items[0]["spoken_text"] != items[1]["spoken_text"],
            "朗读没有变化，请核对较长词组或候选拼写",
        )
        p["repairs"] = dict(term=term, value=value, key=k, pos=pos, sha=r["sha256"])
        submit("Base", items, ["before", "after"], "同句对比", ref)
    elif a == "resolve":
        rep = p["repairs"]
        require(
            p["reviews"][rep["key"]]["terms"].get(str(rep["pos"]) + "-" + rep["term"])
            == 2,
            "该问题标记已变化，请重新对比",
        )
        require(
            rep["sha"] == p["results"][rep["key"]]["sha256"]
            and q["decision"] in ("correct", "wrong", "best"),
            "请重新试听",
        )
        for name in ["before", "after"]:
            verify(rep[name])
        rep.update(decision=q["decision"], time=time.time())
        p["history"].append(dict(comparison=deepcopy(rep), dictionary=p["dictionary"]))
        if q["decision"] != "best":
            return
        d = deepcopy(p["dictionary"])
        term = rep["term"]
        if "version" in d:
            if term in d["verified_passthrough"]:
                d["verified_passthrough"].remove(term)
            d[
                "verified_prosody_rules"
                if term in d["verified_prosody_rules"]
                else "replacements"
            ][term] = rep["value"]
            d["version"] += "-r" + str(p["revision"] + 1)
        else:
            d[term] = rep["value"]
            d = {
                "version": "local-r" + str(p["revision"] + 1),
                "strategy": "minimal_correction",
                "validated_voice": p["name"],
                "preserve_subtitle_original": True,
                "replacements": d,
                "verified_passthrough": [],
                "verified_prosody_rules": {},
            }
        rules(d)
        p["revision"] += 1
        update_dictionary(p, d)
    elif a == "recheck":
        require(p["notes"].strip(), "请先写明复审说明")
        p["rechecked"] = True
    elif a == "approve":
        require(
            q.get("confirm") is True and summary(p)["ready"], "听审未完成，不能正式保存"
        )
        require(
            ref["sha256"] == p["confirmed"]["sha"]
            and p["transcript"] == p["confirmed"]["transcript"],
            "样音或文字有改动，请重新确认",
        )
        from .engine import hash_text

        for key, r in p["results"].items():
            verify(r)
            require(
                r["host"]["ref_sha"] == ref["sha256"]
                and r["host"]["ref_text_sha"] == hash_text(p["transcript"])
                and r["host"]["revision"] == REVS["Base"]
                and r["display_text"] == p["tests"][int(key)]
                and r["spoken_text"]
                == spec(r["display_text"], p["dictionary"])["spoken_text"],
                "声音、词典或文案已变化，需要重新验证",
            )
        approved = deepcopy(p)
        approved.update(status="APPROVED", approved=time.time())
        approved["folder"] = snapshot(approved)
        put(approved)
    else:
        raise ValueError("未知操作")


@app.get("/download/{id}")
def download(id: str):
    if re.fullmatch("[a-f0-9]{24}", id) and (ROOT / (id + ".zip")).is_file():
        return FileResponse(ROOT / (id + ".zip"), filename="Voice-" + id + ".zip")
    return JSONResponse({}, 404)


@app.post("/import")
async def import_package(req: Request):
    try:
        raw = bytearray()
        async for chunk in req.stream():
            require(len(raw) + len(chunk) <= 512 * 1024**2, "身份包超过 512 MiB")
            raw.extend(chunk)
        with LOCK:
            require(state["job"].get("state") != "RUNNING", "请等待任务完成")
            put(unpack(raw))
            persist()
            return {"ok": True}
    except Exception as exc:
        return JSONResponse({"error": "无法导入，请检查原始身份包。" + str(exc)}, 400)
