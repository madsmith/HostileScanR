# HostileScanR

A mining companion for Star Citizen. HostileScanR watches your screen while you
scan, reads the **RS signature** the game returns, and tells you what the deposit
likely contains - before you fly over to crack it.

![HostileScanR main window](docs/screenshots/screenshot_scanner.png)

It works by running a lightweight object-detection model over your game display
to find scan results, reading the RS number with a small digit-recognition model,
and matching it against known ore signatures. Everything runs locally on your
machine - nothing is sent anywhere.

## Install

1. Download the latest `HostileScanR-<version>.zip` from
   [Releases](https://github.com/madsmith/HostileScanR/releases).
2. Extract it anywhere you like.
3. Run `HostileScanR.exe`.

The **first run** sets itself up: it downloads Python, PyTorch, and the detection
models (several GB - a progress window keeps you posted). This happens once.
Every run after that starts straight into the app.

> **Notes**
> - Windows 10/11 only. An NVIDIA GPU is recommended (otherwise it falls back to CPU).
> - The exe is unsigned for now, so Windows SmartScreen may warn about an
>   "unknown publisher" on first launch - choose *More info → Run anyway*.
> - First run needs a network connection for the setup download.

## Quick start

1. Start Star Citizen and HostileScanR.
2. **File → Configure Displays...** - pick the **Capture Display** (the monitor
   the game runs on; you'll see a live preview) and the **Overlay Display**
   (where you want results shown).

   ![Configure Displays dialog](docs/screenshots/screenshot_configure.png)

3. **Scanner → Enable Scanning** - or just double-click the radar.
   (The first start takes a few seconds while the models load.)
4. In game, scan as usual. When the game shows a scan return, the overlay pops
   up its likely contents - e.g. `Riccite`, or `2x Quantanium, 1x Bexalite` for
   multi-rock returns.

   ![Scan result overlay in game](docs/screenshots/screenshot_scan_result.png)

That's it. Close the window and it keeps working from the system tray.

## Beyond the basics

- **Tray icon** - everything (enable scanning, displays, settings, exit) is also
  in the tray right-click menu; the app lives there when the window is closed.
  Use the tray's **Exit** to actually quit, or turn off *File → Preferences →
  Minimize to Tray on Close*.
- **Settings** (*File → Settings...*) - capture rate, detection confidence, and
  other tuning.
- **Log window** (*Help → Show Log*) - live application log with a level
  selector; the first place to look if something misbehaves.
- **Ambiguous signatures** - some RS values match more than one composition; the
  overlay shows the best prediction and lists alternates.
- **Updates** - models and signature rules refresh automatically at startup, and
  the app tells you when a newer HostileScanR release is available.

## Development

Tooling: [uv](https://docs.astral.sh/uv/) for env + dependencies,
[just](https://github.com/casey/just) (optional) for shortcuts.

```sh
uv sync                          # create .venv and install deps (CPU torch)
uv run python cuda_install.py    # optional: swap in a CUDA-matched torch build
uv run python cuda_test.py       # verify the GPU is usable

just run     # launch the app   (uv run hostile-scanner)
just test    # run the tests    (headless Qt)
just build   # build the standalone bundle -> dist-bundle/HostileScanR-<ver>.zip
```

Note: the CUDA torch build is installed outside the lockfile, so a later
`uv sync` can revert it to CPU - re-run `cuda_install.py` if that happens.

The distributable zip (launcher exe + bundled `uv` + app wheel) is documented in
[tools/launcher/README.md](tools/launcher/README.md). Resource artifacts (models,
analyzer rules, published app version) are managed with
[scripts/publish_resource.py](scripts/publish_resource.py) against the manifest
schema in [schemas/](schemas/).
