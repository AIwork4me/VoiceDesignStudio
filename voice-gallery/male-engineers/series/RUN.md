# 用自己的授权录音制作下一集

[实验与结论](README.md) · [准备参考](../../../studio/series_prepare.py) · [合成](../../../studio/series.py) · [时间轴](../../../studio/series_mix.py) · [检查](../../../studio/series_report.py) · [下一集](../../../studio/series_next.py)

在仓库根目录运行。所有输入与输出放在你自己的本地目录。代码不请求外部音频或上传声音。没有录音授权时，可先用原案例里的合成样音练习 ICL，另备同声线的独立留出句做对照。换素材后分数不能和本实验直接通用。

## 准备环境

先按[工作室安装说明](../../../README.md)建立 Python 3.12 环境，准备 `Qwen/Qwen3-TTS-12Hz-1.7B-Base`。沿用工作室的 ROCm 加载器，固定 `qwen-tts==0.1.1` 与 [11 个快照文件](../../../studio/series_base.json)。`VDS_MODELS` 指向包含版本号子目录的模型根目录。首次合成校验权重，GPU 不可用时停止。此处仅实测 Windows 11、Radeon 860M gfx1152、ROCm 10.2.0、BF16 和 SDPA。完整版本见[记录](measurements.json)。

额外工具为带 ebur128、alimiter、atempo 和 aresample 的 FFmpeg，以及本机分析包。可使用独立目录安装，避免影响工作室本身。以下示例需要替换模型路径和本机工作目录。PowerShell 7 示例如下。

```powershell
$py = '.\.venv\Scripts\python.exe'
$dir = 'D:\voice-study'
$env:VDS_MODELS = 'D:\studio-models'
$env:VDS_QTT = 'auto'
$env:PYTHONUTF8 = '1'
$case = 'voice-gallery/male-engineers/series'
$work = "$dir\work"
$mix = "$dir\mix"
New-Item -ItemType Directory -Force $dir | Out-Null
uv pip install --python $py --target "$dir\analysis" --no-deps sherpa-onnx==2.0.4 sherpa-onnx-core==2.0.4 praat-parselmouth==0.4.6
$env:PYTHONPATH = "$dir\analysis"
ffmpeg -version
```

从 [sherpa-onnx 人声分离](https://k2-fsa.github.io/sherpa/onnx/source-separation/models.html)、[说话人模型](https://github.com/k2-fsa/sherpa-onnx/releases/tag/speaker-recongition-models)和 [Paraformer](https://k2-fsa.github.io/sherpa/onnx/pretrained_models/offline-paraformer/paraformer-models.html) 获取适用模型。请核对各自的使用条款。将以下文件放在 `$dir` 下，哈希见 [measurements.json](measurements.json)。

- [UVR-MDX-NET-Voc_FT.onnx](https://github.com/k2-fsa/sherpa-onnx/releases/download/source-separation-models/UVR-MDX-NET-Voc_FT.onnx) 用于人声分离。若已有干声，可省去两处 `--uvr`，也从下方本地配置移除 `uvr`。
- [3dspeaker_speech_campplus_sv_zh-cn_16k-common.onnx](https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/3dspeaker_speech_campplus_sv_zh-cn_16k-common.onnx) 用于声纹比较。
- [sherpa-onnx-paraformer-zh-2023-09-14](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-paraformer-zh-2023-09-14.tar.bz2) 解压后的 `model.int8.onnx` 与同版本 `tokens.txt` 用于回读。样音均留在本机。

## 建立一次参考

输入为 24 kHz 单声道 WAV。用两段互不重叠的同人语音，按自己的录音填写起止秒。这里的示例按从授权讲解 303 秒开始、长 16 秒的本地片段计时。留出区间只用于评分。本例先用 UVR 分离整段语音，再按采样切分，保存 `anchor.wav`、`holdout.wav` 和 `cuts.json`。请逐字核对并将参考的实际朗读内容写入 `$dir\anchor.txt`，用 UTF-8 保存。参考文件换过头信息也会触发系列文件锁，应直接保留原件。

```powershell
$uvr = "$dir\UVR-MDX-NET-Voc_FT.onnx"
$cam = "$dir\3dspeaker_speech_campplus_sv_zh-cn_16k-common.onnx"
$asr = "$dir\sherpa-onnx-paraformer-zh-2023-09-14"
& $py -m studio.series_prepare --source "$dir\local.wav" --uvr $uvr --anchor 0.94 7.49 --holdout 7.65 11.93 --out "$dir\cuts"
$ref = "$dir\cuts\anchor.wav"
$hold = "$dir\cuts\holdout.wav"
$txt = "$dir\anchor.txt"
```

## 合成并检查三集

一行一个完整段落，每行最多 165 个字符。UTF-8 原稿直接进入模型。先看 `probe.txt` 中的两条试稿。需要比较仅声纹时，换另一个工作目录，加 `--mode x` 并省略 `--transcript`。每组先对短稿测听，不要直接更改已有声线。下面用 ICL 一次生成三集。

```powershell
& $py -m studio.series --work $work --ref $ref --transcript $txt "$case/ep01.txt" "$case/ep02.txt" "$case/ep03.txt"
if ($LASTEXITCODE) { throw '生成中断，请读上方错误信息。' }
$plans = @(Get-ChildItem "$work\plans\ep*.json" | Sort-Object Name | ForEach-Object FullName)
& $py -m studio.series_mix --work $work --out $mix --uvr $uvr @plans
if ($LASTEXITCODE) { throw '请按实测时长调整稿件。' }
$episodes = @(Get-ChildItem $mix -Directory | Sort-Object Name | ForEach-Object FullName)
& $py -m studio.series_report --work $work --ref $ref --holdout $hold --cam $cam --asr "$asr\model.int8.onnx" --tokens "$asr\tokens.txt" --out "$dir\review.json" @episodes
```

以上通配符适用于第一次运行的空工作区。改稿后选择控制台本次打印的 `Plan` 文件，给新混音和报告另起名字。未改变的段落会重用，分段原音、对应参数和结束标记都要通过检查。`profile.json` 固定参考、转写、模型清单、种子、加速选项与解码参数，`runtime.json` 核实实际 GPU 环境。合成每个新段落均从原参考开始。已缓存的全部段落可以直接还原计划，无需加载 GPU。

`mix.json` 用 24 kHz 的起止采样表示真实段落时间。剪辑版的采样位置乘二即可。`review.json` 中 `windows` 每 5 秒开始一个长 10 秒的窗口，偶数索引组成九个独立窗口。`parts` 里有自动回读及其差异、速度、实际后端和结束标记。专业词、句尾、切点和最低分位置要回听，自动转写有同音误识。

## 下一集

以下本机配置只需建立一次。指定一集已听过的成品作比较基准。录音和转写始终取自已锁定的参考。不要把 `local.json`、私有输入或工作目录提交到 Git。

```powershell
@{
  work=$work; ref=$ref; transcript=$txt; holdout=$hold; uvr=$uvr; cam=$cam
  asr="$asr\model.int8.onnx"; tokens="$asr\tokens.txt"
} | ConvertTo-Json | Set-Content -Encoding utf8 "$dir\local.json"
& $py -m studio.series_next --config "$dir\local.json" --baseline $episodes[1] --out "$dir\next" "$dir\ep04.txt"
```

如需比较两次生成是否逐样本相同，请在另一个空工作目录重跑同一试稿，核对每个回执 `trace.pcm_f32_sha256`。完全命中缓存只能证明原音被复用。若要比较不同说话方案，用同一 `Meter` 对原音和留出句的 `embed` 向量做点积，两个向量已归一化。计分实现见 [series_qa.py](../../../studio/series_qa.py)。

技术试稿的概念依据见[自回归生成与键值缓存](https://huggingface.co/docs/transformers/en/cache_explanation)和[输入处理、生成与显存带宽](https://developer.nvidia.com/blog/demystifying-ai-inference-deployments-for-trillion-parameter-large-language-models/)。第一集数字为说明带宽上限的假设算例，未做产品性能测试。

## 验证范围

- 三篇原创讲稿均在本机运行过，21 个分段全部正常结束。重新启动后，两个独立试读段各做了两次无缓存复测。整集复用缓存测试中，第二集再次导出的 48 kHz 文件与原交付文件逐字节相同。
- 用工作室正式音频环境运行 `python -m unittest discover -s tests -t . -v`，45 项中通过 41 项，含新增的 9 项。另 4 项依赖完整向导录音，旧测试目录停在候选阶段，不能用于这些检查。工作室浏览器测试、Ruff 代码检查与格式检查通过。
- 测试范围限于本次设备、模型和稿件。未做第三方盲听、跨设备复现、长系列或另一场录音的独立验证。
