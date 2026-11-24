$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location -LiteralPath $Root
& (Join-Path $Root ".venv\Scripts\python.exe") -m scripts.serve_frontend
exit $LASTEXITCODE
