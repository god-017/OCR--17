$ErrorActionPreference = "Stop"
$RootDir = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $RootDir

Write-Host "=== Single Container Status ===" -ForegroundColor Cyan
docker compose --profile cpu --profile gpu ps

$Container = docker ps --filter "name=opennotebook-ai" --format "{{.Names}}" | Select-Object -First 1
if (-not $Container) { throw "Container 'opennotebook-ai' is not running." }

Write-Host "`n=== Liveness (/api/health) ===" -ForegroundColor Cyan
docker exec $Container curl -fsS http://127.0.0.1:8765/api/health
Write-Host "`n=== Readiness (/api/ready) ===" -ForegroundColor Cyan
docker exec $Container curl -fsS http://127.0.0.1:8765/api/ready
Write-Host ""
