"""Compute device selection: CUDA, then Apple MPS, then CPU.

torch is imported lazily and is optional: without `requirements-model.txt`
installed every query answers "cpu" and the API still boots, lists jobs and
serves the explorer. `DUBBING_DEVICE` (`auto|cuda|mps|cpu`) overrides the
choice; asking for a device that is not present falls back to CPU with a
warning instead of failing, so a GPU is never hard-required.
"""

import gc
import logging

logger = logging.getLogger(__name__)

DEVICES = ("auto", "cuda", "mps", "cpu")


def _torch():
    try:
        import torch
    except ImportError:
        return None
    return torch


def cuda_available() -> bool:
    torch = _torch()
    return bool(torch and torch.cuda.is_available())


def mps_available() -> bool:
    torch = _torch()
    return bool(torch and getattr(torch.backends, "mps", None) and torch.backends.mps.is_available())


def resolve_device(preference: str = "auto") -> str:
    pref = (preference or "auto").lower()
    if pref not in DEVICES:
        raise ValueError(f"DUBBING_DEVICE must be one of {DEVICES}, got {preference!r}")
    if pref == "auto":
        if cuda_available():
            return "cuda"
        if mps_available():
            return "mps"
        return "cpu"
    if pref == "cuda" and not cuda_available():
        logger.warning("DUBBING_DEVICE=cuda but no CUDA device is present; using CPU")
        return "cpu"
    if pref == "mps" and not mps_available():
        logger.warning("DUBBING_DEVICE=mps but MPS is not available; using CPU")
        return "cpu"
    return pref


def release_memory() -> None:
    """Drop cached allocator blocks after a model is deleted."""
    gc.collect()
    torch = _torch()
    if torch is None:
        return
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    elif mps_available() and hasattr(torch, "mps"):
        torch.mps.empty_cache()


def reset_peak_memory() -> None:
    torch = _torch()
    if torch is not None and torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()


def peak_memory_gib() -> float | None:
    torch = _torch()
    if torch is None or not torch.cuda.is_available():
        return None
    return torch.cuda.max_memory_allocated() / 1024**3


def torch_dtype(device: str, prefer_bf16: bool = False):
    """bf16 on CUDA when asked (MADLAD), fp16 on CUDA otherwise, fp32 elsewhere."""
    torch = _torch()
    if torch is None:
        return None
    if device == "cuda":
        return torch.bfloat16 if prefer_bf16 else torch.float16
    return torch.float32
