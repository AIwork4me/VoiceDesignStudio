"""Check the runtime without downloading weights, creating a project or reading drafts."""

import platform
import shutil
import sys
from importlib.metadata import version

from .domain import available
from .engine import HERE, MODELS, REVS
from .runtime import QTT_VERSION, acceleration_mode, check_version


def main():
    print("Python", platform.python_version(), platform.system())
    check_version()
    import torch
    from qwen_tts import Qwen3TTSModel

    import qtt_runtime

    if qtt_runtime.__version__ != QTT_VERSION:
        raise RuntimeError("Restore the bundled qtt_runtime directory.")
    print("QTT", QTT_VERSION, "acceleration", acceleration_mode())
    print(
        "qwen-tts",
        version("qwen-tts"),
        "torch",
        torch.__version__,
        "HIP",
        torch.version.hip,
    )
    for name in (
        "generate_voice_design",
        "create_voice_clone_prompt",
        "generate_voice_clone",
    ):
        if not callable(getattr(Qwen3TTSModel, name, None)):
            raise RuntimeError("Missing Qwen API: " + name)
    if not torch.version.hip or not torch.cuda.is_available():
        raise RuntimeError("No ROCm device. Check the Radeon driver and PyTorch build.")
    props = torch.cuda.get_device_properties(0)
    print(props.name, props.gcnArchName)
    x = torch.ones((1, 2, 64, 64), device="cuda:0", dtype=torch.bfloat16)
    if (
        not (x @ x).eq(64).all().item()
        or not torch.nn.functional.scaled_dot_product_attention(x, x, x)
        .eq(1)
        .all()
        .item()
    ):
        raise RuntimeError("BF16 matmul or SDPA failed.")
    print("PASS BF16 matmul + SDPA on", x.device)
    if not (HERE / ".tools/ffmpeg.exe").is_file() and not shutil.which("ffmpeg"):
        print("Optional FFmpeg missing. Auditions will use the original WAV.")
    print("Local model store", MODELS)
    for k in REVS:
        print(
            k,
            "present"
            if available(k)
            else "not cached yet; prepare from the Studio when needed",
        )
    print("Runtime check complete. This check does not run synthesis.")


if __name__ == "__main__":
    try:
        main()
    except (ImportError, RuntimeError, OSError, LookupError) as exc:
        sys.exit(f"Environment check failed: {exc}")
