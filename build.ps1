# Builds the app (dist\GheedsGear) and its installer (dist\GheedsGear-Setup-<version>.exe).
# GitHub does this automatically for each release (see .github\workflows\build.yml); this is
# for building on your own PC. Needs Python 3.12, and Inno Setup 6 for the installer.
# The screen reader file (screen-reader\SAAPI64.dll) must already be built (see build.yml).
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$version = (python -c "import version; print(version.VERSION)").Trim()
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --noconfirm --clean --windowed --name GheedsGear `
    --icon assets\gheeds-gear.ico `
    --add-data "icons;icons" `
    --add-data "assets\gheeds-gear.ico;assets" `
    --add-data "assets\slot-icons.png;assets" `
    --add-data "assets\paragon-icons.png;assets" `
    --add-data "assets\gheed.png;assets" `
    --add-data "dance_of_knives_starter.json;." `
    --add-data "example_build.json;." `
    --add-data "browser_button.js;." `
    --add-data "config.json;." `
    --add-data "screen-reader\install-dll.ps1;screen-reader" `
    --add-data "screen-reader\SAAPI64.dll;screen-reader" `
    gear_live.py
& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" "/DAppVersion=$version" installer\gheeds-gear.iss
Write-Host "Built dist\GheedsGear-Setup-$version.exe"
