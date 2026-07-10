#!/usr/bin/env python
"""Verify the installed PyTorch build can actually use the GPU.

Ported from HostileCoPilot's cuda_test.py. Run after cuda_install.py to confirm
torch sees CUDA (or MPS) and can run a compute kernel on the device:

    uv run python cuda_test.py
"""

from __future__ import annotations

import sys
import time

import torch


def warmup(device: torch.device) -> None:
    dummy = torch.randn((1024, 1024), device=device)
    _ = dummy @ dummy
    if device.type == "cuda":
        torch.cuda.synchronize()
    elif device.type == "mps":
        torch.mps.synchronize()


def main() -> int:
    print("=== CUDA TEST ===")

    # 1. Basic availability.
    print("torch.__version__:", torch.__version__)
    print("torch.cuda.is_available():", torch.cuda.is_available())
    print("torch.version.cuda:", torch.version.cuda)

    if not torch.cuda.is_available():
        print("CUDA NOT AVAILABLE — PyTorch is running CPU-only.")
        print("Run cuda_install.py to install a GPU-appropriate build.")
        return 1

    # 2. Device info.
    device_index = torch.cuda.current_device()
    print("CUDA Device Index:", device_index)
    print("CUDA Device Name:", torch.cuda.get_device_name(device_index))

    # 3. Initialize CUDA.
    torch.cuda.init()
    print("CUDA runtime initialized.")

    device = torch.device("cuda")

    # 4. Actual GPU compute test.
    warmup(device)

    print("\nRunning a 4000x4000 GEMM (matrix multiply) on GPU...")
    torch.cuda.synchronize()

    x = torch.randn((4000, 4000), device=device)
    y = torch.randn((4000, 4000), device=device)
    torch.cuda.synchronize()

    start = time.time()
    z = x @ y  # heavy GPU operation
    torch.cuda.synchronize()
    elapsed = time.time() - start

    print(f"Matrix multiply completed in {(elapsed * 1000):.1f} ms")
    if elapsed < 0.05:
        print("Success")
        return 0

    print("Error: Matrix multiply took too long.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
