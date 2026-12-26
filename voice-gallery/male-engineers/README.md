# 男攻城狮 · 技术讲解声线

**要沿用 EP01–03 的讲课声音，请看[老石谈芯的声音 · 三集听审与方法](series/)和[下一集操作步骤](series/RUN.md#下一集)。** 三集使用单独获授权的 6.55 秒人声与逐字稿，需在本机保留原件。下方的 6.24 秒合成样音属于原来的「男攻城狮」角色，默认配置保持不变。

**本地默认声线；优先用于本地 AI、英文字母术语和数字较多的中文技术短视频。** 本页记录项目使用者对固定样音的听审与选择：「老石谈芯」是 LivingCourse 项目中给这条声线的参考定位，不代表该 B站博主的真人声线或身份。请保留 AI 合成标注。

| 本机首选 | 试听 | 核验 |
| --- | --- | --- |
| `男攻城狮`（`male-engineers`） | [6.24 秒固定样音 · sample.wav](sample.wav) | SHA-256 `db7ead4ca0b1eb9b09051f3d595beb28bb50b7db1f1ef9c93ebbbc0c4c698076` |

## 适合场景

面向对显卡、AI 和 PC 技术感兴趣的听众，在 1–2 分钟讲解或知识类短视频中播报。用户对这条声线的听审反馈是 **「非常ok」**；选择它作本机默认，不是上游仓库对所有场景的统一推荐。

## 用这条声线讲新稿

**用这个固定 WAV 作为克隆参考，不要只粘贴下面的音色描述重新生成。** 叙述文字与参考录音必须对齐。当前样例用 VoiceDesignStudio 官方 `Qwen3-TTS-12Hz-1.7B-Base`，通过 `create_voice_clone_prompt(..., x_vector_only_mode=False)` 取得参考提示，再用 `generate_voice_clone` 生成新文案。此次仅发表样例与复现参数，未将权重重新分发，也未改上游核心算法。

- 模型：`Qwen/Qwen3-TTS-12Hz-1.7B-Base`，固定 revision `fd4b254389122332181a7c3db7f27e918eec64e3`。
- 参考样音：[sample.wav](sample.wav)，24 kHz 单声道 FLOAT，149760 个采样，6.24 秒，原始生成未经后处理。不能从随机种子或文字描述单独重建该样音。
- 参考录音的朗读文字就是下列新稿。本地复用时可保留同一参考及转写，按句写新稿；工程中的去重校验是对相同文本的提醒，并不等于内容安全审查。
- 同一固定样音可以复用已缓存的条件提示；不要把某个新句的尾部再当成下一句的参考，以免逐句漂移。模型、参考文件变更或跨硬件后，应重新听审。

```text
今天我们来认识一下显卡和处理器。它们各自负责不同的工作，一起完成计算任务。
```

固定录音的起始制作颜色描述（仅供记录最初的声音设计，**不是复现本次固定声线的充分条件**）：

```text
A warm, confident Mandarin-speaking female narrator with a rich, clear middle register. Bright curiosity and enthusiastic discovery in the opening question, then a relaxed, friendly, articulate invitation in the closing sentence. Natural conversational pace, soft polished recording, clearly pronounce ROCm as separate English letters with the R sounding like are.
```

## 录制配置与可追溯性

| 配置 | 已保存值 |
| --- | --- |
| 目标声线名称 | 男攻城狮（项目角色名，不是姓名或性别认证） |
| 模型与设备 | `Qwen/Qwen3-TTS-12Hz-1.7B-Base` · AMD Radeon 8060S（gfx1151） · Windows 11 · ROCm/PyTorch 2.14.0+rocm10.2.0 · Qwen-TTS 0.1.1 |
| 参考及产出来源 | 本地完成的小样测试；未把任何 YouTube/Bilibili 音频打包上载；此文件为合成输出，不是作者真人录音 |
| 条件生成 | `x_vector_only_mode=False`；由完整参考音频与其逐字转写建立 ICL 条件 |
| 采样 | temperature 0.9，top_k 50，top_p 1.0，repetition_penalty 1.05，启用 subtalker sampling，subtalker temperature 0.9，top_p 1.0，top_k 50，`non_streaming_mode=True`，`language='Chinese'`，`do_sample=True`，随机种子 42 |
| 用户本机状态 | 单条试听样音经用户验收并要求优先使用，在本机登记。既不是盲测结论，也不是对所有脚本/硬件的无限复制保证 |

原始运行记录与用户审阅说明不随普通图库公开上传；与上游仓库无关的私人项目细节仅在本机保存。需要复现某条新文案的现场音色，应使用对应声音配置版本，而非只依赖显卡型号或 seed。

## 适用范围与节制

- 用于用户明确认可的中文技术解说声线；不宣称其音质与作者身份有客观认证，也不将此角色仿冒为老石谈芯本人。
- 脚本、音色、模型及平台使用权限取决于相关素材和模型条款。确切使用前需确认。保留合成说明，避免误导、冒充或把合成声音用于用户未授权的身份表述。
- 同一条已通过人工验收的基线音频原字节发布；其它句式长短、数字或专业词仍可能漂移，生成后应抽查试听。
