# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the HostileScanR launcher (one-file, windowed, app icon).

Built by tools/launcher/build_bundle.ps1. The repo root is on pathex so the frozen
launcher imports the single repo-root cuda_install.py (its PyTorch-index map) in
place - no copying needed.
"""

import os

_repo_root = os.path.join(SPECPATH, "..", "..")
_icon = os.path.join(_repo_root, "src", "hostile_scanner", "assets", "icon.ico")

a = Analysis(
    ["launcher.py"],
    pathex=[SPECPATH, _repo_root],
    binaries=[],
    datas=[],
    hiddenimports=["cuda_install"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="HostileScanR",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=_icon,
)
