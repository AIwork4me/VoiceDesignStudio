"""Chromium smoke for contributors. Never load a GPU model or contact a hub."""

from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from .browser import click, get, server, url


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
        expect(page.locator("#description")).to_be_empty()
        auto = page.get_by_role("button", name="自动加速")
        control = page.get_by_role("button", name="官方对照")
        expect(auto).to_have_attribute("aria-pressed", "true")
        control.click()
        expect(control).to_have_attribute("aria-pressed", "true")
        page.reload()
        expect(control).to_have_attribute("aria-pressed", "true")
        auto.click()
        expect(auto).to_have_attribute("aria-pressed", "true")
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
        assert "第 1 段 · 预测器图加速 · 首帧校验通过" in labels[0]
        assert "第 2 段 · 已回退到官方 GPU 路径" in labels[0]
        assert "第 3 段 · F4 全图加速 · 首帧校验通过" in labels[0]
        assert "第 4 段 · F4 全图加速 · 首帧校验通过 · 扩容校验通过 1 次" in labels[0]
        assert "第 5 段 · F4 全图加速 · 首帧校验通过 · 波形解码加速" in labels[0]
        assert "第 6 段 · F4 全图加速 · 首帧校验通过<br>" in labels[0]
        assert "第 7 段 · 已回退到官方 GPU 路径" in labels[0]
        assert labels[0].count("波形解码加速") == 1
        assert "9.90 秒" in labels[0]
        assert labels[1:] == [""] * 6
        expect(page.locator('nav [aria-current="step"]')).to_have_count(1)
        expect(page.locator('[data-action="design"]')).to_be_disabled()
        if get()["runtime_error"]:
            expect(page.locator('[data-action="prepare"]')).to_have_count(0)
        else:
            expect(page.locator('[data-action="prepare"]')).to_have_count(1)
        click(page, "example")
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
        expect(page.locator("#description")).to_be_empty()
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
        assert len(get()["lib"]) == 2 and not get()["job"]
        assert not errors, errors
        b.close()
    print(
        "PASS browser: example, seeds, pronunciation, save, reload, new draft and mobile width"
    )


if __name__ == "__main__":
    main()
