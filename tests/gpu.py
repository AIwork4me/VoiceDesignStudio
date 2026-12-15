"""Real browser checks in disposable local workspaces only, never attest to voice quality."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

from studio.engine import DICT, HERE, hash_text, spec
from studio.runtime import load, save

from .browser import click, get, server, url


def fidelity(p, root):
    cases = []
    with server(root):
        p.goto(url)
        p.wait_for_selector("#description")
        p.locator("summary").filter(has_text="更多设置").click()
        p.fill("#temperature", "0.72")
        p.select_option("#mode", "1")
        p.fill("#seed", "778")
        p.wait_for_timeout(900)
        assert get()["p"]["params"]["temperature"] == 0.72 and get()["p"]["seed"] == 778
        for n in (999, 1000, 1001, 4096, 10000):
            start = "  温暖 🌟 科普。\nEnglish voice\n"
            s = start + ("a calm voice. " * n)[: n - len(start) - 3] + "\n  "
            assert len(s) == n
            for mode in ("paste", "file"):
                if mode == "paste":
                    p.locator("#description").focus()
                    p.keyboard.press("Control+a")
                    p.keyboard.insert_text(s)
                else:
                    p.fill("#description", "替换前")
                    p.wait_for_timeout(550)
                    with p.expect_file_chooser() as chooser:
                        p.click("[data-value=description]")
                    chooser.value.set_files(
                        dict(name="voice.txt", mimeType="text/plain", buffer=s.encode())
                    )
                p.wait_for_timeout(650)
                assert p.input_value("#description") == get()["p"]["description"] == s
                p.reload()
                p.wait_for_selector("#description")
                assert p.input_value("#description") == s
            cases.append(s)
            save(root / f"{n}.json", get()["p"])
            if n != 10000:
                p.click("#library")
                click(p, "new")
    with server(root):
        p.goto(url)
        p.wait_for_selector("#description")
        assert p.input_value("#description") == cases[-1]
        assert [
            x["description"] for x in load(root / "workspace.json")["voices"].values()
        ] == cases
    os.environ["VDS_HOME"] = str(root)
    folder = root / "fidelity"
    folder.mkdir()
    items = []
    for s in cases:
        stored = load(root / f"{len(s)}.json")
        assert s == stored["description"]
        items.append(
            dict(
                **spec("你好，欢迎。", DICT),
                params=stored["params"],
                description=stored["description"],
                seed=stored["seed"] if stored["seed"] is not None else 778,
            )
        )
    save(
        folder / "request.json", dict(kind="VoiceDesign", items=items, title="输入保真")
    )
    subprocess.run(
        [sys.executable, "-u", "-m", "studio.engine", str(folder)], check=True
    )
    for i, s in enumerate(cases):
        assert load(folder / f"{i}.json")["trace"]["instruct_sha256"] == hash_text(s)
    print("PASS input fidelity")


def wizard(p, root):
    # All automated reference choices stay within this marked temporary workspace.
    with server(root):
        p.on("dialog", lambda d: d.accept())
        p.goto(url)
        p.wait_for_selector("#description")
        p.screenshot(path=root / "design.png", full_page=True)
        click(p, "design")
        p.locator("audio").nth(2).wait_for(timeout=900000)
        p.wait_for_timeout(1500)
        group = get()["p"]["candidates"]
        assert len(set(x["seed"] for x in group)) == 3
        assert p.evaluate(
            "Array.from(document.querySelectorAll('audio')).every(x=>x.duration>0)"
        )
        p.evaluate("document.querySelectorAll('audio')[0].play()")
        p.evaluate("document.querySelectorAll('audio')[1].play()")
        assert p.evaluate("document.querySelectorAll('audio')[0].paused")
        p.screenshot(path=root / "casting.png", full_page=True)
        click(p, "raw")
        click(p, "pick")
        click(p, "choose")
        p.fill("#name", "ENGINEERING_TEST_ONLY")
        for i in range(3):
            p.check("#confirm" + str(i))
        click(p, "fix")
        p.wait_for_selector("#answer0", timeout=600000)
        if "--smoke" in sys.argv:
            first = get()["p"]["results"]["0"]
            assert first["host"]["icl"] and first["trace"]["eos"]
            assert first["host"]["ref_sha"] == group[0]["sha256"]
            p.screenshot(path=root / "validation.png", full_page=True)
            print("PASS VoiceDesign x3 + Base ICL smoke")
            return
        click(p, "remaining")
        p.wait_for_selector('[data-action="next"]:not(.link):enabled', timeout=2400000)
        assert get()["covered"] == 32 and not get()["ready"]
        click(p, "next")
        p.locator("summary").filter(has_text="导出与备份").click()
        assert p.is_disabled('[data-action="approve"]')
        with p.expect_download() as dl:
            p.click('[data-action="export"][data-value="identity"]')
        dl.value.save_as(root / "roundtrip.zip")
        p.click('nav button[data-value="4"]')
        p.click('[data-action=tab][data-value="1"]')
        p.locator("summary").filter(has_text="核对读音").click()
        p.locator('[data-term$="-GEMM"] select').first.select_option("2")
        p.locator("#repair input").fill("gem")
        click(p, "repair")
        p.wait_for_selector('[data-action="resolve"]:enabled', timeout=600000)
        print("VDS_FIXTURE", root)
    with server(root / "transfer"):
        p.goto(url)
        p.wait_for_selector("#description")
        p.click("#library")
        with p.expect_file_chooser() as chooser:
            p.click("[data-value=identity]")
        chooser.value.set_files(root / "roundtrip.zip")
        for i in range(3):
            p.check("#confirm" + str(i))
        click(p, "fix")
        p.wait_for_selector("#answer0", timeout=600000)
        assert get()["p"]["results"]["0"]["host"]["icl"]
        print("PASS engineering round trip")


if __name__ == "__main__":
    (HERE / ".tools").mkdir(exist_ok=True)
    root = Path(tempfile.mkdtemp(dir=HERE / ".tools", prefix="VDS-check-"))
    print(root)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport={"width": 1200, "height": 960})
        p.on("pageerror", lambda e: print(e))
        (wizard if set(sys.argv) & {"--smoke", "--wizard"} else fidelity)(p, root)
