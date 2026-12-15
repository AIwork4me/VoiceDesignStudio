"""Shared file primitives, pronunciation matching and the tested AMD loader."""

import hashlib
import json
import os
import platform
import re
import time
from contextlib import contextmanager
from importlib import import_module
from importlib.metadata import version
from importlib.util import find_spec
from pathlib import Path

QWEN_VERSION = "0.1.1"
QTT_VERSION = "1.1.0"


def acceleration_mode():
    """Discover the optional runtime without importing torch into the web service."""
    setting = os.getenv("VDS_QTT")
    if setting is not None:
        return setting
    return "auto" if find_spec("qtt_runtime") is not None else "off"


def _auto_backend(qtt, model, revision):
    if revision and qtt.platform_info()["gfx"] == "gfx1152":
        # Preserve the official dynamic talker for casting. The 860M F4 study
        # found VoiceDesign divergences even after a successful frame check.
        casting = model.model.tts_model_type == "voice_design"
        for name, profile, entry in (
            ("qtt_runtime.fused_860m", "860m-f4-v2", "backend"),
            ("qtt_runtime.checked_860m", "860m-f4-v1", "backend"),
            ("qtt_runtime.gfx1152", "860m-f2-v1", "predictor_backend"),
        ):
            if casting and entry != "predictor_backend":
                continue
            try:
                module = import_module(name)
            except ModuleNotFoundError as exc:
                if exc.name != name:
                    raise
                continue
            if getattr(module, "PROFILE", None) == profile:
                return getattr(module, entry)(model, revision)
        return qtt.graph_backend(model, backend="official")
    return qtt.graph_backend(model, backend="auto")


@contextmanager
def selected_backend(model, revision=None, *, accelerate=True):
    """Only the worker opts in. The pinned runtime owns platform admission."""
    choice = acceleration_mode()
    if choice == "off" or not accelerate:
        yield None
        return
    if choice != "auto":
        raise ValueError("VDS_QTT 只支持 auto 或 off")
    try:
        import qtt_runtime
    except ImportError as exc:
        raise RuntimeError("请检查 qtt_runtime 安装，或设置 VDS_QTT=off") from exc
    if qtt_runtime.__version__ != QTT_VERSION:
        raise RuntimeError("需要 qtt_runtime 1.1.0")
    with _auto_backend(qtt_runtime, model, revision) as selection:
        print("QTT", selection.backend, selection.reason, flush=True)
        yield selection


@contextmanager
def capture_backend(selection, trace):
    """Account for fallbacks per utterance, even when a graph is reused."""
    if selection is None:
        trace["qtt"] = dict(
            selected="official", actual="official", replays=0, fallbacks=[]
        )
        yield
        return
    stats = selection.stats
    before = len(stats.get("fallbacks", []))
    replays = stats.get("replays", 0)
    checks = stats.get("frame_checks", 0)
    convs = stats.get("immediate_convs", 0)
    yield
    fallbacks = stats.get("fallbacks", [])[before:]
    count = stats.get("replays", 0) - replays
    trace["qtt"] = {
        "version": QTT_VERSION,
        "selected": selection.backend,
        "actual": selection.backend if count and not fallbacks else "official",
        "reason": selection.reason,
        "platform": selection.info,
        "fallbacks": fallbacks,
        "replays": count,
    }
    if "profile" in stats:
        trace["qtt"].update(
            profile=stats["profile"], frame_checks=stats["frame_checks"] - checks
        )
    if "immediate_convs" in stats:
        trace["qtt"]["immediate_convs"] = stats["immediate_convs"] - convs


def check_version():
    installed = version("qwen-tts")
    if installed != QWEN_VERSION:
        raise RuntimeError(
            f"需要 qwen-tts=={QWEN_VERSION}，当前为 {installed}。请在本项目重新运行 setup.bat。"
        )


def load(path, default=None):
    p = Path(path)
    return json.loads(p.read_text("utf8")) if p.exists() else default


def save(path, obj):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf8")
    tmp.replace(path)


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def rewrite(text, terms):
    if not terms:
        return text, []
    pattern = "|".join(map(re.escape, sorted(terms, key=len, reverse=True)))
    hits = []

    def replace(m):
        hits.append([m.start(), m[0], terms[m[0]]])
        return terms[m[0]]

    return re.sub(
        r"(?<![A-Za-z0-9_])(?:" + pattern + r")(?![A-Za-z0-9_])", replace, text
    ), hits


def gpu_model(revision, report, models):
    os.environ["HF_HUB_OFFLINE"] = "1"
    check_version()

    import torch
    from qwen_tts import Qwen3TTSModel

    if not torch.version.hip or not torch.cuda.is_available():
        raise RuntimeError("ROCm unavailable, no CPU fallback")
    props = torch.cuda.get_device_properties(0)
    # Match the tested B1 control for both sides of a local audition.
    if platform.system() == "Windows" and props.gcnArchName.split(":")[0] == "gfx1152":
        torch.backends.cuda.enable_flash_sdp(False)
        torch.backends.cuda.enable_mem_efficient_sdp(False)
        torch.backends.cuda.enable_cudnn_sdp(False)
        torch.backends.cuda.enable_math_sdp(True)
    binary_rope = (
        platform.system() == "Windows"
        and props.gcnArchName.split(":")[0] == "gfx1151"
        and torch.__version__ == "2.14.0+rocm10.2.0"
        and version("qwen-tts") == QWEN_VERSION
    )
    if binary_rope:
        # Exercise the actual mask conversion and scan before loading weights.
        try:
            mask = torch.ones((1, 143), device="cuda:0", dtype=torch.long)
            positions = mask.ne(0).float().cumsum(-1)
            if positions.tolist()[0] != list(range(1, 144)):
                raise RuntimeError("incorrect positions")
        except RuntimeError as exc:
            raise RuntimeError("GPU RoPE self-test failed") from exc
    x = torch.ones((1, 2, 64, 64), device="cuda:0", dtype=torch.bfloat16)

    def check_device():
        for i in range(512):
            output = x @ x
            if not torch.all(output == 64).item():
                raise RuntimeError(
                    f"GPU BF16 matmul #{i + 1}: expected 64, mean={output.mean().item()}"
                )
        y = torch.nn.functional.scaled_dot_product_attention(x, x, x)
        if not y.is_cuda or not torch.all(y == 1).item():
            raise RuntimeError("GPU SDPA self-test failed")
        return y, output.mean().item()

    y, mean = check_device()
    info = {
        "os": platform.platform(),
        "python": platform.python_version(),
        "torch": torch.__version__,
        "hip": torch.version.hip,
        "rocm": version("rocm"),
        "qwen": version("qwen-tts"),
        "gpu": props.name,
        "arch": props.gcnArchName,
        "memory": props.total_memory,
        "sdpa": str(y.dtype),
        "matmul": mean,
        "binary_rope": binary_rope,
    }
    print(info, flush=True)
    start = time.perf_counter()
    model = Qwen3TTSModel.from_pretrained(
        str(models / revision),
        device_map="cuda:0",
        dtype=torch.bfloat16,
        attn_implementation="sdpa",
    )
    if not all(p.is_cuda for p in model.model.parameters()):
        raise RuntimeError("Model is not fully on the GPU.")
    if binary_rope:
        # Qwen's 0/1 mask is long. Avoid the failing HIP long -> float copy
        # only at RoPE entry. Keep Qwen's positions, deltas and SDPA unchanged.
        from weakref import WeakMethod

        talker = model.model.talker
        # Do not keep VoiceDesign weights alive when loading Base.
        original = WeakMethod(talker.get_rope_index)

        def rope_index(attention_mask):
            return original()(attention_mask.ne(0))

        talker.get_rope_index = rope_index
    info.update(
        load_s=time.perf_counter() - start,
        device=str(model.device),
        speakers=model.get_supported_speakers(),
        languages=model.get_supported_languages(),
    )
    info["revision"] = revision
    model.check_device = check_device
    save(report, info)
    return model
