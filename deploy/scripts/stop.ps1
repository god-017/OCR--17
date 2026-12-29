$ErrorActionPreference = "Stop"
$RootDir = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $RootDir
Write-Host "Stopping OpenNotebook AI Production Stack cleanly (preserving volumes)..." -ForegroundColor Yellow
docker compose --profile cpu --profile gpu stop
