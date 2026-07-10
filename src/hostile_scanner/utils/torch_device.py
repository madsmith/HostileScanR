"""Shared torch device resolution.

torch is imported lazily so importing this module does not require the ML stack.
"""

from __future__ import annotations


def resolve_device() -> str:
    """Pick the best available torch device (cuda > mps > cpu)."""
    import torch

    if torch.cuda.is_available():
        return "cuda"
    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"
