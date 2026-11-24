# Install on the target Windows x64 Python 3.13 machine without internet.
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location -LiteralPath $Root
$Lock = Join-Path $PSScriptRoot "requirements-verified.txt"
$Wheels = Join-Path $PSScriptRoot "wheels"
if (!(Test-Path $Lock) -or !(Test-Path $Wheels)) { throw "Prepare the offline wheel bundle first" }
if (!(Test-Path "frontend\dist\index.html")) { throw "Compiled frontend missing" }
& python -c "import sys,struct; assert sys.version_info[:2]==(3,13) and struct.calcsize('P')==8 and sys.platform=='win32'"
if ($LASTEXITCODE -ne 0) { throw "Windows x64 Python 3.13 required" }
if (!(Test-Path ".venv\Scripts\python.exe")) {
    & python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Virtual environment failed" }
}
$Py = Join-Path $Root ".venv\Scripts\python.exe"
& $Py -m pip install --no-index --find-links $Wheels -r $Lock
if ($LASTEXITCODE -ne 0) { throw "Offline dependency install failed" }
& $Py -c "import cv2, rapidocr, onnxruntime, fastapi, openpyxl; print('Imports OK')"
if ($LASTEXITCODE -ne 0) { throw "Dependency verification failed" }
if (!(Test-Path ".env")) { Copy-Item ".env.example" ".env" }
Write-Host "Dependencies installed. Configure IT-approved .env and verify OCR inference offline before installing services."
