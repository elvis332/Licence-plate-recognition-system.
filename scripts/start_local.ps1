# Start local, standalone Sander Facility Engineering LPR on a Windows developer PC.
# No login in the localhost pilot; NEVER bind passwordless services to factory LAN.
$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location -LiteralPath $ProjectRoot
Write-Host "[Sander LPR] Project: $ProjectRoot" -ForegroundColor Cyan

$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    Write-Host "[Sander LPR] Creating Python environment..."
    python -m venv .venv
}
if (-not (Test-Path $Python)) { throw "Python virtual environment could not be created. Check Python 3.13 installation." }
& $Python -m pip install -r requirements-ocr.txt
if ($LASTEXITCODE -ne 0) { throw "Backend package installation failed." }
if (-not (Test-Path (Join-Path $ProjectRoot ".env"))) {
    Copy-Item .env.example .env
}
& (Join-Path $PSScriptRoot "sync_branding.ps1")

if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    throw "Node.js/npm is needed on the developer PC to build the React interface. It is NOT needed on the production server."
}
Push-Location (Join-Path $ProjectRoot "frontend")
try {
    if (Test-Path package-lock.json) { npm ci } else { npm install }
    if ($LASTEXITCODE -ne 0) { throw "Frontend package installation failed." }
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "Frontend build failed." }
} finally { Pop-Location }

Write-Host "[Sander LPR] API: http://127.0.0.1:8000" -ForegroundColor Green
Write-Host "[Sander LPR] Dashboard: http://127.0.0.1:5173" -ForegroundColor Green
$ApiProcess = Start-Process -FilePath $Python -ArgumentList @(
    "-m", "uvicorn", "backend.app.api.main:app", "--host", "127.0.0.1", "--port", "8000"
) -PassThru -NoNewWindow
try {
    & $Python -m scripts.serve_frontend
} finally {
    if ($ApiProcess -and -not $ApiProcess.HasExited) {
        Stop-Process -Id $ApiProcess.Id -ErrorAction SilentlyContinue
    }
}
