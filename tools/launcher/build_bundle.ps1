<#
Build the distributable HostileScanR bundle: the app wheel + a PyInstaller launcher
exe + the uv binary, assembled into a folder and zipped.

    powershell -ExecutionPolicy Bypass -File tools/launcher/build_bundle.ps1

Output: dist-bundle/HostileScanR/ (the folder players extract) and
        dist-bundle/HostileScanR-<version>.zip
#>
param(
    [string]$OutDir = "dist-bundle"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$LauncherDir = $PSScriptRoot
$BundleName = "HostileScanR"

Push-Location $RepoRoot
try {
    Write-Host "==> Building app wheel (uv build)..."
    uv build --wheel
    if ($LASTEXITCODE -ne 0) { throw "uv build failed" }

    $Wheel = Get-ChildItem (Join-Path $RepoRoot "dist") -Filter *.whl |
        Sort-Object LastWriteTime | Select-Object -Last 1
    if (-not $Wheel) { throw "No wheel produced in dist/" }
    Write-Host "    wheel: $($Wheel.Name)"

    Write-Host "==> Locating uv.exe..."
    $UvExe = (Get-Command uv -ErrorAction Stop).Source
    Write-Host "    uv: $UvExe"

    Write-Host "==> Building launcher exe (PyInstaller)..."
    # The spec puts the repo root on pathex, so PyInstaller imports the repo-root
    # cuda_install.py in place (no copy needed).
    $Work = Join-Path $RepoRoot "build\launcher"
    $PyiDist = Join-Path $RepoRoot "build\launcher-dist"
    Push-Location $LauncherDir
    try {
        uvx pyinstaller --noconfirm --clean --distpath $PyiDist --workpath $Work HostileScanR.spec
        if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }
    }
    finally {
        Pop-Location
    }

    $Exe = Join-Path $PyiDist "$BundleName.exe"
    if (-not (Test-Path $Exe)) { throw "Launcher exe not found: $Exe" }

    Write-Host "==> Assembling bundle..."
    $OutRoot = Join-Path $RepoRoot $OutDir
    $BundleDir = Join-Path $OutRoot $BundleName
    if (Test-Path $BundleDir) { Remove-Item $BundleDir -Recurse -Force }
    New-Item -ItemType Directory -Force -Path (Join-Path $BundleDir "payload") | Out-Null

    Copy-Item $Exe $BundleDir
    Copy-Item $UvExe (Join-Path $BundleDir "uv.exe")
    Copy-Item $Wheel.FullName (Join-Path $BundleDir "payload")

    Write-Host "==> Zipping..."
    $Version = ($Wheel.BaseName -split "-")[1]
    $Zip = Join-Path $OutRoot "$BundleName-$Version.zip"
    if (Test-Path $Zip) { Remove-Item $Zip -Force }
    Compress-Archive -Path $BundleDir -DestinationPath $Zip

    Write-Host ""
    Write-Host "Bundle: $BundleDir"
    Write-Host "Zip:    $Zip"
}
finally {
    Pop-Location
}
