<#
Build a release of the Genki Study desktop app:
  1. stamp the version into app\models.py
  2. run the automated tests (pytest + UI click test) - the build stops if any fail
  3. rebuild the onedir bundle into release\
  4. compile the Inno Setup installer
  5. compute the SHA-256 checksum (and update the web download page if -WebRoot exists)

Usage:
  .\scripts\build_release.ps1 -Version 1.3.1
  .\scripts\build_release.ps1 -Version 1.3.1 -WebRoot C:\path\to\pagelove -Iscc C:\path\to\ISCC.exe

Paths are relative to the project, so the script works from any folder or PC.
Python comes from .venv\ (create it with: python -m venv .venv, then
.venv\Scripts\python -m pip install --require-hashes -r requirements.lock
and .venv\Scripts\python -m pip install -r requirements-dev.txt).
#>
param(
    [Parameter(Mandatory = $true)][string]$Version,
    [string]$Iscc = "",
    [string]$WebRoot = "",
    [switch]$SkipTests
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if ($Version -notmatch '^\d+\.\d+\.\d+$') { throw "Version must look like 1.3.1" }

$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "No .venv found at $py - see the usage notes at the top of this script." }

if (-not $Iscc) {
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"),
        (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe")
    )
    $Iscc = $candidates | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
}
if (-not $Iscc -or -not (Test-Path $Iscc)) { throw "Inno Setup ISCC.exe not found - pass -Iscc <path>." }

function Invoke-Native([string]$label, [scriptblock]$cmd) {
    # Native tools write progress to stderr; don't let that abort the script.
    $eap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & $cmd 2>&1 | ForEach-Object { Write-Host $_ }
    $code = $LASTEXITCODE
    $ErrorActionPreference = $eap
    if ($code -ne 0) { throw "$label failed (exit $code)" }
}

Write-Host "=== 1/5 stamp version $Version into models.py ==="
$mp = Join-Path $root "app\models.py"
$text = [IO.File]::ReadAllText($mp, [Text.Encoding]::UTF8)
$text = $text -replace 'VERSION = "[^"]*"', "VERSION = `"$Version`""
[IO.File]::WriteAllText($mp, $text, (New-Object Text.UTF8Encoding($false)))   # no BOM

Write-Host "=== 2/5 automated tests ==="
if ($SkipTests) {
    Write-Host "SKIPPED (-SkipTests) - do not publish a build made this way"
} else {
    Invoke-Native "pytest" { & $py -m pytest -q tests }
    Invoke-Native "UI click test" { & $py scripts\ui_click_test.py }
}

Write-Host "=== 3/5 rebuild onedir bundle ==="
$release = Join-Path $root "release"
Remove-Item $release -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Path $release | Out-Null
Invoke-Native "PyInstaller" {
    & $py -m PyInstaller --noconfirm --clean --onedir --windowed --name "Genki Study" `
        --icon (Join-Path $root "assets\genki.ico") --collect-all comtypes `
        --distpath $release `
        --workpath (Join-Path $root "build") `
        --specpath (Join-Path $root "build") `
        app\main.py
}
$bundle = Join-Path $release "Genki Study"
New-Item -ItemType Directory -Force -Path (Join-Path $bundle "data") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $bundle "assets") | Out-Null
Copy-Item (Join-Path $root "data\genki-data.json") (Join-Path $bundle "data\genki-data.json") -Force
Copy-Item (Join-Path $root "assets\genki.ico") (Join-Path $bundle "assets\genki.ico") -Force

Write-Host "=== 4/5 compile installer ==="
Invoke-Native "Inno Setup" { & $Iscc "/DMyAppVersion=$Version" (Join-Path $root "installer\genki_study.iss") }
$setup = Join-Path $release "Genki-Study-Setup-v$Version.exe"
if (-not (Test-Path $setup)) { throw "Installer not found at $setup" }

Write-Host "=== 5/5 checksum ==="
$hash = (Get-FileHash $setup -Algorithm SHA256).Hash.ToLower()
$sizeMB = [math]::Round((Get-Item $setup).Length / 1MB, 1)
"Genki-Study-Setup-v$Version.exe`tSHA256: $hash`t$sizeMB MB" |
    Out-File (Join-Path $release "checksums.txt") -Encoding ascii

if ($WebRoot) {
    $dl = Join-Path $WebRoot "download.html"
    if (-not (Test-Path $dl)) { throw "-WebRoot given but $dl does not exist" }
    $html = [IO.File]::ReadAllText($dl, [Text.Encoding]::UTF8)
    $assetUrl = "https://github.com/toasterdude18-max/genki-study-desktop/releases/download/v$Version/Genki-Study-Setup-v$Version.exe"
    $notesUrl = "https://github.com/toasterdude18-max/genki-study-desktop/releases/tag/v$Version"
    $html = $html -replace 'id="dl-version">[^<]*<', "id=`"dl-version`">$Version<"
    $html = $html -replace 'id="dl-version2">[^<]*<', "id=`"dl-version2`">$Version<"
    $html = $html -replace 'id="dl-hash">[^<]*<', "id=`"dl-hash`">$hash<"
    $html = $html -replace 'id="dl-size">[^<]*<', "id=`"dl-size`">$sizeMB MB<"
    $html = $html -replace 'id="dl-main" href="[^"]*"', "id=`"dl-main`" href=`"$assetUrl`""
    $html = $html -replace 'id="dl-notes" href="[^"]*"', "id=`"dl-notes`" href=`"$notesUrl`""
    [IO.File]::WriteAllText($dl, $html, (New-Object Text.UTF8Encoding($false)))
    Write-Host "updated $dl"
} else {
    Write-Host "(web download page not updated - pass -WebRoot to do that)"
}

Write-Host ""
Write-Host "RELEASE READY: $setup"
Write-Host "SHA256: $hash"
Write-Host "Next: gh release create v$Version `"$setup`" `"$(Join-Path $release 'checksums.txt')`" --notes `"SHA-256: $hash`""
