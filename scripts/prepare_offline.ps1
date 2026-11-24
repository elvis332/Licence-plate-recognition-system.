# Build on a connected Windows x64 Python 3.13 developer PC.
# Does not copy .venv, .env, databases, credentials, logs, or EMS source.
param([string]$EmsZip="")
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location -LiteralPath $Root
& python -c "import sys,struct; assert sys.version_info[:2]==(3,13) and struct.calcsize('P')==8 and sys.platform=='win32'"
if ($LASTEXITCODE -ne 0) { throw "Windows x64 Python 3.13 required." }
$BuildVenv = Join-Path $Root "_offline\build-venv"
if (Test-Path $BuildVenv) { throw "Existing build-venv found. Review and remove that disposable environment before building a fresh lock." }
& python -m venv $BuildVenv
if ($LASTEXITCODE -ne 0) { throw "Build environment failed" }
$Py = Join-Path $BuildVenv "Scripts\python.exe"
& $Py -m pip install -r requirements-ocr.txt
if ($LASTEXITCODE -ne 0) { throw "Dependencies failed" }
$Lock = Join-Path $Root "_offline\requirements-verified.txt"
& $Py -m pip freeze | Set-Content -Encoding ASCII $Lock
if ($LASTEXITCODE -ne 0) { throw "Dependency freeze failed" }
$Wheels = Join-Path $Root "_offline\wheels"
New-Item -ItemType Directory -Force $Wheels | Out-Null
& $Py -m pip download --only-binary=:all: -r $Lock -d $Wheels
if ($LASTEXITCODE -ne 0) { throw "Wheel download failed" }
if ($EmsZip) {
    & $Py -m scripts.import_branding $EmsZip
    if ($LASTEXITCODE -ne 0) { throw "Logo import failed" }
}
if (!(Test-Path "frontend\public\sander-logo.png")) { throw "Import approved Sander logo before building release" }
Push-Location (Join-Path $Root "frontend")
try {
    if (Test-Path "package-lock.json") { npm ci } else { npm install }
    if ($LASTEXITCODE -ne 0) { throw "Frontend install failed" }
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "Frontend build failed" }
} finally { Pop-Location }
Write-Host "Build and wheel preparation completed. OCR model initialization must still be tested offline."
Write-Host "Use handover guide to copy only approved source, dist, wheels, and lock to the target."
