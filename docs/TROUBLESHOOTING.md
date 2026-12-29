# Production Troubleshooting Guide — OpenNotebook AI

## 1. Quick Diagnostic Commands
```powershell
cd D:\OpenNotebookAI-Production
.\deploy\scripts\health-check.ps1
.\deploy\scripts\logs.ps1 backend
```

## 2. Common Production Issues & Resolutions

| Symptom | Likely Cause | Diagnostic & Fix |
|---|---|---|
| Browser cannot connect (`https://<host>`) | Firewall blocking 443, Nginx stopped, or self-signed cert warning | Verify `docker compose ps`; open TCP `443`/`80`; ensure `deploy/nginx/ssl/server.crt` & `server.key` exist; install CA-signed cert for trusted green lock. |
| `HTTP 401 Authentication required` in API | `OPENNOTEBOOK_AUTH_ENABLED=True` without Bearer token or expired session | Sign in via UI or `POST /api/auth/login`; pass `Authorization: Bearer <token>`. |
| Login screen says bootstrap required | First run without admin password set in `.env` | Set `OPENNOTEBOOK_ADMIN_PASSWORD` in `.env` and run `docker compose up -d --force-recreate backend`. |
| `/api/ready` reports `ollama.is_running: false` | Ollama container stopped or wrong `OLLAMA_BASE_URL` | Ensure `OLLAMA_BASE_URL=http://ollama:11434` in `.env`; inspect `docker compose logs ollama`; verify models via `docker compose exec ollama ollama list`. |
| Models missing (`llama3.2:3b` / `all-minilm`) | Volume `./data/models/ollama` not initialized | Run `docker compose exec ollama ollama pull llama3.2:3b` and `ollama pull all-minilm`. |
| First scanned OCR upload stalls or fails offline | PaddleOCR models not pre-warmed into `./data/models/paddleocr` | Run `docker compose run --rm backend python /app/deploy/scripts/preload_ocr_models.py` with internet/internal mirror access during install. |
| `HTTP 403 Cloud OCR is disabled` | Company security default `ALLOW_CLOUD_OCR=False` blocking Baidu OCR | Intentional privacy control; keep local PaddleOCR active. Never enable cloud OCR for sensitive company PO/tender files. |
| `SQLite database is locked` under heavy load | Multiple backend containers writing simultaneously to SQLite | Keep `replicas: 1` and `workers=1` (`run_server.py`). For >25 concurrent heavy write users, execute staged migration to PostgreSQL. |
| PDF/Image preview image fails to load | Expired session token in `?token=` query string | Refresh page / sign in again so `sessionStorage` refreshes active session token. |
