#Requires -RunAsAdministrator
# Valen-style WinSW installation. Separate LPR services, never touch EMS.
param([Parameter(Mandatory=$true)][string]$WinSW,[switch]$Start,[switch]$BenchOnly,[switch]$SqlIntegrationReview)
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location -LiteralPath $Root
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (!(Test-Path -LiteralPath $Python)) { throw "Install dependencies first." }
# Production stays blocked; explicit switch for isolated loopback bench services.
if ($BenchOnly -and $SqlIntegrationReview) { throw "Select one integration mode." }
if ($SqlIntegrationReview) {
    $Check = & $Python -m scripts.check_deployment --integration-review
} elseif ($BenchOnly) {
    $Check = & $Python -m scripts.check_deployment --bench-services
} else {
    $Check = & $Python -m scripts.check_deployment --server
}
if ($LASTEXITCODE -ne 0) { throw "Deployment preflight failed: $Check" }
$Settings = $Check | ConvertFrom-Json
$WinSW = (Resolve-Path -LiteralPath $WinSW).Path
$RecognitionArgs = if ($SqlIntegrationReview) { "-m scripts.start_sql_recognition" } else { "-m scripts.start_recognition" }
$ApiArgs = if ($SqlIntegrationReview) { "-m scripts.start_sql_api" } else { "-m scripts.start_api" }
$Defs = @(
    @{ Id="LPR-Recognition"; Args=$RecognitionArgs; Port=$Settings.recognition_port },
    @{ Id="LPR-API"; Args=$ApiArgs; Port=$Settings.api_port },
    @{ Id="LPR-Frontend"; Args="-m scripts.serve_frontend"; Port=$Settings.web_port }
)
# Do not overwrite any installed services or stop another process.
foreach ($Def in $Defs) {
    if (Get-Service -Name $Def.Id -ErrorAction SilentlyContinue) { throw "$($Def.Id) exists. Review/uninstall LPR services before reinstallation." }
    if (Get-NetTCPConnection -LocalPort $Def.Port -State Listen -ErrorAction SilentlyContinue) { throw "Port $($Def.Port) is occupied. Resolve with IT; no process was stopped." }
}
$Dir = Join-Path $Root "services"
$Logs = Join-Path $Root "logs\services"
New-Item -ItemType Directory -Force -Path $Dir,$Logs | Out-Null
function Escape-Xml([string]$Value) { [System.Security.SecurityElement]::Escape($Value) }
# IT must grant LocalService read/execute access to the project, read access to
# .env, and modify access to LPR-only database, model cache and logs directories.
# This script deliberately does not change ACLs, firewall or proxy settings.
$Installed = @()
try {
    foreach ($Def in $Defs) {
        $Id = $Def.Id
        $Exe = Join-Path $Dir "$Id.exe"
        $Xml = Join-Path $Dir "$Id.xml"
        Copy-Item -LiteralPath $WinSW -Destination $Exe -Force
        @"
<service>
  <id>$Id</id>
  <name>$Id - Sander Parking Access</name>
  <description>Independent observation-only LPR service</description>
  <executable>$(Escape-Xml $Python)</executable>
  <arguments>$(Escape-Xml $Def.Args)</arguments>
  <workingdirectory>$(Escape-Xml $Root)</workingdirectory>
  <serviceaccount>
    <domain>NT AUTHORITY</domain>
    <user>LocalService</user>
  </serviceaccount>
  <startmode>Automatic</startmode>
  <delayedAutoStart>true</delayedAutoStart>
  <onfailure action="restart" delay="10 sec"/>
  <resetfailure>1 hour</resetfailure>
  <stoptimeout>90 sec</stoptimeout>
  <logpath>$(Escape-Xml $Logs)</logpath>
  <log mode="roll-by-size"><sizeThreshold>10240</sizeThreshold><keepFiles>5</keepFiles></log>
</service>
"@ | Set-Content -LiteralPath $Xml -Encoding UTF8
        & $Exe install | Out-Host
        if ($LASTEXITCODE -ne 0) { throw "$Id install failed" }
        $Installed += $Id
        if (!(Get-Service -Name $Id -ErrorAction SilentlyContinue)) { throw "$Id not registered" }
        & sc.exe failureflag $Id 1 | Out-Host
        if ($LASTEXITCODE -ne 0) { throw "$Id failure recovery configuration failed" }
    }
    if ($Start) {
        foreach ($Def in $Defs) { Start-Service -Name $Def.Id }
    }
} catch {
    # Roll back only services created by this invocation.
    foreach ($Id in $Installed) {
        Stop-Service -Name $Id -ErrorAction SilentlyContinue
        & (Join-Path $Dir "$Id.exe") uninstall | Out-Host
    }
    throw
}
Write-Host "LPR observation-only review services registered. Verify EMS adapter, ACLs, proxy, camera access and recovery. Automatic gate control remains disabled."
