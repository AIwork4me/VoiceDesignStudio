# Voice Design Studio

[简体中文](README.md) · [Voice gallery](voice-gallery/) · [Submit a sample](voice-gallery/_template/) · [Contribute without a GPU](CONTRIBUTING.md) · [Hardware results](docs/verification.md) · [Report an issue](https://github.com/AIwork4me/VoiceDesignStudio/issues/new/choose)

**Cast a narrator for an entire series.** Describe an original voice, audition multiple readings of the same script, then hear your choice read three new scripts. Keep the reference audio, transcript, pronunciation rules and listening notes together for reuse.

For a short guide at any point, select **使用帮助** in the Studio.

## Listen first

[Eight Minutes of Sunlight](voice-gallery/planetarium-guide/) pairs a planetarium tour with an original Mandarin voice. [Listen to the 12.72-second synthetic sample](https://raw.githubusercontent.com/AIwork4me/VoiceDesignStudio/main/voice-gallery/planetarium-guide/sample.mp3) or [contribute a use case, voice profile, prompt and sample](voice-gallery/).

## Run locally

The interface is in Simplified Chinese. Windows 11 x64 testing with ROCm 10.2 and Python 3.12 covers the wizard on Radeon 8060S (gfx1151) and VoiceDesign and Base synthesis on Radeon 860M (gfx1152). The editor and browser tests also run [without GPU packages](CONTRIBUTING.md#quick-start).

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and a compatible AMD driver. [Download and extract the ZIP](https://github.com/AIwork4me/VoiceDesignStudio/archive/refs/heads/main.zip) or use PowerShell.

```powershell
git clone https://github.com/AIwork4me/VoiceDesignStudio.git
cd VoiceDesignStudio
# For Radeon 8060S run .\setup.bat
# For Radeon 860M run .\setup.bat gfx1152
```

Setup installs pinned dependencies in `.venv`, checks the GPU and opens [the Studio](http://127.0.0.1:8787/). Use `voice_design.bat` next time. Append `--check` to your setup command for diagnostics. The Studio defaults to automatic acceleration when the [optional QTT runtime and 860M extension](docs/amd-runtime.md) are installed. Select **标准生成** in the header to compare recordings at standard speed. Optional [FFmpeg](https://ffmpeg.org/download.html) on PATH enables loudness-matched audition copies. The original WAV always supplies the reference.

## A guided first run

1. **Describe** · Select **新建声音** to start with an enthusiastic engineer explaining technology in Mandarin. The description and script are editable. Use **下载模型** if prompted, then **生成 3 个声音**.
2. **Cast** · Compare pace, warmth and transitions between Mandarin and English. Select **选这个声音** and continue.
3. **Keep a reference** · Fetch Base, name the voice, listen to the original and check its transcript. Confirmation triggers the first reading of a new script.
4. **Verify** · Compare A, B and C with the reference. Check each occurrence of the sample's 32 terms and pauses. Dictionary edits invalidate only readings whose spoken text changed.
5. **Save** · Keep a draft at any time. After listening review, save the approved version. Use **我的声音 → 读新文稿** to read your own script as soon as the first new reading is ready. Imports require fresh review.

To compare edits on one take, open **调节节奏与空间感**. **收紧长停顿** shortens long quiet gaps. **轻微空间感** adds subtle early reflections. Both are optional. **下载调整版 WAV** saves a copy. The original remains the reference for future readings.

The Studio pins the official [`qwen-tts==0.1.1` Python package](https://pypi.org/project/qwen-tts/0.1.1/) and [two Qwen3-TTS model revisions](docs/verification.md) independently. VoiceDesign creates candidates from descriptions. Base uses the original WAV and transcript as context for each new script. A seed alone cannot preserve identity.

## Data and privacy

Setup requires network access. Model downloads are separate, about 4.6 GB each, plus space for the environment and outputs. Synthesis runs locally after preparation. Set `VDS_MODELS` to relocate `.models/` and `VDS_HOME` to relocate `voice_assets/`. Back up the entire workspace with the service stopped. Identity archives contain audio and text. Design specifications omit audio. [Read the sharing guidance](SECURITY.md).

The single-user service binds to `127.0.0.1`. Set `VDS_PORT` before launch to change port 8787. Closing the browser leaves the service running. To control its lifetime, start `.\.venv\Scripts\python.exe voice_design.py` in a terminal with the port free, then press Ctrl+C to stop it.

This independent community project grew out of [ROCm Visual Lab](https://github.com/AIwork4me/ROCm-Visual-Lab/tree/56e86e14c36b4ab9299132b977a232edd88e98e8) and uses [Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS). The source is available under [Apache-2.0](LICENSE). Weights, external binaries and private audio are excluded.
