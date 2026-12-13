# 真机验证 · Hardware verification

[README](../README.md) · [Reproduce the checks](../CONTRIBUTING.md#test-speech-generation) · [CI](https://github.com/AIwork4me/VoiceDesignStudio/actions/workflows/ci.yml)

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
