param([switch]$UseGpu)
$ErrorActionPreference = "Stop"
$RootDir = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $RootDir
$ProfileArgs = if ($UseGpu) { @("--profile", "gpu") } else { @("--profile", "cpu") }
Write-Host "Starting OpenNotebook AI Production Stack..." -ForegroundColor Cyan
docker compose @ProfileArgs up -d
docker compose @ProfileArgs ps
