# Voice Design Studio · 声音设计工作室

[![Studio checks](https://github.com/AIwork4me/VoiceDesignStudio/actions/workflows/ci.yml/badge.svg)](https://github.com/AIwork4me/VoiceDesignStudio/actions/workflows/ci.yml)
[![qwen-tts 0.1.1](https://img.shields.io/badge/qwen--tts-0.1.1-245f55)](https://pypi.org/project/qwen-tts/0.1.1/)
[![Apache 2.0](https://img.shields.io/badge/license-Apache--2.0-37475a)](LICENSE)

**给系列视频选一位能一直用下去的讲解者。** 用文字描述音色，让几位候选朗读同一段话。选出喜欢的声音，再换三篇新稿，听听它是否仍然像同一个人。

[English](README.en.md) · [声音案例库](voice-gallery/) · [提交样音](voice-gallery/_template/) · [免 GPU 开发](CONTRIBUTING.md) · [真机实测](docs/verification.md) · [报告问题](https://github.com/AIwork4me/VoiceDesignStudio/issues/new/choose)

![工作室第二步，三条真实候选可切换原音、逐条试听、记录反馈并复现](docs/images/casting.png)

## 先听一条样音

[《八分钟前的阳光》](voice-gallery/planetarium-guide/) 是一段为亲子天文馆设计的合成讲解。可以[试听 12.72 秒样音](https://raw.githubusercontent.com/AIwork4me/VoiceDesignStudio/main/voice-gallery/planetarium-guide/sample.mp3)，也可以复制声音描述试一试。欢迎在[声音案例库](voice-gallery/)分享你的应用场景、适合的声音、描述和样音。

## 第一次启动

**已实测** Windows 11 x64、ROCm 10.2、Python 3.12。Radeon 8060S（gfx1151）已完成向导验证，Radeon 860M（gfx1152）已运行 VoiceDesign 和 Base 合成，可选用[带校验的 F4 全图加速和波形解码加速](docs/amd-runtime.md)。合成需要 ROCm GPU。只想试界面或参与开发，可以直接走[轻量环境](CONTRIBUTING.md#quick-start)。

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
| 01 描述声音 | 点「使用 F01 示例」载入中英混读科普稿。点「准备模型」下载 VoiceDesign，然后生成三个候选。 |
| 02 试听选角 | 轮流听相同文案，留意语速、重音和英文切换。切回原音确认，再点「我喜欢这个声音」。 |
| 03 固定身份 | 准备 Base，核对参考原音与实际转录，命名并确认。工作室用这对音频和文本生成新稿 A。 |
| 04 新稿验证 | 对照原音听 A、B、C。逐次检查 32 项术语及停顿。改词典只会让实际朗读文本发生变化的验证稿过期。 |
| 05 保存声音 | 可随时保留草稿。完成听审后保存正式版本，从「我的声音」生成新试听，或导出声音身份包。 |

**为什么需要两个模型？** [VoiceDesign](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign) 从描述创造声音。[Base](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base) 用选定的原始 WAV 和转录在新稿中延续音色。Seed 用于复查一次实验，换稿后仍需靠耳朵判断。两者使用同一个固定的官方 Python 库 [`qwen-tts==0.1.1`](https://pypi.org/project/qwen-tts/0.1.1/)，[模型版本单独锁定](docs/verification.md)。

## 本地数据与排障

| 位置或设置 | 用途 |
| --- | --- |
| `voice_assets/` · `VDS_HOME` | 草稿、原音、评审和任务日志。停止服务后备份整个目录。 |
| `.models/` · `VDS_MODELS` | 模型缓存，可放在另一块磁盘。 |
| `127.0.0.1:8787` · `VDS_PORT` | 本机单用户服务。端口冲突时先在 PowerShell 运行 `$env:VDS_PORT="8790"`，再运行 `.\voice_design.bat`。 |

- 启动失败时在对应安装命令末尾加上 `--check` 获取诊断。检查 `voice_assets/service.log` 或打开随附的 [启动帮助](docs/startup.html)。
- 关闭浏览器后后台服务仍会运行。若希望手动停止，请从服务未启动的状态运行 `.\.venv\Scripts\python.exe voice_design.py`，然后在终端按 Ctrl+C。
- 身份包含原音、样本、文本和评审。只分享有权分享的内容，导入后需要重新听审。只想分享设计时可导出不含音频的设计规格。请阅读[安全与隐私说明](SECURITY.md)。

## 一起开发

欢迎用中文或英文参与。可以从[复现一次浏览器测试](CONTRIBUTING.md)、[阅读代码地图](docs/architecture.md)或[提交硬件实测](https://github.com/AIwork4me/VoiceDesignStudio/issues/new/choose)开始。自动测试不会替你批准任何声音。

本项目从 [ROCm Visual Lab 的独立 Studio](https://github.com/AIwork4me/ROCm-Visual-Lab/tree/56e86e14c36b4ab9299132b977a232edd88e98e8) 拆出，基于 [Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS) 开发，由社区独立维护。代码按 [Apache-2.0](LICENSE) 开源。模型权重、第三方程序和私人音频均未随仓库分发。
