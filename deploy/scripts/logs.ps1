param([string]$Service = "")
$ErrorActionPreference = "Stop"
$RootDir = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $RootDir
if ($Service) {
    docker compose --profile cpu --profile gpu logs -f --tail=200 $Service
} else {
    docker compose --profile cpu --profile gpu logs -f --tail=200
}
