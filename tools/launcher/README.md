# Launcher / standalone bundle

Packages HostileScanR as a zip that players extract and run via a single
`HostileScanR.exe`. Because a GPU PyTorch build is ~2.5 GB and machine-specific, it
is **not** bundled - a small launcher provisions a `uv`-managed Python env + the
right torch on first run (with a progress window tracking the ~7.5 GB install),
then launches the app.

## Build

From the repo root (with `uv` on PATH):

```
powershell -ExecutionPolicy Bypass -File tools/launcher/build_bundle.ps1
```

or if the "just" build tool is installed:

```
just build
```

This does the following:
1. `uv build --wheel` → `dist/<app>.whl`
2. builds `HostileScanR.exe` with PyInstaller (`uvx pyinstaller HostileScanR.spec`,
   one-file, windowed, app icon). The spec puts the repo root on `pathex` so the
   frozen launcher imports the repo-root `cuda_install.py` (its PyTorch-index map)
   in place
3. assembles `dist-bundle/HostileScanR/` and zips it to
   `dist-bundle/HostileScanR-<version>.zip`

## Bundle layout

```
HostileScanR/
  HostileScanR.exe     # launcher (with the radar icon)
  uv.exe               # bundled uv binary
  payload/
    hostilescanr-<version>-py3-none-any.whl
```

## Runtime behavior

- **First run**: a small progress window appears while the launcher creates a venv
  and installs a GPU-appropriate torch + the app under
  `%LOCALAPPDATA%\Bitforged\HostileScanR\runtime` (a setup log is written there),
  then launches the GUI. The app itself then downloads its models to
  `%LOCALAPPDATA%\Bitforged\HostileScanR`.
- **Later runs**: launch straight to the app. Dropping a newer bundle
  (different wheel) upgrades the app in place, keeping the existing torch install.
- **Reset**: delete `%LOCALAPPDATA%\Bitforged\HostileScanR\runtime` to re-provision.

## Notes

- The exe is unsigned, so Windows SmartScreen may show an "unknown publisher" prompt on
  first run (and some antivirus flags PyInstaller one-file exes). Code signing is a
  later step.
- First run requires network access (uv fetches Python + torch; the app downloads
  models).
