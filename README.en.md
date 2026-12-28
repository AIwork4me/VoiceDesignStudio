# Voice Design Studio

[中文](README.md) · [Voice gallery](voice-gallery/) · [AMD runtime](docs/amd-runtime.md) · [Hardware verification](docs/verification.md) · [Contributing](CONTRIBUTING.md)

![An engineer sharing a discovery at her laptop, an AI-generated scene](docs/images/engineer-hero.png)

## Recommended voice · A colleague beside you

**Imagine a real person sitting next to you, eager to share what she just discovered.** Hear a warm, quick-thinking engineer explain parallel computation with a photo. These Mandarin recordings are locally synthesized with Qwen3-TTS, selected by ear and edited. The cover is AI-generated.

| Hear the result | What to listen for | Get the files |
| --- | --- | --- |
| [▶ Opening · 14.48 s](https://raw.githubusercontent.com/AIwork4me/VoiceDesignStudio/main/voice-gallery/engineer-conversation/sample.mp3) | A light “你有没有” and a little more space on “想过” | [Reference WAV](voice-gallery/engineer-conversation/sample.wav) · [Pronunciation and prompt](voice-gallery/engineer-conversation/) |
| [▶ Recommended narration · 89.86 s](https://raw.githubusercontent.com/AIwork4me/VoiceDesignStudio/main/voice-gallery/engineer-90s/sample.mp3) | Listen at 15 s for the handoff, 58 s for the turn and 76 s for the two terms | [Final WAV](voice-gallery/engineer-90s/sample.wav) · [Script](voice-gallery/engineer-90s/transcript.txt) · [Continuous take](https://raw.githubusercontent.com/AIwork4me/VoiceDesignStudio/main/voice-gallery/engineer-90s/continuous.mp3) |

Play the MP3s without installing anything. Use the 24 kHz mono WAVs for production and cloning.

**A consistent male voice across episodes**　The [three-episode case study](voice-gallery/male-engineers/series/) covers fixed reference audio, paragraph edits and comparisons with EP02. Each of those recordings lasted 90 seconds. New mixes keep the recorded pace and allow time for the closing thought. The [production guide](voice-gallery/male-engineers/series/RUN.md) is in Chinese and requires a local recording you have permission to use.

## Choose a starting point

| Goal | Chinese UI path | Model |
| --- | --- | --- |
| Give this engineer your script | **我的声音 → 用这条样音新建试读**. Paste only the new body | Base |
| Narrate a technical explainer | **我的声音 → 用三段示例试读**. Keep **分段讲解** checked and replace each idea | Base |
| Create a different speaker | **新建声音 → 描述声音 → 生成 3 个声音** | VoiceDesign for casting, Base for new scripts |

![The opening and complete narration side by side in the Studio](docs/images/narration.png)

## Windows 11 and AMD GPUs

Install a compatible AMD driver and [uv](https://docs.astral.sh/uv/getting-started/installation/). [Download the ZIP](https://github.com/AIwork4me/VoiceDesignStudio/archive/refs/heads/main.zip), extract it and open PowerShell in the folder containing `setup.bat`.

| GPU | First run | Later |
| --- | --- | --- |
| Radeon 860M · gfx1152 | `.\setup.bat gfx1152` | `.\voice_design.bat` |
| Radeon 8060S · gfx1151 | `.\setup.bat` | `.\voice_design.bat` |

Setup prepares Python 3.12 and ROCm 10.2, checks the GPU and opens [the Studio](http://127.0.0.1:8787/). Go straight to [我的声音](http://127.0.0.1:8787/#library) to use the featured voice with Base alone. Add [FFmpeg](https://ffmpeg.org/download.html) to PATH for optional loudness-matched auditions. For diagnostics append `--check` to the setup command and see [startup help](docs/startup.html).

**Lossless acceleration is bundled and enabled by default** under **自动加速**. Supported 860M configurations select separate paths for casting and reading. Standard GPU inference is the fallback and the tested path on 8060S. Each take shows what ran. Explicit choices persist. Switch back from **标准生成** in the header after a comparison.

In [860M paired testing](https://github.com/AIwork4me/Qwen3-TTS-ROCm/tree/main/research/QTT-GRAPH-1.1/strict-860m), Base matched output in 53/53 pairs and met all checks in 51/53. Casting avoids the path that diverged. Checks cannot guarantee bit identity on every new input or a steady 3× speedup.

## Keep the voice consistent through the last line

1. Keep the original 14.48-second opening and check its spoken transcript. Confirm all three listening items.
2. Use one line per idea. Here the listener imagines brightening a photo, learns how pixels work independently and then looks for the brightest pixel. Long blocks split at punctuation.
3. Each paragraph uses the same original reference audio and transcript with Base, the same dictionary and the same seed. Generated speech never replaces the reference.
4. Download the individual paragraphs, the body, or **下载开场＋正文 WAV**. For a pickup, use **读新文稿** with only the line you want to replace.

The third paragraph scored **0.9504** against the reference versus **0.9230** for a continuous read in this one-script, one-seed comparison. Listening determined the recommendation. The automatic assembly with opening ran **81.25 s** on our 860M. The published **89.86 s** edit also includes a separately recorded definition and small adjustments to levels, breaths and pauses. [See the timecodes, raw measurements and replay checks](voice-gallery/engineer-90s/).

## Original Mandarin voice description

Use the reference WAV to keep this speaker. For a new voice with a similar delivery, the Studio starts with the exact casting prompt below.

> 一位三十岁左右的女工程师，热爱技术，思维敏捷，善于把复杂问题讲明白。中低音，声线温暖通透，带自然的胸腔共鸣。你正和身边的同事一起看屏幕，兴致勃勃地解释刚发现的规律。用日常交谈的音量，语速明快，顺着思路往前讲。问完就接着说，相关的词一气呵成，讲到关键差别才稍作停顿，轻轻强调那个词。句尾利落收住。普通话自然，英文术语和数字清楚地融进句子里。

<details>
<summary>Cast and review a new voice in five steps</summary>

1. **Describe** · Select **新建声音** to start with an enthusiastic engineer explaining technology in Mandarin. The description and script are editable. Use **下载模型** if prompted, then **生成 3 个声音**.
2. **Cast** · Compare pace, warmth and transitions between Mandarin and English. Select **选这个声音** and continue.
3. **Keep a reference** · Fetch Base, name the voice, listen to the original and check its transcript. Confirmation triggers the first reading of a new script.
4. **Verify** · Compare A, B and C with the reference. Check each occurrence of the sample's 32 terms and pauses. Dictionary edits invalidate only readings whose spoken text changed.
5. **Save** · Keep a draft at any time. After listening review, save the approved version. Use **我的声音 → 读新文稿** to read your own script as soon as the first new reading is ready. Imports require fresh review.

To compare edits on one take, open **调节节奏与空间感**. **收紧长停顿** shortens long quiet gaps. **轻微空间感** adds subtle early reflections. Both are optional. **下载调整版 WAV** saves a copy. The original remains the reference for future readings.

The Studio pins the official [`qwen-tts==0.1.1` Python package](https://pypi.org/project/qwen-tts/0.1.1/) and [two Qwen3-TTS model revisions](docs/verification.md) independently. VoiceDesign creates candidates from descriptions. Base uses the original WAV and transcript as context for each new script. A seed alone cannot preserve identity.

</details>

## Data and privacy

Setup requires network access. Model downloads are separate, about 4.6 GB each, plus space for the environment and outputs. Synthesis runs locally after preparation. Set `VDS_MODELS` to relocate `.models/` and `VDS_HOME` to relocate `voice_assets/`. Back up the entire workspace with the service stopped. Identity archives contain audio and text. Design specifications omit audio. [Read the sharing guidance](SECURITY.md).

The single-user service binds to `127.0.0.1`. Set `VDS_PORT` before launch to change port 8787. Closing the browser leaves the service running. To control its lifetime, start `.\.venv\Scripts\python.exe voice_design.py` in a terminal with the port free, then press Ctrl+C to stop it.

This independent community project grew out of [ROCm Visual Lab](https://github.com/AIwork4me/ROCm-Visual-Lab/tree/56e86e14c36b4ab9299132b977a232edd88e98e8) and uses [Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS). The source is available under [Apache-2.0](LICENSE). Weights, external binaries and private audio are excluded.
