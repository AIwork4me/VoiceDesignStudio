# Voice Design Studio · 声音设计工作室

[![Studio checks](https://github.com/AIwork4me/VoiceDesignStudio/actions/workflows/ci.yml/badge.svg)](https://github.com/AIwork4me/VoiceDesignStudio/actions/workflows/ci.yml)
[![qwen-tts 0.1.1](https://img.shields.io/badge/qwen--tts-0.1.1-245f55)](https://pypi.org/project/qwen-tts/0.1.1/)
[![Apache 2.0](https://img.shields.io/badge/license-Apache--2.0-37475a)](LICENSE)

**给系列视频选一位能一直用下去的讲解者。** 用文字描述音色，让几位候选朗读同一段话。选出喜欢的声音，再换三篇新稿，听听它是否仍然像同一个人。

[English](README.en.md) · [声音案例库](voice-gallery/) · [提交样音](voice-gallery/_template/) · [免 GPU 开发](CONTRIBUTING.md) · [真机实测](docs/verification.md) · [报告问题](https://github.com/AIwork4me/VoiceDesignStudio/issues/new/choose)

已经打开工作室？点右上角 **「新建声音」**，直接生成 3 个声音。默认讲解者是一位对技术充满热情、思维敏捷、善于把复杂问题讲明白的女工程师。点 **「使用帮助」** 随时查看操作方法。

## 先听一条样音

[《八分钟前的阳光》](voice-gallery/planetarium-guide/) 是一段为亲子天文馆设计的合成讲解。可以[试听 12.72 秒样音](https://raw.githubusercontent.com/AIwork4me/VoiceDesignStudio/main/voice-gallery/planetarium-guide/sample.mp3)，也可以复制声音描述试一试。欢迎在[声音案例库](voice-gallery/)分享你的应用场景、适合的声音、描述和样音。

## 第一次启动

**已实测** Windows 11 x64、ROCm 10.2、Python 3.12。Radeon 8060S（gfx1151）已完成向导验证，Radeon 860M（gfx1152）可选用[选角 F2、新稿 F4 和官方对照](docs/amd-runtime.md)。合成需要 ROCm GPU。只想试界面或参与开发，可以直接走[轻量环境](CONTRIBUTING.md#quick-start)。

1. 安装 [uv](https://docs.astral.sh/uv/getting-started/installation/)，确认已安装适配的 AMD 驱动。
2. [下载 ZIP](https://github.com/AIwork4me/VoiceDesignStudio/archive/refs/heads/main.zip) 并完整解压到可写目录，或通过 Git 获取源码。
3. 8060S 双击 **`setup.bat`**。860M 在 PowerShell 中运行 **`.\setup.bat gfx1152`**。安装脚本会在项目内创建 Python 环境、安装固定依赖、检查 GPU 并打开 [本机工作室](http://127.0.0.1:8787/)。以后双击 **`voice_design.bat`** 即可。

```powershell
git clone https://github.com/AIwork4me/VoiceDesignStudio.git
cd VoiceDesignStudio
# 根据显卡选择上面的安装命令
```

[查看本机工作区设置、可选 QTT 运行时和实际执行路径](docs/amd-runtime.md)。

首次安装需要联网。两个模型各约 4.6 GB，另需 Python 环境与输出空间。安装脚本不改显卡驱动。模型在工作室内分别确认下载，准备好后可以离线合成。安装 [FFmpeg](https://ffmpeg.org/download.html) 并加入 PATH 可启用等响度试听，缺少时播放原音。

## 做出第一个声音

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

**怎样加快生成？** 已安装[加速组件](docs/amd-runtime.md)时默认自动加速，按设备和任务选择适用方式。每条录音下方显示实际生成方式，首次准备可能较慢。要对比，可在页首切换到「标准生成」，展开「写听感 / 再生成」，点「按相同设置再生成一条」。工作室会保留原录音，记得在比较后切回自动加速。

<details>
<summary>了解声音设计和新稿试读使用的模型</summary>

[VoiceDesign](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign) 根据描述生成声音。[Base](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base) 用样音和文字在新稿中延续音色。两者使用同一个官方 Python 库 [`qwen-tts==0.1.1`](https://pypi.org/project/qwen-tts/0.1.1/)，[模型版本单独锁定](docs/verification.md)。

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
