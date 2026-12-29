<#
.SYNOPSIS
    OpenNotebook AI — Single-Container Production Installation Script
#>
[CmdletBinding()]
param(
    [switch]$UseGpu
)

$ErrorActionPreference = "Stop"
$RootDir = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $RootDir

Write-Host "=== OpenNotebook AI Single-Container Production Installation ===" -ForegroundColor Cyan

docker version | Out-Null
docker compose version | Out-Null

# 1. Create .env from template if absent
$EnvFile = Join-Path $RootDir ".env"
$EnvTemplate = Join-Path $RootDir ".env.example"
if (-not (Test-Path $EnvFile)) {
    Copy-Item $EnvTemplate $EnvFile
    $bytes = New-Object byte[] 32
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $hexSecret = -join ($bytes | ForEach-Object { $_.ToString("x2") })
    (Get-Content $EnvFile) -replace "REPLACE_WITH_RANDOM_64_CHAR_HEX_SECRET_BEFORE_START", $hexSecret | Set-Content $EnvFile
    Write-Host "[!] Created .env with generated OPENNOTEBOOK_SECRET_KEY." -ForegroundColor Yellow
    Write-Host "    Edit $EnvFile to set OPENNOTEBOOK_ADMIN_PASSWORD and CORS_ORIGINS!" -ForegroundColor Yellow
}

# 2. Ensure TLS certs exist (self-signed bootstrap only if missing)
$SslDir = Join-Path $RootDir "deploy\nginx\ssl"
$CrtPath = Join-Path $SslDir "server.crt"
$KeyPath = Join-Path $SslDir "server.key"
if (-not (Test-Path $CrtPath) -or -not (Test-Path $KeyPath)) {
    Write-Host "[*] Generating internal self-signed bootstrap certificate..." -ForegroundColor Yellow
    if (Get-Command openssl -ErrorAction SilentlyContinue) {
        openssl req -x509 -nodes -days 365 -newkey rsa:2048 `
            -keyout $KeyPath -out $CrtPath `
            -subj "/C=IN/O=CompanyInternal/CN=localhost" | Out-Null
    }
}

# 3. Build single container & launch (entrypoint handles Ollama models + OCR warm-up cleanly)
$ProfileFlag = if ($UseGpu) { @("--profile", "gpu") } else { @("--profile", "cpu") }
Write-Host "[*] Building single all-in-one container image (opennotebook-ai-allinone:1.0.0)..." -ForegroundColor Cyan
docker compose @ProfileFlag build

Write-Host "[*] Starting single OpenNotebook AI container..." -ForegroundColor Cyan
docker compose @ProfileFlag up -d

Write-Host "[+] Single container started cleanly. First boot pulls llama3.2:3b, all-minilm, and PaddleOCR weights into ./data/models/." -ForegroundColor Green
Write-Host "    Check status with: .\deploy\scripts\health-check.ps1" -ForegroundColor Cyan
