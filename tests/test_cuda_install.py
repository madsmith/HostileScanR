"""Tests for the repo-root cuda_install.py helper script."""

from __future__ import annotations

import pathlib
import subprocess
import sys

_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import cuda_install  # noqa: E402


def test_index_mapping_covers_cu132_and_falls_back():
    assert cuda_install.get_pytorch_index("13.2").endswith("/cu132")
    assert cuda_install.get_pytorch_index("13.0").endswith("/cu130")
    assert cuda_install.get_pytorch_index("12.4").endswith("/cu124")
    assert cuda_install.get_pytorch_index("11.0").endswith("/cpu")  # too old
    assert cuda_install.get_pytorch_index(None).endswith("/cpu")


def test_get_cuda_version_parses_nvidia_smi(monkeypatch):
    fake = subprocess.CompletedProcess(["nvidia-smi"], 0, stdout="CUDA Version: 13.2 ", stderr="")
    monkeypatch.setattr(cuda_install.platform, "system", lambda: "Windows")
    monkeypatch.setattr(cuda_install.subprocess, "run", lambda *a, **k: fake)
    assert cuda_install.get_cuda_version() == "13.2"


def test_get_cuda_version_none_when_nvidia_smi_missing(monkeypatch):
    def _raise(*args, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(cuda_install.platform, "system", lambda: "Windows")
    monkeypatch.setattr(cuda_install.subprocess, "run", _raise)
    assert cuda_install.get_cuda_version() is None


def test_get_cuda_version_none_on_error_return_code(monkeypatch):
    fake = subprocess.CompletedProcess(["nvidia-smi"], 1, stdout="", stderr="driver error")
    monkeypatch.setattr(cuda_install.platform, "system", lambda: "Windows")
    monkeypatch.setattr(cuda_install.subprocess, "run", lambda *a, **k: fake)
    assert cuda_install.get_cuda_version() is None
