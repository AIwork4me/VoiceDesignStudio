# 讲解版男攻城狮 · 复现 L01

[声音案例](../voice-gallery/lecturer-male-engineers/) · [完整复现参数](../voice-gallery/lecturer-male-engineers/replay.json) · [正文](../voice-gallery/lecturer-male-engineers/body.txt)

**L01 是用户略偏好的一个候选，不是新的官方默认，也不是对所有内容或硬件的音色保证。** 原 `male-engineers` 的 ICL 样例和注册保留。这里只为「讲解版」保存独立的 x-vector-only 输出和与其登录参考配对的复现材料。

## 这次上线范围

本次是用户明确要求将 L01 的复现方式交付到 `AIwork4me/VoiceDesignStudio` 的相关提交。公开或本机已有授权不等于能任意公开原视频；提交只附3.02秒配对参考和合成样音，不附带整片原视频、其它候选、私人音频、模型权重或缓存。使用前请保留 AI 合成标识，不冒称老石谈芯本人；有关来源及授权范围见案例页。

## 推荐：在另一台 AMD Radeon 上按相同协议试听

`replay.py` 不加载私有提示词文件：从发布参考提取 2048 维声纹，显式只在 `x_vector_only_mode=True` 下生成，不使用 ICL 的参考码或文本。它直接调用固定版本的 `qwen-tts` 官方 Python API。

1. 安装仓库所用 GPU 环境。按 [Windows gfx1151 依赖](../requirements/windows-gfx1151.txt) 准备 Python 3.12，`qwen-tts==0.1.1`、>=1.12 的 PyTorch **ROCm** 栈、`soundfile`、`librosa`。除 Radeon 8060S 外，其他显卡/ROCm 版本没有在本提交里实测。需保留约 8GB 内存给模型及生成过程；CPU 长稿很慢，仅用于协议检查。
2. **准备模型**：使用你自己的本地模型存储。目标模型 `Qwen/Qwen3-TTS-12Hz-1.7B-Base`，固定 revision `fd4b254389122332181a7c3db7f27e918eec64e3`；`replay.json` 列出 11 个需校验的文件及 SHA-256。可先由 VoiceDesignStudio 的「准备 Base」完成，将快照/模型目录传入 `--models`，不要用生成参考里的公共 3 秒文件替换模型。
3. 从仓库根目录运行下方命令。输出必须指向一个尚不存在的 WAV；脚本同时写旁边的 `.receipt.json`，包含实际运行参数、参考及模型哈希、设备、阶段耗时，以及 WAV 哈希是否与本次原样基线相同。若再次运行请换输出名，不覆写这次基线。

```powershell
$env:PYTHONPATH = (Get-Location).Path
& .\.venv\Scripts\python.exe .\lecturer_repro\replay.py `
    --models 'D:\models\Qwen3-TTS-12Hz-1.7B-Base' `
    --out .\artifacts\lecturer-L01-replay.wav `
    --caption 'another machine, original paragraph'
```

在 Linux / macOS 上，将 Python 路径换成环境中的解释器。依赖与测试命令均从仓库根目录执行；只要同一模型快照，不需要连同本机或其它机器上的缓存。要明确关闭 VoiceDesignStudio 的加速，先设 `$env:VDS_QTT='off'`；这份独立脚本不会导入或安装它的 graph 加速。若只想检查协议，CPU 用 `--device cpu --dtype float32 --attn eager`，长度/声音与 ROCm BF16 不可直接等同。独立复现脚本使用官方API的SDPA路径，不叠加项目内已发布的gfx1151特殊运行路径。原稿耗时不能当作另一硬件的预测。

## 新稿复用：怎样保持是这个声线

将 `body.txt` 换成您自己的短文，保留同一个参考和标记 `x_vector_only_mode=True`。不要为 x-vector-only 添加参考文本或参考码。`replay.py` 专门复现已发布正文固定稿；其它文案请按照同一 API 写自己的调用，下面的最小示例可修改 `NEW_TEXT`。

```python
import torch, soundfile as sf
from qwen_tts import Qwen3TTSModel

m = Qwen3TTSModel.from_pretrained(
    local_base_path,
    device_map="cuda:0",
    dtype=torch.bfloat16,
    attn_implementation="sdpa",
)
ref, sr = sf.read(
    "voice-gallery/lecturer-male-engineers/paired-reference/source_3s.wav",
    dtype="float32",
)
prompt = m.create_voice_clone_prompt((ref, sr), x_vector_only_mode=True)
torch.manual_seed(20261232)  # 复测同配置用；不同机器/后端不能保证同字节或同长度
NEW_TEXT = "用你自己的新讲解稿替换这一行。"
wavs, rate = m.generate_voice_clone(
    text=NEW_TEXT,
    voice_clone_prompt=prompt,
    language="Chinese",
    non_streaming_mode=True,
    do_sample=True,
    temperature=1.0,
    top_k=50,
    top_p=1.0,
    repetition_penalty=1.05,
    subtalker_dosample=True,
    subtalker_temperature=1.0,
    subtalker_top_k=50,
    subtalker_top_p=1.0,
    max_new_tokens=2200,
)
sf.write("new-lecturer-take.wav", wavs[0], rate, subtype="FLOAT")
```

**重要：**这是用户认可条件的配合尝试，并非保证任意文本都叫好。最初 L01 48.16 秒；相同 prompt 的三条首批样本是48.24、50.64秒，扩写 F01 反而47.60秒。如果一次运行时长或内容不合格，不要靠剪拼音频或反复换种子来凑到60秒。长一时段更易出现术语不稳定/尾部漂移，先听全稿再采用。

## 判断复现成功，不只盯一个 SHA

1. 用 `Get-FileHash` 检查配对参考字节，以及模型卡/配置和权重的 SHA-256：必须完全匹配 `replay.json` 所列。
2. 至少看回执中的模式、实际参数及设备。模型/设备或后端不同，最终音频字节/时长可能不同；seed不是跨机器比特级承诺。
3. 回执的 `matches_published_L01_bytes` 只有在 WAV 逐字节一致时为真。若不同，不自动判定音色失败：先听完 48秒稿、重点关注语速、自然断句、换气、术语及声纹附近变化；必要时用独立声纹或本地 ASR 辅助诊断。ASR错词不等于实际念错。
4. 若要复现核心硬件链路，Windows Radeon 8060S/ROCm 原实验是 `gfx1151`、PyTorch `2.14.0+rocm10.2.0`、`qwen-tts 0.1.1`、官方模型 `sdpa`。项目自己的 `runtime.gpu_model` 在这款机器内含已验证的 RoPE 整数掩码兼容处理；该公开独立脚本使用直接官方API，不重复运行时内的兼容处理。不同运行器可能造成数值差别，不能直接等同于换声。当前公开脚本的复核：干净的同源快照重新提取声纹，来源指纹与 L01 原条件相同，实测新生成 50.08 秒，仍未与 48.16 秒基线逐字节一致（同环境单次结果，不能推断跨卡复现率）。见公开案例引用说明；一个新稿不能自动作为 L03 新精选集。

## 有公开证据限制

- 不随仓库分发模型权重；首次实验以项目已经保存的权重与参考复测。音频为 AI 合成，不是原作者本人作品或发言人。公开推理运行器的结果仍要看具体设备、运行时和您实际听到的质量，不据单次运行推断普遍通过。
- 本案例不改旧样音、默认角色或旧验收数字；约60秒的生产一致性目标仍未解决。勿根据某一次好结果宣称已足够长期使用。
- 声纹对照只提示相对于原始参考的保存情况，不能证明真人身份、自然度或跨句全对。