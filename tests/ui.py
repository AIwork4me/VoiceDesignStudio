"""Chromium smoke for contributors. Never load a GPU model or contact a hub."""

import json
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from studio.domain import blank
from studio.runtime import sha

from .browser import click, get, server, url


def check_readings(browser, errors):
    """Exercise the listening guide with silence, never approving a voice."""
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "media").mkdir()
        item = blank()
        records = []
        for i in range(4):
            key = f"{i:024x}"
            with wave.open(str(root / "media" / (key + ".wav")), "wb") as wav:
                wav.setparams((1, 2, 24000, 0, "NONE", ""))
                wav.writeframes(bytes(4800))
            text = item["tests"][i - 1] if i else item["text"]
            records.append(
                dict(
                    id=key,
                    seconds=0.1,
                    spoken_text=text,
                    display_text=text,
                    sha256=sha(root / "media" / (key + ".wav")),
                    trace={"qtt": dict(actual="pred_graph", frame_checks=1, replays=3)},
                )
            )
        item.update(
            candidates=records[:1],
            selected=records[0]["id"],
            transcript=item["text"],
            confirmed=True,
            identity=True,
            step=2,
            results={str(i): r for i, r in enumerate(records[1:])},
        )
        (root / "workspace.json").write_text(
            json.dumps(dict(active=item["id"], voices={item["id"]: item}, job={}))
        )
        takes = []
        for index, name in enumerate(["编辑版", "原音"]):
            key = f"{index + 10:024x}"
            audio = root / "media" / (key + ".wav")
            with wave.open(str(audio), "wb") as wav:
                wav.setparams((1, 2, 24000, 0, "NONE", ""))
                wav.writeframes(bytes(24000 * 2 * 14))
            audio.with_suffix(".json").write_text(json.dumps({"sha256": sha(audio)}))
            takes.append(dict(id=key, name=name, note=name + "试听"))
        manifest = root / "comparison.json"
        manifest.write_text(json.dumps(dict(title="对比", takes=takes)))
        with server(root, VDS_QTT="off"):
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url + "#compare")
            expect(page.locator("#comparison")).to_be_visible()
            player = page.locator("#comparePlayer audio")
            assert player.evaluate("a=>a.paused")
            page.get_by_role("button", name="听后半段 · 0:10").click()
            expect(player).to_have_js_property("paused", False)
            assert player.evaluate("a=>a.currentTime >= 10")
            page.locator("#takes button").last.click()
            expect(page.locator("#takeNote")).to_have_text("原音试听")
            expect(player).to_have_js_property("duration", 14)
            expect(player).to_have_js_property("paused", False)
            assert player.evaluate("a=>a.currentTime >= 10")
            expect(page.locator("#saveTake")).to_have_attribute(
                "href", url + "/audio/" + takes[1]["id"]
            )
            assert page.evaluate(
                "document.documentElement.scrollWidth<=window.innerWidth"
            )
            page.keyboard.press("Escape")
            expect(player).to_have_count(0)
            assert item == get()["p"]
            manifest.write_text("broken")
            assert get()["comparison"] is None and get()["p"] == item
            expect(page.locator("#inference")).to_be_hidden()
            expect(page.locator(".card")).to_contain_text("已加速")
            # The light browser environment has no audio stack. Substitute
            # only the response body. tests.test_listening covers the real DSP.
            queries = []

            def preview(route):
                queries.append(route.request.url)
                route.fulfill(
                    path=root / "media" / (records[0]["id"] + ".wav"),
                    content_type="audio/wav",
                )

            page.route("**/listening/**", preview)
            panel = page.locator(".card .listening")
            panel.locator("summary").click()
            panel.get_by_label("收紧长停顿").check()
            expect(panel.locator("a")).to_be_visible()
            assert "pace=true&room=false" in queries[-1]
            panel.get_by_label("轻微空间感").check()
            expect(panel.locator("a")).to_have_attribute(
                "download", records[0]["id"] + "-pace-room.wav"
            )
            assert "pace=true&room=true" in queries[-1]
            assert page.evaluate(
                "document.documentElement.scrollWidth<=window.innerWidth"
            )
            panel.get_by_label("收紧长停顿").uncheck()
            expect(panel.locator("a")).to_have_attribute(
                "download", records[0]["id"] + "-room.wav"
            )
            panel.get_by_label("轻微空间感").uncheck()
            expect(panel.locator("audio")).to_have_count(0)
            assert not get()["job"] and not get()["p"]["reviews"]
            click(page, "pick")
            expect(page.locator("[data-action=choose]")).to_contain_text("声音 A")
            for n in (2, 3, 4, 5):
                page.click(f'nav [data-value="{n}"]')
                expect(page.locator(".eyebrow")).to_contain_text(f"第 {n} 步")
                assert page.evaluate(
                    "document.documentElement.scrollWidth<=window.innerWidth"
                )
            expect(page.locator("[data-action=approve]")).to_be_disabled()
            expect(page.locator("[data-action=gotoReview]")).to_have_count(3)
            page.click('[data-action=gotoReview][data-value="1"]')
            expect(page.locator(".script")).to_have_text(item["tests"][1])
            page.locator("#rating summary").click()
            page.locator("[data-term] select").first.select_option("2")
            expect(page.locator("#repair input")).to_be_visible()
            click(page, "save")
            assert not get()["ready"]
            assert get()["review_status"]["1"] == "待评价"
            page.click("#library")
            page.click("[data-action=audition]")
            expect(page.locator("#startReading")).to_be_disabled()
            expect(page.locator("#splitReading")).to_be_checked()
            page.fill("#scriptInput", "第一段。\n第二段。")
            expect(page.locator("#startReading")).to_be_enabled()
            page.keyboard.press("Escape")
            expect(page.locator("#readScript")).to_be_hidden()
            assert not get()["job"] and get()["p"]["id"] == item["id"]
            assert "F2" not in page.inner_text("body") and "F4" not in page.inner_text(
                "body"
            )
            page.close()


def main():
    errors = []
    with (
        TemporaryDirectory() as tmp,
        server(tmp, VDS_MODELS=str(Path(tmp) / "no-models"), VDS_QTT="auto"),
        sync_playwright() as pw,
    ):
        b = pw.chromium.launch()
        page = b.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url)
        default = get()["default_voice"]
        assert "女工程师" in default["description"]
        expect(page.locator("#description")).to_have_value(default["description"])
        expect(page.locator("#mode")).to_be_hidden()
        page.click("#howto")
        expect(page.locator("#guide")).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.locator("#guide")).to_be_hidden()
        click(page, "tone")
        added = page.input_value("#description")
        assert (
            added.startswith(default["description"]) and added != default["description"]
        )
        click(page, "tone")
        assert page.input_value("#description") == added
        click(page, "clear")
        expect(page.locator("#setupHint")).to_contain_text("填写声音描述")
        click(page, "defaultVoice")
        expect(page.locator("#description")).to_have_value(default["description"])
        summary = page.locator("#inference summary")
        expect(summary).to_have_text("自动加速")
        summary.click()
        auto = page.locator('[data-action=acceleration][data-value="0"]')
        control = page.locator('[data-action=acceleration][data-value="1"]')
        expect(auto).to_have_attribute("aria-pressed", "true")
        control.click()
        expect(summary).to_have_text("标准生成")
        page.reload()
        expect(summary).to_have_text("标准生成")
        summary.click()
        expect(control).to_have_attribute("aria-pressed", "true")
        auto.click()
        expect(summary).to_have_text("自动加速")
        labels = page.evaluate("""() => {
          const fast = {actual: "pred_graph", frame_checks: 1, replays: 12};
          const full = {...fast, actual: "full_graph", profile: "860m-f4-v1"};
          const retry = {actual: "official", fallbacks: ["mismatch"]};
          const v2 = {...full, profile: "860m-f4-v2", immediate_convs: 8};
          const parts = [fast, retry, full, {...full, frame_checks: 2}, v2,
                         {...v2, immediate_convs: 0}, {...v2, ...retry}]
                        .map(qtt => ({trace: {qtt}}));
          return [generationInfo({parts, elapsed: 9.9}), generationInfo({}),
                  ...[{...fast, frame_checks: 0}, {...full, frame_checks: 0},
                      {...full, profile: "unknown"}, {...full, fallbacks: ["error"]},
                      {...full, replays: 0}].map(qtt => generationInfo({trace: {qtt}}))];
        }""")
        for i in (1, 3, 4, 5, 6):
            assert f"第 {i} 段 · 已加速" in labels[0]
        for i in (2, 7):
            assert f"第 {i} 段 · 已自动切换到标准生成" in labels[0]
        assert "9.9 秒" in labels[0] and "F4" not in labels[0] and "F2" not in labels[0]
        assert labels[1:] == [""] * 6
        expect(page.locator('nav [aria-current="step"]')).to_have_count(1)
        expect(page.locator('[data-action="design"]')).to_be_disabled()
        if get()["runtime_error"]:
            expect(page.locator('[data-action="prepare"]')).to_have_count(0)
        else:
            expect(page.locator('[data-action="prepare"]')).to_have_count(1)
        click(page, "example")
        page.locator("summary").filter(has_text="更多设置").click()
        page.select_option("#mode", "1")
        page.fill("#seed", "777")
        click(page, "save")
        expect(page.locator("#seeds")).to_contain_text("777 / 778 / 779")
        page.reload()
        expect(page.locator("#description")).to_have_value(
            get()["example"]["description"]
        )
        expect(page.locator("#preview")).to_contain_text("Ray-dee-on")
        page.click("#library")
        click(page, "new")
        expect(page.locator("#description")).to_have_value(default["description"])
        assert get()["p"]["name"] == default["name"]
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
        assert len(get()["lib"]) == 2 and not get()["job"]
        page.click("#library")
        expect(page.locator('audio[src="/engineer.wav"]')).to_have_js_property(
            "duration", 14.48
        )
        expect(page.locator('audio[src="/engineer-90s.wav"]')).to_have_js_property(
            "duration", 89.86
        )
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        click(page, "engineerDemo")
        expect(page.locator("#splitFirst")).to_be_checked()
        assert len(page.input_value("#firstScript").strip().split("\n\n")) == 3
        page.click("#library")
        click(page, "engineer")
        expect(page.locator("#transcript")).to_have_value(get()["p"]["transcript"])
        expect(page.locator("#confirm0")).not_to_be_checked()
        page.fill("#firstScript", "这是一篇新的讲解。")
        page.click("#library")
        assert get()["p"]["tests"][0] == "这是一篇新的讲解。"
        assert len(get()["lib"]) == 4 and not get()["job"]
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.close()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        check_readings(browser, errors)
        browser.close()
    assert not errors, errors
    print(
        "PASS browser: default voice, settings, guide, drafts, five steps, review and mobile width"
    )


if __name__ == "__main__":
    main()
