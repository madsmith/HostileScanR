"""Tests for torch device resolution."""

from __future__ import annotations

from hostile_scanner.utils.torch_device import resolve_device


def test_override_used_verbatim():
    # A concrete override short-circuits before importing torch.
    assert resolve_device("cpu") == "cpu"
    assert resolve_device("cuda") == "cuda"


def test_auto_resolves_to_a_known_device():
    assert resolve_device("auto") in ("cuda", "mps", "cpu")
    assert resolve_device(None) in ("cuda", "mps", "cpu")
