<#
.SYNOPSIS
    Safe Upgrade for Single Container (Online Backup -> Image Rebuild -> Recreate with Volumes Kept)
#>
param([switch]$UseGpu)
$ErrorActionPreference = "Stop"
$RootDir = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $RootDir

Write-Host "[*] Creating pre-update backup..." -ForegroundColor Cyan
& (Join-Path $PSScriptRoot "backup.ps1")

$ProfileArgs = if ($UseGpu) { @("--profile", "gpu") } else { @("--profile", "cpu") }
Write-Host "[*] Rebuilding single-container image..." -ForegroundColor Cyan
docker compose @ProfileArgs build

Write-Host "[*] Recreating single container (preserving ./data volumes)..." -ForegroundColor Cyan
docker compose @ProfileArgs up -d --force-recreate
Start-Sleep -Seconds 5
& (Join-Path $PSScriptRoot "health-check.ps1")
