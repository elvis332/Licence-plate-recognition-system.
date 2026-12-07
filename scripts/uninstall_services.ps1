#Requires -RunAsAdministrator
# Removes only LPR services. Preserves data, configuration, logs and EMS.
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
foreach ($Id in @("LPR-Frontend","LPR-API","LPR-Recognition")) {
    $Svc = Get-Service -Name $Id -ErrorAction SilentlyContinue
    if (!$Svc) { continue }
    $Exe = Join-Path $Root "services\$Id.exe"
    if (!(Test-Path -LiteralPath $Exe)) { throw "Missing LPR wrapper $Exe; ask IT to review." }
    if ($Svc.Status -ne "Stopped") {
        Stop-Service -Name $Id
        $Svc.WaitForStatus("Stopped",[TimeSpan]::FromSeconds(120))
    }
    & $Exe uninstall | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "$Id uninstall failed" }
}
