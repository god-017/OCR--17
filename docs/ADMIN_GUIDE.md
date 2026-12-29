# Administration, Backup, Restore & Troubleshooting Guides

---

## PART A — Operations & Administration Commands

| Operation | Windows PowerShell | Linux Bash |
|---|---|---|
| Start Stack (CPU) | `.\deploy\scripts\start.ps1` | `docker compose --profile cpu up -d` |
| Start Stack (GPU) | `.\deploy\scripts\start.ps1 -UseGpu` | `docker compose --profile gpu up -d` |
| Stop Stack Cleanly | `.\deploy\scripts\stop.ps1` | `docker compose --profile cpu --profile gpu stop` |
| Restart Services | `.\deploy\scripts\restart.ps1` | `docker compose --profile cpu --profile gpu restart` |
| Health & Readiness | `.\deploy\scripts\health-check.ps1` | `docker compose exec -T backend curl -fsS http://127.0.0.1:8765/api/ready` |
| Stream Service Logs | `.\deploy\scripts\logs.ps1 backend` | `docker compose logs -f --tail=200 backend` |
| Safe Upgrade | `.\deploy\scripts\update.ps1` | `./backup && docker compose build && docker compose up -d --no-deps backend frontend` |

---

## PART B — Provisioning Company Users (Admin API)

Once signed in as `admin`, obtain an admin bearer token and create employee accounts:
```bash
TOKEN=$(curl -sk -X POST https://localhost/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"YOUR_ADMIN_PASSWORD"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

curl -sk -X POST https://localhost/api/auth/users \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"username":"procurement1","full_name":"Procurement Analyst","password":"StrongUserPass!2026","role":"analyst"}'
```

---

## PART C — Backup & Restore Architecture

- **Safe WAL Backup**: Copying an open `opennotebook.db` directly without its `-wal` journal or lock coordination can corrupt a backup. `deploy/scripts/backup.ps1` uses Python's `sqlite3.Connection.backup()` online API + `PRAGMA integrity_check == 'ok'`, archives `./data/documents` and `./data/thumbnails`, computes a `.sha256` verification sidecar, and prunes archives older than `RetentionDays` (default 30).
- **Restore**: Run `.\deploy\scripts\restore.ps1 -BackupZipPath .\data\backups\opennotebook_backup_YYYYMMDD_HHMMSS.zip`. The script verifies the SHA-256 hash, stops `backend`, runs `PRAGMA integrity_check` on the extracted SQLite snapshot, clears stale `.db-shm`/`.db-wal` files, restores files into `./data/`, and restarts `backend`.
