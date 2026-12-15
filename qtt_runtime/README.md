# QTT runtime · source provenance

The eleven Python files in this directory come from [AIwork4me/Qwen3-TTS-ROCm at 97b588f](https://github.com/AIwork4me/Qwen3-TTS-ROCm/tree/97b588fa7628558c7286a658416bd51929b4cb9a/runtime/qtt_runtime), merged in [PR 12](https://github.com/AIwork4me/Qwen3-TTS-ROCm/pull/12). See [NOTICE](NOTICE), [Apache 2.0](../LICENSE) and [per-file SHA-256 values](source.json).

Keeping a complete copy makes the ZIP and a Git checkout use the same guarded backend. Make changes upstream and refresh the entire snapshot with its notice and SHA-256 manifest. The [bundle test](../tests/test_bundled_runtime.py) verifies the normalized Python sources and the core hash required by the 860M gate. Studio lint and formatting exclude these upstream files.

The application enables guarded acceleration on a new workspace and honors explicit opt-outs. See [runtime selection](../studio/runtime.py) and [AMD setup](../docs/amd-runtime.md).
