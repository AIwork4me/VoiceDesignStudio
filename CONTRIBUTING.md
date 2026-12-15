# 参与开发 · Contributing

中文、English 都欢迎。Start with a fork and a short branch. One focused change with a reproducible check makes review easier. [Code map](docs/architecture.md) · [Hardware results](docs/verification.md) · [Security](SECURITY.md)

## 分享声音 · Share a voice

只贡献声音案例时，直接复制[投稿模板](voice-gallery/_template/)，填写应用场景、适合声音和完整描述，附一条公开样音即可。[网页投稿步骤与示例](voice-gallery/)支持全程在浏览器里操作。

For a gallery-only PR, follow the [two-file guide](voice-gallery/) and skip the development setup below. Please confirm permission to publish the audio and script before uploading either file.

## Quick start

无需显卡或模型。This environment supports drafting, the bundled example, pronunciation previews, persistence and browser tests. It keeps generation disabled. Run from the repository root with Python 3.12.

**Windows PowerShell**

```powershell
uv venv --python 3.12 .venv-dev
uv pip install --python .venv-dev\Scripts\python.exe -r requirements/dev.txt
.\.venv-dev\Scripts\python.exe voice_design.py
```

**Linux / macOS**

```sh
uv venv --python 3.12 .venv-dev
uv pip install --python .venv-dev/bin/python -r requirements/dev.txt
.venv-dev/bin/python voice_design.py
```

Open [127.0.0.1:8787](http://127.0.0.1:8787). Start a draft with **新建声音**, expand **更多设置（可选） → 查看发音词典处理后的文稿** and look for `Ray-dee-on` in place of `Radeon`. Save, reload and check the original text stays intact. Stop with Ctrl+C. For an isolated workspace, set `VDS_HOME` to a fresh directory before launch. Never start two processes against the same workspace.

## Before opening a PR

Activate `.venv-dev` with `.\.venv-dev\Scripts\Activate.ps1` or `source .venv-dev/bin/activate`. You can also use the explicit Python path above in place of `python`.

```sh
python -m ruff check .
python -m ruff format --check .
python -m unittest discover -s tests -t . -v
python -m playwright install chromium --only-shell
python -m tests.ui
```

The browser install needs network access once. On minimal Linux systems use `python -m playwright install --with-deps chromium --only-shell`. Four recording-dependent checks skip without `VDS_FIXTURE`. The UI test uses a disposable workspace and an empty model directory. GitHub Actions runs the lightweight suite on Windows and Linux.

## Test speech generation

请只用自己的测试数据。Follow the [Windows setup](README.en.md#run-locally) and prepare both models in the app. Use the GPU environment, not the editor environment. The following commands write to unique folders under `.tools/`.

```powershell
.\.venv\Scripts\python.exe -m studio.doctor
.\.venv\Scripts\python.exe -m playwright install chromium --only-shell
.\.venv\Scripts\python.exe -m tests.gpu --smoke
```

| Command suffix | Coverage |
| --- | --- |
| `--smoke` | Three real candidates, playback switching, the first Base reading and its reference hash |
| `--wizard` | Three scripts, coverage, approval gate, a GEMM repair and a voice archive round trip |
| No argument | Paste and file input fidelity from 999 to 10,000 characters through the model call |

For the extra recording tests, run `--wizard` and set `$env:VDS_FIXTURE` to the **VDS_FIXTURE** path that it prints. Then run `.\.venv\Scripts\python.exe -m unittest discover -s tests -t . -v`. Only use the disposable `ENGINEERING_TEST_ONLY` workspace. Automated choices never count as human listening. A long script can take many minutes. Keep the raw diagnostics local.

## Good first contributions

- **Accessibility** · Exercise the wizard with the keyboard. Include the shortest sequence that loses focus and a Playwright assertion for the fix.
- **Pronunciation** · Add a mixed-script boundary case in [test_workflow.py](tests/test_workflow.py). Preserve original display text and each term's position.
- **Hardware** · Share the exact OS, driver, GPU architecture and check reached using the [hardware form](https://github.com/AIwork4me/VoiceDesignStudio/issues/new?template=hardware.yml). Separate preflight from completed synthesis.

## Review

1. For a bug, capture actual and expected behavior before changing code. Add a regression check where it can observe the failure.
2. Keep `qwen-tts==0.1.1`, model revisions and the current archive contract stable. Discuss compatibility changes in an issue first. For UI changes include a redacted screenshot and the viewport size.
3. Record what ran, what skipped and what still needs human review. Keep private scripts, private recordings, voice archives, caches, tokens and raw logs out of Git. Public preview clips belong only in the [gallery](voice-gallery/).
4. Be specific and kind in reviews. Discuss the change, respect consent and let others reproduce your results. Contributions are offered under this project's [Apache-2.0 license](LICENSE).
