"""Portable voice identity archives. Imported voices always need a fresh review."""

import shutil
import time

from . import gallery
from .domain import blank, check_params, reference
from .engine import (
    IDS,
    REVS,
    ROOT,
    label,
    parse,
    path,
    require,
    rules,
    save,
    spec,
    uid,
    verify,
)


def snapshot(p, kind="identity"):
    import tempfile

    from .runtime import sha

    ref = reference(p)
    target = ROOT / (p["id"] + "-v" + str(p["revision"]) + "-" + uid())
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        from pathlib import Path

        directory = Path(tmp) / "voice"
        directory.mkdir()

        def write(name, text):
            (directory / name).write_bytes(text.encode())

        write("voice_description.txt", ref["description"])
        d = p["dictionary"]
        if kind == "spec":
            mapping = rules(d)
            save(
                directory / "pronunciation_dictionary.json",
                {
                    k: v
                    for k, v in mapping.items()
                    if k != v or any(other in k for other in mapping if other != k)
                },
            )
            save(directory / "metadata.json", d)
        else:
            require(kind == "identity", "导出类型无效")
            write("reference_display_text.txt", ref["display_text"])
            write("ref_text.txt", p["transcript"])
            shutil.copyfile(verify(ref), directory / "reference.wav")
            save(directory / "pronunciation_dictionary.json", d)
            save(
                directory / "generation_config.json",
                dict(
                    reference=ref,
                    results=p["results"],
                    params=p["params"],
                    models=IDS,
                    revisions=REVS,
                ),
            )
            save(
                directory / "review.json",
                {
                    k: p.get(k)
                    for k in ("confirmed", "reviews", "history", "notes", "scores")
                },
            )
            (directory / "samples").mkdir()
            for k, r in p["results"].items():
                shutil.copyfile(verify(r), directory / "samples" / (k + ".wav"))
            files = {
                x.relative_to(directory).as_posix(): sha(x)
                for x in directory.rglob("*")
                if x.is_file()
            }
            save(
                directory / "manifest.json",
                dict(
                    schema_version=1,
                    origin="VDS VoiceDesign",
                    voice_id=p["id"],
                    revision=p["revision"],
                    name=p["name"],
                    purpose=p["purpose"],
                    status="APPROVED" if p["status"] == "APPROVED" else "DRAFT",
                    created=time.time(),
                    models=IDS,
                    revisions=REVS,
                    params=ref["params"],
                    host=ref["host"],
                    reference_sha256=ref["sha256"],
                    ref_text_sha256=files["ref_text.txt"],
                    description_sha256=files["voice_description.txt"],
                    dictionary_sha256=files["pronunciation_dictionary.json"],
                    files=files,
                ),
            )
            files["manifest.json"] = sha(directory / "manifest.json")
            write(
                "SHA256SUMS.txt",
                "".join(f"{val}  {key}\n" for key, val in files.items()),
            )
        directory.rename(target)
    return target.name


def package(p, kind):
    from zipfile import ZipFile

    require(kind in ("spec", "identity"), "无效格式")
    folder = ROOT / snapshot(p, kind)
    id = uid()
    dest = ROOT / (id + ".zip")
    with ZipFile(dest.with_suffix(".tmp"), "x") as z:
        for f in folder.rglob("*"):
            if f.is_file():
                z.write(f, f.relative_to(folder).as_posix())
    dest.with_suffix(".tmp").rename(dest)
    return id


def unpack(raw):
    import hashlib
    import io
    import zipfile

    from .engine import MEDIA, hash_text, inspect_audio

    allowed = set(
        [
            "manifest.json",
            "voice_description.txt",
            "reference.wav",
            "ref_text.txt",
            "reference_display_text.txt",
            "pronunciation_dictionary.json",
            "review.json",
            "generation_config.json",
            "SHA256SUMS.txt",
        ]
    )
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = set(z.namelist())
        require(
            len(names) == len(z.infolist())
            and allowed <= names <= allowed | {f"samples/{i}.wav" for i in range(3)},
            "身份包文件缺失、重复或路径不安全",
        )
        require(
            sum(i.file_size for i in z.infolist()) < 512 * 1024**2,
            "解压超过 512 MiB，请检查文件",
        )
        files = {name: z.read(name) for name in names}

    def read(name):
        return files[name].decode("utf8")

    m = parse(read("manifest.json"))
    require(
        m["schema_version"] == 1
        and m["origin"] == "VDS VoiceDesign"
        and m["models"] == IDS
        and m["revisions"] == REVS,
        "模型 revision 或来源不兼容，请使用对应版本",
    )
    hashes = {
        k: hashlib.sha256(v).hexdigest()
        for k, v in files.items()
        if k not in ("manifest.json", "SHA256SUMS.txt")
    }
    require(m["files"] == hashes, "身份包 SHA256 校验失败")
    sums = hashes | {
        "manifest.json": hashlib.sha256(files["manifest.json"]).hexdigest()
    }
    require(
        sorted(read("SHA256SUMS.txt").splitlines())
        == sorted(f"{v}  {k}" for k, v in sums.items()),
        "清单损坏",
    )
    cfg = parse(read("generation_config.json"))
    review = parse(read("review.json"))
    ref = cfg["reference"]
    d = parse(read("pronunciation_dictionary.json"))
    rules(d)
    desc = label(read("voice_description.txt"))
    transcript = label(read("ref_text.txt"))
    display = label(read("reference_display_text.txt"))
    edited = ref.get("type") == "engineer-v1"
    if edited:
        require(gallery.matches(ref), "定版女工程师的样音或朗读文字已变化")
    require(
        cfg["models"] == IDS
        and cfg["revisions"] == REVS
        and ref["host"] == m["host"]
        and ref["host"]["revision"] == REVS["VoiceDesign"]
        and ref["host"]["model"] == IDS["VoiceDesign"]
        and (
            edited
            or (
                ref["trace"]["instruct_sha256"] == hash_text(desc)
                and ref["trace"]["eos"] is True
            )
        )
        and ref["description"] == desc
        and ref["display_text"] == display
        and ref["sha256"] == m["reference_sha256"] == hashes["reference.wav"]
        and ref["params"] == m["params"] == cfg["params"],
        "参考来源或配置不一致",
    )
    for field, name in [
        ("ref_text", "ref_text.txt"),
        ("description", "voice_description.txt"),
        ("dictionary", "pronunciation_dictionary.json"),
    ]:
        require(m[field + "_sha256"] == hashes[name], "元数据校验失败")
    require(
        spec(display, ref["dictionary"])["spoken_text"] == ref["spoken_text"],
        "参考朗读记录不一致",
    )
    require(
        {f"samples/{k}.wav" for k in cfg["results"]} == names - allowed,
        "样本清单不完整",
    )
    for k, r in cfg["results"].items():
        require(
            r["sha256"] == hashes[f"samples/{k}.wav"]
            and r["host"]["revision"] == REVS["Base"],
            "样本不兼容",
        )
    p = blank()
    p.update(
        name=label(m["name"]),
        purpose=label(m["purpose"] or "讲解"),
        description=desc,
        text=display,
        transcript=transcript,
        dictionary=d,
        params=cfg["params"],
        step=3,
        revision=int(m["revision"]) + 1,
        status="CAST_SELECTED",
        history=[dict(status="STALE", source=m, review=review)],
    )
    check_params(p)
    MEDIA.mkdir(exist_ok=True)
    id = uid()
    tmp = path(id, ".tmp")
    tmp.write_bytes(files["reference.wav"])
    try:
        info = inspect_audio(tmp)
        require(
            info["rate"] == 24000
            and ref["samples"] == info["samples"]
            and (
                edited
                or ref["trace"]["generated_tokens"] * 1920 == info["samples"] + 1920
            ),
            "参考 WAV 与合成记录不符",
        )
        tmp.rename(path(id))
    finally:
        tmp.unlink(missing_ok=True)
    ref.pop("listen", None)
    ref.update(info, id=id)
    save(path(id, ".json"), ref)
    p.update(candidates=[ref], selected=id)
    return p
