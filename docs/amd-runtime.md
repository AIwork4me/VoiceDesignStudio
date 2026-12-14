# AMD GPU 运行设置

## Windows 安装

在全新的工作室目录打开 PowerShell。按显卡架构运行一条命令。

| 显卡 | 安装并检查 | 以后启动 |
| --- | --- | --- |
| Radeon 8060S · gfx1151 | `.\setup.bat --check` | `.\voice_design.bat` |
| Radeon 860M · gfx1152 | `.\setup.bat gfx1152 --check` | `.\voice_design.bat` |

两种安装共用 [Windows 依赖版本](../requirements/windows-common.txt)，分别安装对应架构的 AMD 设备包。检查输出应包含真实 GPU 架构、BF16 矩阵乘法和 SDPA 结果。首次合成后还要试听原音。更换架构时使用新的虚拟环境，避免混装设备包。

如果仓库位于同步目录，可以把包含原音、草稿和评审的工作区与模型留在本机。每次启动前都使用相同的设置，切换目录会打开另一份工作区。

```powershell
$env:VDS_HOME = "$env:LOCALAPPDATA\VoiceDesignStudio\assets"
$env:VDS_MODELS = "$env:LOCALAPPDATA\VoiceDesignStudio\models"
.\voice_design.bat
```

## 可选的 QTT 运行时

默认使用官方 Qwen 的 ROCm GPU 路径。要让 [QTT 1.1.0](https://github.com/AIwork4me/Qwen3-TTS-ROCm/tree/72308a7df23c473a330c1d74983645b285367f77/runtime) 按硬件和软件版本选择后端，先关闭已有的本机服务，再运行下列命令。假设两个仓库是同级目录，且已获取 `runtime/qtt-runtime-1.1.0` 和 `research/windows-gfx1152-studio` 分支。

下列命令在固定的运行时上安装 [860M 扩展](https://github.com/AIwork4me/Qwen3-TTS-ROCm/tree/f35a5efca1193873f4ca290e10218803f7eb8fc3/runtime/qtt_runtime)。它仅在匹配的 Windows 11、Radeon 860M、ROCm 10.2 和指定 1.7B 模型上启用。F4 对主模型和预测器一起做图重放，使用 HIPRTC 在本机编译 BF16 矩阵向量计算内核，保持权重精度、采样参数和波形解码方式。每个合成任务独立启动工作进程，首次调用含初始化和图捕获，同批后续候选可以复用。

新版还合并归一化、旋转位置编码和注意力缓存整理。波形解码仅在已验证的 MIOpen 库和卷积形状上启用。运行时在合成期间准备解码器，部分短句仍由 PyTorch 选择卷积算法。无需修改系统环境变量或驱动设置。

每句首帧和每次缓存扩容后的第一帧都会与官方路径比对编码、隐藏状态、输出分数和随机数状态。若不一致，丢弃本次计算，恢复随机数状态，整句按官方路径重做，本批后续录音也走官方路径。这些检查无法保证任意输入的全部帧都相同。

```powershell
$pin = "72308a7df23c473a330c1d74983645b285367f77"
$f4 = "f35a5efca1193873f4ca290e10218803f7eb8fc3"
$dir = Join-Path $env:LOCALAPPDATA "VoiceDesignStudio\$f4"
New-Item -ItemType Directory -Force $dir | Out-Null
git -C ..\Qwen3-TTS-ROCm archive --format=tar --output="$dir\runtime.tar" $pin runtime
if ($LASTEXITCODE) { throw "请检查 Qwen3-TTS-ROCm 仓库与版本" }
tar -xf "$dir\runtime.tar" -C $dir
if ($LASTEXITCODE) { throw "无法展开运行时" }
git -C ..\Qwen3-TTS-ROCm archive --format=tar --output="$dir\f4.tar" $f4 runtime/qtt_runtime
if ($LASTEXITCODE) { throw "请检查 860M 扩展版本" }
tar -xf "$dir\f4.tar" -C $dir
if ($LASTEXITCODE) { throw "无法展开 860M 扩展" }
$env:PYTHONPATH = "$dir\runtime"
$env:VDS_QTT = "auto"
.\.venv\Scripts\python.exe -m qtt_runtime.selftest
if ($LASTEXITCODE) { throw "运行时检查失败" }
.\voice_design.bat
```

后续只需保留 `PYTHONPATH` 和 `VDS_QTT` 的设置。恢复默认时，把 `VDS_QTT` 改为 `off` 并重启服务。运行时只在合成子进程中加载，工作室不接收浏览器提交的后端选项。上面的自检检查通用运行时，860M 的通用选择结果仍为 `official`。工作室加载模型后才会检查扩展的适用条件。

## 查看实际执行方式

展开候选下的「反馈与生成详情」，查看 `trace.qtt`。逐段合成时查看各段的记录。

- `selected` 和 `reason` 记录运行时选择。显示「F4 全图加速 · 首帧校验通过」时，`actual` 为 `full_graph`。新版 `profile` 为 `860m-f4-v2`，旧版为 `860m-f4-v1`。如有缓存扩容，会单列扩容校验次数。`frame_checks` 包含首帧和所有扩容检查。
- 「波形解码加速」表示本条录音直接使用了已验证的卷积算法。`immediate_convs` 记录实际调用次数。次数为零时仍可能有 F4 生成加速。无法编译新版内核时可自动使用旧版 F4。
- 仅安装旧扩展或无法编译 F4 内核时，仍可使用 F2 预测器图加速。详情显示「预测器图加速 · 首帧校验通过」，`profile` 为 `860m-f2-v1`，`actual` 为 `pred_graph`。
- 缺少扩展、模型版本不匹配或修改了不支持的预测器采样参数时，860M 继续使用官方 GPU 路径。旧录音仍按生成时的记录显示。
- `actual` 表示产出这条录音的执行路径。`fallbacks` 记录此条在生成中退回官方路径的原因。`replays` 统计本次图重放次数，可能包含回退前已丢弃的计算。
- 没启用运行时时，没有 `trace.qtt` 字段。原有草稿、音频和听审状态不受影响。

路径选择不代表听审结果。请在原音上确认口音、术语、停顿及音色，再固定身份。
