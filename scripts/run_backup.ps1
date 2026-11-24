# Run under an IT-approved account with access to the isolated LPR database.
# Intended for Task Scheduler; this script never registers a task or deletes old backups.
param([Parameter(Mandatory=$true)][string]$BackupDirectory)
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location -LiteralPath $Root
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (!(Test-Path -LiteralPath $Python)) { throw "Missing LPR Python environment" }
if (!(Test-Path -LiteralPath $BackupDirectory -PathType Container)) { throw "IT must provision a restricted backup directory first" }
$Destination = Join-Path $BackupDirectory ("lpr-{0}.sqlite3" -f (Get-Date -Format "yyyyMMdd-HHmmss"))
& $Python -m scripts.backup_database --output $Destination
if ($LASTEXITCODE -ne 0) { throw "LPR backup failed" }
& $Python -m scripts.verify_backup $Destination
if ($LASTEXITCODE -ne 0) { throw "LPR isolated recovery check failed" }
Write-Host "LPR backup and isolated recovery check completed."
