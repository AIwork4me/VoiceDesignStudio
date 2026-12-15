# 真机验证 · Hardware verification

[README](../README.md) · [Reproduce the checks](../CONTRIBUTING.md#test-speech-generation) · [CI](https://github.com/AIwork4me/VoiceDesignStudio/actions/workflows/ci.yml)

For Radeon 860M (gfx1152), see the [bundled runtime and default selection](amd-runtime.md) and the [F4 v2 paired generation, decoder and fallback tests in Qwen3-TTS-ROCm](https://github.com/AIwork4me/Qwen3-TTS-ROCm/tree/main/research/QTT-GRAPH-1.1/evidence/gfx1152-f4-v2). The [three-part 860M replay](../voice-gallery/engineer-90s/replay.json) reproduced each study waveform on the bundled runtime with default settings. This compares two accelerated runs. See [strict paired tests](https://github.com/AIwork4me/Qwen3-TTS-ROCm/tree/main/research/QTT-GRAPH-1.1/strict-860m) for comparisons with standard generation. The following wizard results use the 8060S.

### Reference stack

| Component | Observed value |
| --- | --- |
| OS and GPU | Windows 11 x64 build 26300 · AMD Radeon 8060S · gfx1151 |
| Driver | 32.0.22032.6002 |
| Runtime | Python 3.12.13 · ROCm 10.2.0 · HIP 7.17.26434 |
| Inference | PyTorch 2.14.0+rocm10.2.0 · BF16 · SDPA · [qwen-tts 0.1.1](https://pypi.org/project/qwen-tts/0.1.1/) |
| VoiceDesign | [Qwen3-TTS-12Hz-1.7B-VoiceDesign @ 5ecdb67](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign/tree/5ecdb67327fd37bb2e042aab12ff7391903235d3) |
| Base | [Qwen3-TTS-12Hz-1.7B-Base @ fd4b254](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base/tree/fd4b254389122332181a7c3db7f27e918eec64e3) |

[Locked Windows packages](../requirements/windows-gfx1151.txt) · [Model constants](../studio/engine.py) · [Library version guard](../studio/runtime.py)

### First standalone smoke run

**PASS** · Local Chromium drove the F01 example through three real candidates and the first new script. Base used candidate A's original waveform and transcript. The recorded reference hash matched. All four WAVs fully decoded at 24 kHz mono, passed the finite, signal and clipping checks and had a generation end marker.

| Output | Audio (s) | Generation (s) | SHA-256 of original WAV |
| --- | ---: | ---: | --- |
| A | 16.16 | 32.85 | `28e3b144b87f173867a86a56aacb318bf9c7b8b36b27998e41d7ba28ee38e966` |
| B | 16.56 | 21.76 | `22b3dd6d41a37c5ba5071907533baffd797194a83328e1554a680abb57e2fefe` |
| C | 16.40 | 28.17 | `32bee2a7e73cab64410713e766a866172e526b0e5eea1b0cc473e0cbbcfee99e` |
| Base A | 16.96 | 35.44 | `5f9bf195406071418c0b59f62469a3535421d71f2640fcd92b2b25188d42655c` |

Generation times include GPU synchronization and exclude model loading, file writing and audition normalization. Model loading took 4.46 s for VoiceDesign and 4.24 s for Base. These measurements describe one run with cached weights. Random sampling and hardware affect results. Hashes identify local artifacts and are not targets for a fresh run.

**PENDING_HUMAN** · Voice identity, naturalness, pacing and pronunciation require a listener. No audio or approval record is distributed. Hosted CI checks the editor and application logic without GPU inference. Other devices remain unverified.

### Full workflow and transfer

**PASS** · A separate `python -m tests.gpu --wizard` run on the same stack exercised [the browser workflow](../tests/gpu.py) with fresh sampling. All nine original WAVs decoded at 24 kHz mono and matched their recorded SHA-256 values. Every Base job reported the same original reference hash, including the job in a fresh workspace.

| Stage | Audio (s) | Generation (s) | SHA-256 of original WAV |
| --- | ---: | ---: | --- |
| Candidate a | 16.24 | 36.67 | `c5a52d1653fa0fbfb3cb9917f52cac0590f5c84bede2926fdcb849b8e7e3bb63` |
| Candidate b | 17.04 | 31.49 | `19f2ea1fddf3fdc43dd38239f41100139826a075b601e3011ec3662fc2415dc7` |
| Candidate c | 16.32 | 32.04 | `f30f48f46ac2c4c3f4d16b361fcd440609652c5820657699a611967620643043` |
| Script a | 16.40 | 34.33 | `80cb7cc6802450a059b657d12e5366bff2278345b2ad24c27217f2589b507fd4` |
| Script b | 38.00 | 69.76 | `aaeb2901774b85bf833ef8b76eb77aa1d09113eeb984dea133ad23f0a0728f53` |
| Script c | 169.60 | 267.07 | `6a27ff734f12249c9c62a41146ef98cf304551782df2ee6978f9f80d9f868c95` |
| Before | 6.64 | 25.19 | `c4e6251e50f499d006506f72d7ad757bdb20ed6b9975bd4bddd7403c9e224bc6` |
| After | 7.04 | 25.40 | `b5112b4fa3d61bd641f3893d19f540531a18cd7314d083feb7b0f4e4ff496367` |
| After import | 16.40 | 27.66 | `d3d2c19c08da85d8a615a2bddbe171178b763e5df46682c558b4b9064aba8764` |

- All three new scripts together covered 31 terms and one pause rule. Approval stayed disabled without listening decisions.
- The “Before” and “After” rows are readings of the same sentence around GEMM. The fixture test applied a trial correction on a disposable copy. B and C became stale, while A kept its original hash.
- The exported draft was imported into an empty workspace. Reconfirming the reference triggered a fresh reading of script A. The output hash changed even though the reference hash stayed the same. This checks the transfer mechanism only.
- All 13 unit and integration checks passed with this run's temporary fixture. The [hosted checks](https://github.com/AIwork4me/VoiceDesignStudio/actions/runs/49050565220) independently exercised the lightweight environment.
- The Windows asyncio log included connection resets (WinError 10054) during browser playback. The run completed and all stored WAVs verified. Continuous playback and perceived quality still need a listener.
