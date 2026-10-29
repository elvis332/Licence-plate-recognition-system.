param([string]$LogoSource)
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Destination = Join-Path $Root "frontend\public\sander-logo.png"
$Desktop = Split-Path -Parent $Root

$Candidates = @()
if ($LogoSource) { $Candidates += $LogoSource }
$Candidates += @(
    (Join-Path $Desktop "Sander\Sander-EMS\EMS_v0.11_Test\frontend\public\sander-logo.png"),
    (Join-Path $Desktop "Sander\Sander-EMS\frontend\public\sander-logo.png"),
    (Join-Path $Desktop "Sander\Sander-EMS\EMS_v0.11_Test\frontend\dist\sander-logo.png")
)
if (Test-Path -LiteralPath $Destination) {
    Write-Host "[Sander branding] Official logo already installed: $Destination" -ForegroundColor Green
    exit 0
}
foreach ($Candidate in $Candidates) {
    if ($Candidate -and (Test-Path -LiteralPath $Candidate -PathType Leaf)) {
        Copy-Item -LiteralPath $Candidate -Destination $Destination
        Write-Host "[Sander branding] Copied existing EMS logo into LPR frontend." -ForegroundColor Green
        Write-Host "  Source: $Candidate"
        exit 0
    }
}
Write-Warning "The original Sander logo was not found. No imitation logo will be used."
Write-Warning "Copy the IT-approved sander-logo.png to frontend\public\sander-logo.png or re-run with -LogoSource <path>."
Write-Warning "The UI will display the SANDER wordmark until the official file is available."
