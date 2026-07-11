#!/usr/bin/env python
"""Install a GPU-appropriate PyTorch build into the uv project environment.

Ported from HostileCoPilot's cuda_install.py and adapted for uv. The scanner's
detector runs an Ultralytics YOLO model, which pulls in torch/torchvision. The
default PyPI wheels do not always match the machine's CUDA runtime, so this script
detects the installed CUDA version via ``nvidia-smi`` and installs the matching
wheels from the official PyTorch index.

Run it AFTER ``uv sync`` (which resolves torch/torchvision from PyPI). Because the
install happens outside the lockfile, a subsequent ``uv sync`` can revert torch to
the PyPI build - re-run this script if that happens. When we package a standalone
executable, this detection becomes a first-run setup phase instead.

    uv run python cuda_install.py

Verify the resulting install with cuda_test.py.
"""

from __future__ import annotations

import platform
import re
import subprocess
import sys

# torchaudio is intentionally omitted: HostileScanR has no audio pipeline; the
# detector only needs torch + torchvision (via ultralytics).
_PACKAGES = ["torch", "torchvision"]


def get_cuda_version() -> str | None:
    """Return the max CUDA version reported by nvidia-smi, or None."""
    if platform.system() == "Darwin":
        return None  # macOS uses MPS, not CUDA

    try:
        result = subprocess.run(["nvidia-smi"], capture_output=True, text=True)
    except FileNotFoundError:
        return None

    # Parse "CUDA Version: 12.4" from the header.
    match = re.search(r"CUDA Version:\s*(\d+\.\d+)", result.stdout)
    if match:
        return match.group(1)
    return None


def get_pytorch_index(cuda_version: str | None) -> str:
    """Map a CUDA version to the appropriate PyTorch wheel index URL."""
    if cuda_version is None:
        return "https://download.pytorch.org/whl/cpu"

    major, minor = map(int, cuda_version.split("."))
    version = major * 10 + minor  # 12.4 -> 124

    # Available indexes: cu118, cu121, cu124, cu126, cu128, cu130
    if version >= 130:
        return "https://download.pytorch.org/whl/cu130"
    if version >= 128:
        return "https://download.pytorch.org/whl/cu128"
    if version >= 126:
        return "https://download.pytorch.org/whl/cu126"
    if version >= 124:
        return "https://download.pytorch.org/whl/cu124"
    if version >= 121:
        return "https://download.pytorch.org/whl/cu121"
    if version >= 118:
        return "https://download.pytorch.org/whl/cu118"
    return "https://download.pytorch.org/whl/cpu"


def main() -> int:
    cuda_version = get_cuda_version()
    index_url = get_pytorch_index(cuda_version)

    if cuda_version:
        print(f"Detected CUDA {cuda_version}")
    else:
        print("No CUDA detected, installing CPU version")

    print(f"Using index: {index_url}")

    # Install into the uv-managed project environment. uv venvs don't ship pip, so
    # use "uv pip" rather than "python -m pip".
    command = ["uv", "pip", "install", "--upgrade", *_PACKAGES, "--index-url", index_url]
    print("Running:", " ".join(command))

    try:
        subprocess.run(command, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        print(f"Failed to install PyTorch: {exc}")
        return 1

    print("Done!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
