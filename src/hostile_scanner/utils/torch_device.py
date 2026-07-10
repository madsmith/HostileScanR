"""Shared torch device resolution.

torch is imported lazily so importing this module does not require the ML stack.
"""

from __future__ import annotations


def resolve_device(override: str | None = None) -> str:
    """Resolve the torch device.

    If ``override`` is a concrete device ("cuda"/"mps"/"cpu") it is used as-is;
    None or "auto" auto-selects the best available (cuda > mps > cpu).
    """
    if override and override != "auto":
        return override

    import torch

    if torch.cuda.is_available():
        return "cuda"
    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"
