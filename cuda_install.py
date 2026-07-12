#!/usr/bin/env python
"""Install a GPU-appropriate PyTorch build into the uv project environment.

The scanner's detector runs an Ultralytics YOLO model, which needs torch +
torchvision. The default PyPI wheels don't always match the machine's GPU, so this
script detects the NVIDIA CUDA version via ``nvidia-smi`` and installs the matching
wheels from the official PyTorch index (falling back to the CPU-only wheels when no
usable GPU is found).

Run it AFTER ``uv sync``. Because the install happens outside the lockfile, a later
``uv sync`` can revert torch to the PyPI build - re-run this if that happens. When
we package a standalone build, the bootstrapper runs this as a first-run step.

    uv run python cuda_install.py

Verify the result with cuda_test.py.
"""

from __future__ import annotations

import platform
import re
import subprocess
import sys

_PACKAGES = ["torch", "torchvision"]
_CPU_INDEX = "https://download.pytorch.org/whl/cpu"

# CUDA wheel series PyTorch publishes, highest first, keyed by major*10 + minor.
# UPDATE this list as PyTorch ships new cuXXX wheels (see pytorch.org/get-started).
_CUDA_INDEXES: list[tuple[int, str]] = [
    (132, "https://download.pytorch.org/whl/cu132"),
    (130, "https://download.pytorch.org/whl/cu130"),
    (128, "https://download.pytorch.org/whl/cu128"),
    (126, "https://download.pytorch.org/whl/cu126"),
    (124, "https://download.pytorch.org/whl/cu124"),
    (121, "https://download.pytorch.org/whl/cu121"),
    (118, "https://download.pytorch.org/whl/cu118"),
]

# Seconds to wait on nvidia-smi before giving up (it can hang on a broken driver).
_PROBE_TIMEOUT = 10


def get_cuda_version() -> str | None:
    """Return the driver's max CUDA version via nvidia-smi, or None.

    None means there's no usable NVIDIA GPU: nvidia-smi is absent, hung, returned
    an error (driver present but broken), or produced output we couldn't parse.
    """
    if platform.system() == "Darwin":
        return None  # macOS has no CUDA

    try:
        result = subprocess.run(
            ["nvidia-smi"], capture_output=True, text=True, timeout=_PROBE_TIMEOUT
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None
    if result.returncode != 0:
        return None

    match = re.search(r"CUDA Version:\s*(\d+\.\d+)", result.stdout)
    return match.group(1) if match else None


def get_pytorch_index(cuda_version: str | None) -> str:
    """Map a CUDA version to the appropriate PyTorch wheel index (CPU if None/old)."""
    if cuda_version is None:
        return _CPU_INDEX

    major, minor = map(int, cuda_version.split("."))
    version = major * 10 + minor
    for threshold, url in _CUDA_INDEXES:
        if version >= threshold:
            return url
    return _CPU_INDEX  # driver too old for any published CUDA wheel


def main() -> int:
    cuda_version = get_cuda_version()
    index_url = get_pytorch_index(cuda_version)

    if cuda_version:
        print(f"Detected NVIDIA CUDA {cuda_version}")
    else:
        print("No usable NVIDIA GPU detected - installing CPU-only PyTorch")
    print(f"PyTorch index: {index_url}")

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
