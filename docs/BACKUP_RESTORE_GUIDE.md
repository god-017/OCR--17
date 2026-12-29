# Backup & Restore Guide — OpenNotebook AI Production

## 1. Persistent Data Inventory

All durable company state lives under `D:\OpenNotebookAI-Production\data` (bind-mounted into containers so container rebuilds or upgrades never wipe user data):

| Host Path | Container Path | Contents |
|---|---|---|
| `data/database/opennotebook.db` (+ `-wal`/`-shm`) | `/app/data/database/` | SQLite WAL database, FTS5 chunks index, notebooks, users, conversations, citations |
| `data/documents/` | `/app/data/documents/` | SHA-256 deduplicated uploaded source files |
| `data/thumbnails/` | `/app/data/thumbnails/` | Rendered PNG page previews |
| `data/models/paddleocr/` | `/app/data/models/paddleocr/` | Cached PaddleOCR (`PP-OCRv6`) & `PP-StructureV3` weights |
| `data/models/ollama/` | `/root/.ollama/` (ollama container) | Pulled LLM & embedding weights (`llama3.2:3b`, `all-minilm`) |
| `data/backups/` | `/app/data/backups/` | Timestamped compressed backups + `.sha256` verification files |
| `logs/` | `/app/logs/` | Application rotating logs (`opennotebook.log`) & audit logs (`audit.log`) |

---

## 2. Executing a Verified Backup

### Windows PowerShell
```powershell
cd D:\OpenNotebookAI-Production
.\deploy\scripts\backup.ps1 -RetentionDays 30
```
What `backup.ps1` performs:
1. Executes SQLite online backup API (`sqlite3.Connection.backup()`) which safely snapshots WAL changes without stopping users.
2. Runs `PRAGMA integrity_check` (`== 'ok'`) on the staged DB copy before archiving.
3. Archives the verified database, `data/documents`, and `data/thumbnails` into `data/backups/opennotebook_backup_<YYYYMMDD_HHMMSS>.zip`.
4. Writes `<archive>.zip.sha256` and removes archives older than `RetentionDays`.

### Linux Bash Scheduled Cron Backup
```bash
#!/usr/bin/env bash
set -euo pipefail
ROOT="/opt/OpenNotebookAI-Production"
STAMP=$(date +%Y%m%d_%H%M%S)
STAGE="$ROOT/data/backups/stage_$STAMP"
mkdir -p "$STAGE"
python3 -c "import sqlite3; s=sqlite3.connect('$ROOT/data/database/opennotebook.db'); d=sqlite3.connect('$STAGE/opennotebook.db'); s.backup(d); assert d.execute('PRAGMA integrity_check').fetchone()[0]=='ok'; d.close(); s.close()"
cp -r "$ROOT/data/documents" "$STAGE/documents"
cp -r "$ROOT/data/thumbnails" "$STAGE/thumbnails"
(cd "$STAGE" && zip -qr "$ROOT/data/backups/opennotebook_backup_$STAMP.zip" .)
rm -rf "$STAGE"
sha256sum "$ROOT/data/backups/opennotebook_backup_$STAMP.zip" > "$ROOT/data/backups/opennotebook_backup_$STAMP.zip.sha256"
find "$ROOT/data/backups" -name "opennotebook_backup_*.zip*" -mtime +30 -delete
```

---

## 3. Executing & Verifying a Restore

```powershell
cd D:\OpenNotebookAI-Production
.\deploy\scripts\restore.ps1 -BackupZipPath .\data\backups\opennotebook_backup_20261229_093000.zip
```
Steps performed safely:
1. Validates the `.sha256` sidecar file before touching active data.
2. Stops `backend` cleanly so zero writers hold open file handles.
3. Extracts archive and confirms `PRAGMA integrity_check == 'ok'`.
4. Deletes stale `-wal` / `-shm` sidecar files and restores `opennotebook.db`, `documents/`, and `thumbnails/`.
5. Starts `backend` and confirms readiness via `/api/ready`.
