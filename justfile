# HostileScanR task runner. `just` (no args) runs the app.

set windows-shell := ["powershell.exe", "-NoLogo", "-NoProfile", "-Command"]

# Launch the app in dev mode (default)
run:
    uv run --no-sync hostile-scanner

# Build the standalone bundle -> dist-bundle/HostileScanR-<ver>.zip
build:
    powershell -ExecutionPolicy Bypass -File tools/launcher/build_bundle.ps1

# Run the test suite (headless Qt)
test:
    $env:QT_QPA_PLATFORM = 'offscreen'; uv run --no-sync pytest -q
