# install-dll.ps1 - puts the screen reader file (SAAPI64.dll) in the Diablo IV folder.
#
# Run by the Gheed's Gear installer (and the app's Setup > Install or repair) with
# administrator rights, because the Diablo IV folder usually needs them.
#
# Diablo IV only loads the file if it is signed, so this:
#   1. makes a local, self-signed code-signing certificate (once; reused after). It lives in
#      your own certificate store, is trusted by nobody else, and claims to be nobody else.
#   2. signs a copy of the file with it
#   3. copies the signed file into the Diablo IV folder
# Nothing is downloaded. Keep this file plain ASCII: Windows PowerShell 5.1 misreads others.
#
#   -D4Path   the Diablo IV folder (found automatically if left out)
#   -DllPath  the unsigned SAAPI64.dll to install
#   -Result   optional file to write OK or an error message to, for the installer
#   -Remove   take the file out of the Diablo IV folder instead

param(
    [string]$D4Path,
    [string]$DllPath = (Join-Path $PSScriptRoot "SAAPI64.dll"),
    [string]$Result,
    [switch]$Remove
)

$ErrorActionPreference = "Stop"

function Write-Result([string]$text) {
    if ($Result) { Set-Content -Path $Result -Value $text -Encoding ASCII }
    Write-Host $text
}

function Find-D4Path {
    $keys = @(
        "HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Diablo IV",
        "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Diablo IV"
    )
    foreach ($k in $keys) {
        $item = Get-ItemProperty -Path $k -ErrorAction SilentlyContinue
        if ($item -and $item.InstallLocation -and (Test-Path $item.InstallLocation)) {
            return $item.InstallLocation
        }
    }
    $candidates = @(
        "C:\Program Files (x86)\Diablo IV",
        "C:\Program Files\Diablo IV",
        "C:\Program Files (x86)\Steam\steamapps\common\Diablo IV",
        "C:\Program Files\Steam\steamapps\common\Diablo IV"
    )
    foreach ($c in $candidates) {
        if (Test-Path (Join-Path $c "Diablo IV.exe")) { return $c }
    }
    return $null
}

try {
    if (-not $D4Path) { $D4Path = Find-D4Path }
    if (-not $D4Path -or -not (Test-Path $D4Path)) {
        throw "Couldn't find the Diablo IV folder. Choose it in the installer or in Setup."
    }
    $dest = Join-Path $D4Path "SAAPI64.dll"

    if ($Remove) {
        if (Test-Path $dest) { Remove-Item -Path $dest -Force }
        Write-Result "OK"
        exit 0
    }

    if (-not (Test-Path $DllPath)) { throw "SAAPI64.dll not found at $DllPath" }

    $subject = "CN=Gheeds Gear Local Signing"
    $cert = Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert |
        Where-Object { $_.Subject -eq $subject } | Select-Object -First 1
    if (-not $cert) {
        $cert = New-SelfSignedCertificate -Type CodeSigningCert -Subject $subject `
            -CertStoreLocation "Cert:\CurrentUser\My" -KeyUsage DigitalSignature `
            -NotAfter (Get-Date).AddYears(10)
    }

    # Sign a copy, so the file that came with the app stays as it was.
    $temp = Join-Path $env:TEMP ("SAAPI64-" + [guid]::NewGuid().ToString() + ".dll")
    Copy-Item -Path $DllPath -Destination $temp -Force
    $sig = Set-AuthenticodeSignature -FilePath $temp -Certificate $cert
    # A self-signed certificate gives "UnknownError" (no trusted root): the signature is still there.
    if (-not $sig.SignerCertificate) { throw ("Signing failed: " + $sig.StatusMessage) }

    Copy-Item -Path $temp -Destination $dest -Force
    Remove-Item -Path $temp -Force -ErrorAction SilentlyContinue
    Write-Result "OK"
}
catch {
    Write-Result ("ERROR: " + $_.Exception.Message)
    exit 1
}
