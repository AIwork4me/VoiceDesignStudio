# Voice Design Studio · 声音设计工作室

[English](README.en.md) · [试听案例](voice-gallery/) · [AMD 安装与排障](docs/amd-runtime.md) · [真机验证](docs/verification.md) · [参与开发](CONTRIBUTING.md)

![女工程师坐在身边，指着屏幕上的波形分享刚发现的规律。AI 生成的场景插画。](docs/images/engineer-hero.png)

## 像同事聊天 · 推荐

**一个真实的人，坐在你身边，兴致勃勃地分享她的发现。**

这是我们希望技术讲解带给听众的感受。先听她问出“你有没有想过”，再听她用一张照片讲清楚 GPU 怎样并行计算。两段都是 Qwen3-TTS 在本机生成、经人工听选和剪辑的合成声音。封面是 AI 创作的场景。

| 先听真实效果 | 建议留意 | 想用到自己的视频里 |
| --- | --- | --- |
| **[▶ 定版开场 · 14.48 秒](https://raw.githubusercontent.com/AIwork4me/VoiceDesignStudio/main/voice-gallery/engineer-conversation/sample.mp3)** | “你有没有”放轻，“想过”稍微展开，像在等你一起想 | [下载原始 WAV](voice-gallery/engineer-conversation/sample.wav) · [声音描述和读音](voice-gallery/engineer-conversation/) |
| **[▶ 分段讲解 · 89.86 秒 · 推荐](https://raw.githubusercontent.com/AIwork4me/VoiceDesignStudio/main/voice-gallery/engineer-90s/sample.mp3)** | 约 15 秒从开场接正文，58 秒换问题，76 秒点出两个术语 | [下载成片 WAV](voice-gallery/engineer-90s/sample.wav) · [三段原稿](voice-gallery/engineer-90s/body.txt) · [和连续版对比](voice-gallery/engineer-90s/) |

MP3 方便快速试听。做参考或剪视频请用 24 kHz 单声道 WAV。只想听效果，无需安装或下载模型。

**连续制作 90 秒男声技术课**　[老石谈芯的声音 · 三集听审与方法](voice-gallery/male-engineers/series/)记录了如何固定参考、分段改稿、用 EP02 检查新一集的声音。EP01–03 均为原速 90.00 秒，使用者听后对三集声音均满意。[按步骤制作下一集](voice-gallery/male-engineers/series/RUN.md)需要自备获授权的本地录音。

## 选一条最短的路

| 你想做什么 | 在工作室里怎么做 | 首次需要的模型 |
| --- | --- | --- |
| 让她讲自己的稿子 | **我的声音 → 用这条样音新建试读**，只填开场之后的正文 | Base |
| 做一分半的技术短视频 | **我的声音 → 用三段示例试读**，把例子换成自己的三个意思，保留「分段讲解」 | Base |
| 设计另一种声音 | **新建声音 → 描述声音 → 生成 3 个声音**，试听并挑选 | VoiceDesign，确认后用 Base 读稿 |

![工作室的我的声音页面，开场和分段成片可以并排播放、下载或直接新建试读](docs/images/narration.png)

## 在 AMD GPU 上启动

在 Windows 11 x64 上准备适配的 AMD 驱动和 [uv](https://docs.astral.sh/uv/getting-started/installation/)。[下载项目 ZIP](https://github.com/AIwork4me/VoiceDesignStudio/archive/refs/heads/main.zip)，完整解压，在包含 `setup.bat` 的目录打开 PowerShell，按显卡选一行。

| 显卡 | 首次安装并启动 | 以后启动 |
| --- | --- | --- |
| Radeon 860M · gfx1152 | `.\setup.bat gfx1152` | `.\voice_design.bat` |
| Radeon 8060S · gfx1151 | `.\setup.bat` | `.\voice_design.bat` |

脚本创建 Python 3.12 环境并检查 ROCm 10.2、显卡和计算能力，然后打开[本机工作室](http://127.0.0.1:8787/)。模型按需下载，每个约 4.6 GB。使用定版女工程师时，可先进入[我的声音](http://127.0.0.1:8787/#library)，在确认样音这一步只下载 Base。准备完成后可离线合成。[FFmpeg](https://ffmpeg.org/download.html) 可选，用于等响度试听。

**无损加速默认开启，界面显示「自动加速」。** 加速代码已随项目提供。860M 在符合验证条件时按选角和读稿分别选择路径，条件不符或校验异常时回到标准生成。8060S 已验证标准 ROCm 工作流。每条录音下可看实际执行结果。手动选过「标准生成」的工作区会保留选择，点页首即可切回。

[860M 严格对照](https://github.com/AIwork4me/Qwen3-TTS-ROCm/tree/main/research/QTT-GRAPH-1.1/strict-860m)中，Base 的 53 对输出逐位一致，51 对通过全部检查。选角避开了有差异的路径。首次启动、短句和长稿的速度各有差异，无法保证所有输入逐位一致或稳定达到 3 倍。[查看自动选择、标准对照和诊断](docs/amd-runtime.md)

## 一分半，怎样让她从头到尾像同一个人

1. **保留开场。** 直接用已选定的 `opening-conversation.wav`。工作室预填样音实际读出的文字，核对后勾选三项确认。英文按读音展开，字幕仍可写 Radeon、ROCm。
2. **按意思换行。** 第一段让观众动手想象，第二段解释原理，第三段换个问题检验理解。每讲完一件事换行。长段会按标点再拆，短句直接读。
3. **每段都回到同一条样音。** Base 复用开场录音和转写，保持同一套读音、采样设置和种子。上一段的尾音不会变成下一段的新参考。
4. **听三处接缝。** 从开场接到新稿，在转折前后听气口，再听最后一句是否突然变快。可分别下载各段、整篇正文或「开场＋正文 WAV」。只想重录一段，在「我的声音 → 读新文稿」贴入那一段即可。

这篇稿子里，分段版第三段与开场的音色相似度为 **0.9504**，连续版为 **0.9230**。这是一个脚本、一个种子的辅助测量，最终推荐依据还包括人工试听。**示例自动拼接为 81.25 秒**，发布的 **89.86 秒成片**另外补录了“逐元素运算”和“归约”，并微调呼吸、响度与停顿。[听两种读法，查看完整台词、时间线和复测数据](voice-gallery/engineer-90s/)

## 复制声音描述

想保留同一个讲解者，请直接使用定版样音。想探索类似风格，点「新建声音」，默认已经填好这段中文描述。

> 一位三十岁左右的女工程师，热爱技术，思维敏捷，善于把复杂问题讲明白。中低音，声线温暖通透，带自然的胸腔共鸣。你正和身边的同事一起看屏幕，兴致勃勃地解释刚发现的规律。用日常交谈的音量，语速明快，顺着思路往前讲。问完就接着说，相关的词一气呵成，讲到关键差别才稍作停顿，轻轻强调那个词。句尾利落收住。普通话自然，英文术语和数字清楚地融进句子里。

[开场逐字稿、轻起声与重音处理](voice-gallery/engineer-conversation/) · [试听怎样调节节奏与空间感](docs/listening.md)

<details>
<summary>从新角色开始，完成五步选角与听审</summary>

![三个候选声音的试听与选择](docs/images/casting.png)

| 步骤 | 在工作室里做什么 |
| --- | --- |
| 01 描述声音 | 默认描述和试听文稿都已填好。首次提示时点「下载模型」，然后点「生成 3 个声音」。想换语气，试试「慢一点」或「更像聊天」。 |
| 02 挑选声音 | 先听节奏和语气，再听术语和停顿。点「选这个声音」，再点底部按钮。没选中合适的，可以再生成一组。 |
| 03 确认样音 | 给声音取名，边听原音边核对文字。确认后自动试读第一篇新稿。 |
| 04 试读新稿 | 对照样音听 A、B、C，按提示评价并核对读音。遇到错读，选「读错」再试新读法。 |
| 05 保存声音 | 草稿会自动保存。完成三篇听审和 32 项术语及停顿核对后，可保存正式版。待办按钮能直接返回对应的文稿。 |

### 喜欢音色，想再调一调

先听原音里提问、换气、重音和收尾是否自然。想让同一个声音更利落，展开录音下的「调节节奏与空间感」。先只选「收紧长停顿」，再按需试「轻微空间感」。上方始终可以对照试听。点「下载调整版 WAV」保存副本，样音和原始生成记录保持不变。调整当前录音不会改变以后生成的新稿。[了解试听方法和限制](docs/listening.md)。

**想给自己的视频配音？** 第一篇新稿生成后，打开「我的声音」，找到这位讲解者，点「读新文稿」。试读不会占用三篇听审稿。改用正式版读稿会新建草稿，保留原版。

<details>
<summary>了解声音设计和新稿试读使用的模型</summary>

[VoiceDesign](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign) 根据描述生成声音。[Base](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base) 用样音和文字在新稿中延续音色。两者使用同一个官方 Python 库 [`qwen-tts==0.1.1`](https://pypi.org/project/qwen-tts/0.1.1/)，[模型版本单独锁定](docs/verification.md)。

</details>

</details>

## 本地数据与排障

| 位置或设置 | 用途 |
| --- | --- |
| `voice_assets/` · `VDS_HOME` | 草稿、原音、评审和任务日志。停止服务后备份整个目录。 |
| `.models/` · `VDS_MODELS` | 模型缓存，可放在另一块磁盘。 |
| `127.0.0.1:8787` · `VDS_PORT` | 本机单用户服务。端口冲突时先在 PowerShell 运行 `$env:VDS_PORT="8790"`，再运行 `.\voice_design.bat`。 |

- 启动失败时在对应安装命令末尾加上 `--check` 获取诊断。检查 `voice_assets/service.log` 或打开随附的 [启动帮助](docs/startup.html)。
- 关闭浏览器后后台服务仍会运行。若希望手动停止，请从服务未启动的状态运行 `.\.venv\Scripts\python.exe voice_design.py`，然后在终端按 Ctrl+C。
- 声音包内含原音、样本、文字和听审记录。只分享有权分享的内容，导入后需要重新听审。只想分享设计时可导出不含音频的设计说明。请阅读[安全与隐私说明](SECURITY.md)。

## 一起开发

欢迎用中文或英文参与。可以从[复现一次浏览器测试](CONTRIBUTING.md)、[阅读代码地图](docs/architecture.md)或[提交硬件实测](https://github.com/AIwork4me/VoiceDesignStudio/issues/new/choose)开始。自动测试不会替你批准任何声音。

本项目从 [ROCm Visual Lab 的独立 Studio](https://github.com/AIwork4me/ROCm-Visual-Lab/tree/56e86e14c36b4ab9299132b977a232edd88e98e8) 拆出，基于 [Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS) 开发，由社区独立维护。代码按 [Apache-2.0](LICENSE) 开源。模型权重、第三方程序和私人音频均未随仓库分发。
