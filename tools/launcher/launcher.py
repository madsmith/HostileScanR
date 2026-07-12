"""First-run bootstrapper / launcher for the packaged HostileScanR app.

Ships as a small windowed exe (see HostileScanR.spec). On first run it provisions a
uv-managed Python env + a GPU-appropriate PyTorch under
``%LOCALAPPDATA%/Bitforged/HostileScanR/runtime`` (showing a small progress
window), installs the bundled app wheel, then launches the GUI. Subsequent runs
skip straight to launching the app.

Stdlib only (plus the bundled ``cuda_install`` module for the PyTorch index map);
it must not import the app or torch.

Expected bundle layout (next to this exe once frozen):
    HostileScanR.exe
    uv.exe
    payload/hostile_scanner-<ver>-py3-none-any.whl
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import traceback
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

import cuda_install  # bundled alongside the launcher; provides get_pytorch_index()

_APP_ORG = "Bitforged"
_APP_NAME = "HostileScanR"
_PYTHON_VERSION = "3.12"
# The bundle's payload/ contains exactly one wheel (the app); the normalized wheel
# name (e.g. hostilescanr-<ver>-py3-none-any.whl) varies, so match any .whl.
_WHEEL_GLOB = "*.whl"

# Don't pop a console window for child processes under the windowed launcher.
_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

# A fresh install ends up ~7.5 GB on disk (venv + uv cache + python). The
# progress bar tracks runtime-dir growth toward this nominal target, capped at
# 99% until setup actually finishes.
_TARGET_INSTALL_BYTES = int(7.5 * 1024**3)


# ===== locations =====
def bundle_dir() -> Path:
    """Folder containing this exe (and uv.exe + payload/)."""
    return Path(sys.executable).resolve().parent


def runtime_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / _APP_ORG / _APP_NAME / "runtime"


def _uv_exe() -> Path:
    return bundle_dir() / "uv.exe"


def _payload_wheel() -> Path:
    payload = bundle_dir() / "payload"
    wheels = sorted(payload.glob(_WHEEL_GLOB))
    if not wheels:
        raise FileNotFoundError(f"No app wheel found in {payload}")
    return wheels[-1]


def _venv_python(runtime: Path) -> Path:
    return runtime / "venv" / "Scripts" / "python.exe"


def _venv_pythonw(runtime: Path) -> Path:
    return runtime / "venv" / "Scripts" / "pythonw.exe"


def _marker(runtime: Path) -> Path:
    return runtime / "setup.json"


def _dir_size(path: Path) -> int:
    """Total bytes under path; tolerant of files appearing/vanishing mid-scan."""
    total = 0
    stack = [str(path)]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as entries:
                for entry in entries:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                        elif entry.is_file(follow_symlinks=False):
                            total += entry.stat(follow_symlinks=False).st_size
                    except OSError:
                        continue
        except OSError:
            continue
    return total


# ===== setup =====
def needs_setup(runtime: Path, wheel: Path) -> bool:
    if not _venv_python(runtime).exists():
        return True
    marker = _marker(runtime)
    if not marker.exists():
        return True
    try:
        data = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return True
    # A newer bundle (different wheel) upgrades the app in-place, keeping torch.
    return data.get("wheel") != wheel.name


def _env(runtime: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["UV_CACHE_DIR"] = str(runtime / "uv-cache")
    env["UV_PYTHON_INSTALL_DIR"] = str(runtime / "python")
    env["NO_COLOR"] = "1"
    return env


def _run(cmd: list, runtime: Path, log) -> None:
    log.write("\n$ " + " ".join(str(c) for c in cmd) + "\n")
    log.flush()
    proc = subprocess.run(
        [str(c) for c in cmd],
        env=_env(runtime),
        stdout=log,
        stderr=subprocess.STDOUT,
        creationflags=_NO_WINDOW,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"command failed ({proc.returncode}): {cmd[0]} ...")


def _detect_cuda_version() -> str | None:
    """Probe nvidia-smi without flashing a console; None if no usable GPU."""
    try:
        proc = subprocess.run(
            ["nvidia-smi"],
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=_NO_WINDOW,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None
    if proc.returncode != 0:
        return None
    match = re.search(r"CUDA Version:\s*(\d+\.\d+)", proc.stdout)
    return match.group(1) if match else None


def run_setup(runtime: Path, wheel: Path, status) -> None:
    """Provision the env + torch + app wheel. Raises on failure."""
    runtime.mkdir(parents=True, exist_ok=True)
    with open(runtime / "setup.log", "w", encoding="utf-8") as log:
        uv = _uv_exe()
        venv_py = _venv_python(runtime)

        status("Creating Python environment...")
        _run([uv, "venv", runtime / "venv", "--python", _PYTHON_VERSION], runtime, log)

        status("Detecting GPU...")
        cuda_version = _detect_cuda_version()
        index = cuda_install.get_pytorch_index(cuda_version)
        log.write(f"CUDA: {cuda_version or 'none'} -> PyTorch index {index}\n")

        # Install GPU torch first so the wheel step doesn't pull CPU torch then swap.
        status("Downloading PyTorch (this can take several minutes)...")
        _run(
            [uv, "pip", "install", "--python", venv_py, "--upgrade",
             "torch", "torchvision", "--index-url", index],
            runtime, log,
        )

        status("Installing HostileScanR...")
        _run([uv, "pip", "install", "--python", venv_py, wheel], runtime, log)

        _marker(runtime).write_text(json.dumps({"wheel": wheel.name}), encoding="utf-8")
        status("Done.")


def launch_app(runtime: Path) -> None:
    subprocess.Popen(
        [str(_venv_pythonw(runtime)), "-m", "hostile_scanner"],
        creationflags=_NO_WINDOW,
    )


# ===== first-run UI =====
def _run_setup_with_ui(runtime: Path, wheel: Path) -> bool:
    root = tk.Tk()
    root.title("HostileScanR - First-time setup")
    root.resizable(False, False)

    frame = ttk.Frame(root, padding=20)
    frame.grid()
    ttk.Label(
        frame,
        text=(
            "Setting up HostileScanR (first run).\n"
            "This downloads approximately 7.5 GB of dependencies and can take a while."
        ),
        justify="left",
    ).grid(row=0, column=0, sticky="w", pady=(0, 12))

    status_var = tk.StringVar(value="Starting...")
    ttk.Label(frame, textvariable=status_var).grid(row=1, column=0, sticky="w")
    bar = ttk.Progressbar(frame, mode="determinate", maximum=100, length=380)
    bar.grid(row=2, column=0, pady=(8, 0))
    size_var = tk.StringVar(value="")
    ttk.Label(frame, textvariable=size_var).grid(row=3, column=0, sticky="e")

    result: dict = {"ok": False, "error": None}
    done = threading.Event()

    def status(text: str) -> None:
        root.after(0, status_var.set, text)

    def poll_size() -> None:
        # Progress = installed bytes vs the nominal full-install size. The dir
        # is rescanned each tick; the walk itself throttles the poll rate.
        target_gb = _TARGET_INSTALL_BYTES / 1024**3
        while not done.wait(1.0):
            size = _dir_size(runtime)
            pct = min(size / _TARGET_INSTALL_BYTES * 100, 99.0)
            text = f"{size / 1024**3:.1f} of ~{target_gb:.1f} GB"
            try:
                root.after(
                    0, lambda p=pct, t=text: (bar.configure(value=p), size_var.set(t))
                )
            except RuntimeError:  # window already destroyed
                return

    def worker() -> None:
        try:
            run_setup(runtime, wheel, status)
            result["ok"] = True
        except Exception as exc:  # noqa: BLE001 - report any failure to the user
            result["error"] = f"{exc}\n\n{traceback.format_exc()}"
        finally:
            done.set()
            root.after(0, root.destroy)

    threading.Thread(target=worker, daemon=True).start()
    threading.Thread(target=poll_size, daemon=True).start()
    root.mainloop()

    if not result["ok"]:
        messagebox.showerror(
            "HostileScanR setup failed",
            f"{result['error'] or 'Unknown error.'}\n\nLog: {runtime / 'setup.log'}",
        )
    return bool(result["ok"])


def _fatal(message: str) -> None:
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror("HostileScanR", message)
    root.destroy()


def main() -> int:
    runtime = runtime_dir()
    try:
        wheel = _payload_wheel()
    except FileNotFoundError as exc:
        _fatal(str(exc))
        return 1

    if needs_setup(runtime, wheel):
        if not _run_setup_with_ui(runtime, wheel):
            return 1

    launch_app(runtime)
    return 0


if __name__ == "__main__":
    sys.exit(main())
