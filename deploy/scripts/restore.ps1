param(
    [Parameter(Mandatory = $true)]
    [string]$BackupZipPath
)
$ErrorActionPreference = "Stop"
if (-not (Test-Path $BackupZipPath)) { throw "Backup file not found: $BackupZipPath" }

$RootDir = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $RootDir

$ShaFile = "$BackupZipPath.sha256"
if (Test-Path $ShaFile) {
    $Expected = ((Get-Content $ShaFile) -split "\s+")[0].Trim()
    $Actual = (Get-FileHash $BackupZipPath -Algorithm SHA256).Hash
    if ($Expected -ne $Actual) { throw "Checksum mismatch! Expected $Expected, got $Actual" }
    Write-Host "[+] Backup SHA-256 checksum verified." -ForegroundColor Green
}

Write-Host "[*] Stopping single container cleanly before restore..." -ForegroundColor Yellow
docker compose --profile cpu --profile gpu stop

$TempExtract = Join-Path $RootDir "data\backups\restore_stage_$(Get-Date -Format 'yyyyMMdd_HHmmss')"
Expand-Archive -Path $BackupZipPath -DestinationPath $TempExtract -Force

$RestoredDb = Join-Path $TempExtract "opennotebook.db"
if (Test-Path $RestoredDb) {
    $PyExe = Get-Command python -ErrorAction SilentlyContinue
    if ($PyExe) {
        python -c "import sqlite3; c=sqlite3.connect(r'$RestoredDb'); r=c.execute('PRAGMA integrity_check').fetchone()[0]; c.close(); assert r=='ok', f'Corrupt DB: {r}'"
    }
    Remove-Item (Join-Path $RootDir "data\database\opennotebook.db*") -Force -ErrorAction SilentlyContinue
    Copy-Item $RestoredDb (Join-Path $RootDir "data\database\opennotebook.db") -Force
}

if (Test-Path (Join-Path $TempExtract "documents")) {
    Copy-Item (Join-Path $TempExtract "documents\*") (Join-Path $RootDir "data\documents") -Recurse -Force -ErrorAction SilentlyContinue
}
if (Test-Path (Join-Path $TempExtract "thumbnails")) {
    Copy-Item (Join-Path $TempExtract "thumbnails\*") (Join-Path $RootDir "data\thumbnails") -Recurse -Force -ErrorAction SilentlyContinue
}

Remove-Item $TempExtract -Recurse -Force
docker compose --profile cpu up -d
Write-Host "[+] Restore completed cleanly." -ForegroundColor Green
