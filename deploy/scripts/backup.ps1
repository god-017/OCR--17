<#
.SYNOPSIS
    Online SQLite WAL Backup + Document Vault Archive with Retention Pruning
#>
param(
    [int]$RetentionDays = 30
)
$ErrorActionPreference = "Stop"
$RootDir = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$DbFile = Join-Path $RootDir "data\database\opennotebook.db"
$DocsDir = Join-Path $RootDir "data\documents"
$ThumbsDir = Join-Path $RootDir "data\thumbnails"
$BackupRoot = Join-Path $RootDir "data\backups"

New-Item -ItemType Directory -Force -Path $BackupRoot | Out-Null
$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$StageDir = Join-Path $BackupRoot "stage_$Stamp"
New-Item -ItemType Directory -Force -Path $StageDir | Out-Null

if (Test-Path $DbFile) {
    $StageDb = Join-Path $StageDir "opennotebook.db"
    # Use Python sqlite3 online backup API (safe under WAL mode)
    $PyExe = Get-Command python -ErrorAction SilentlyContinue
    if ($PyExe) {
        python -c "import sqlite3; src=sqlite3.connect(r'$DbFile'); dst=sqlite3.connect(r'$StageDb'); src.backup(dst); assert dst.execute('PRAGMA integrity_check').fetchone()[0]=='ok'; dst.close(); src.close()"
    } else {
        docker exec opennotebook-ai python -c "import sqlite3; src=sqlite3.connect('/app/data/database/opennotebook.db'); dst=sqlite3.connect('/app/data/backups/stage_$Stamp/opennotebook.db'); src.backup(dst); assert dst.execute('PRAGMA integrity_check').fetchone()[0]=='ok'; dst.close(); src.close()"
    }
}

if (Test-Path $DocsDir) { Copy-Item $DocsDir (Join-Path $StageDir "documents") -Recurse -Force }
if (Test-Path $ThumbsDir) { Copy-Item $ThumbsDir (Join-Path $StageDir "thumbnails") -Recurse -Force }

$ZipOut = Join-Path $BackupRoot "opennotebook_backup_$Stamp.zip"
Compress-Archive -Path "$StageDir\*" -DestinationPath $ZipOut -CompressionLevel Optimal
Remove-Item $StageDir -Recurse -Force

$Hash = (Get-FileHash $ZipOut -Algorithm SHA256).Hash
Set-Content -Path "$ZipOut.sha256" -Value "$Hash  $(Split-Path $ZipOut -Leaf)"
Write-Host "[+] Backup verified and written to: $ZipOut (SHA256: $Hash)" -ForegroundColor Green

# Prune backups older than RetentionDays
Get-ChildItem $BackupRoot -Filter "opennotebook_backup_*.zip*" | Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-$RetentionDays) } | Remove-Item -Force
