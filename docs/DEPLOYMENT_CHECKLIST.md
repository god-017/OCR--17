# Production Go-Live Checklist — OpenNotebook AI

## Pre-Deployment Verification
- [ ] Host meets sizing tier in `docs/SERVER_REQUIREMENTS.md` (CPU / RAM / optional NVIDIA GPU + SSD storage).
- [ ] Docker Engine `24+` & Docker Compose `v2+` running (`docker info` confirms Linux container runtime).
- [ ] `.env` created from `.env.example` with:
  - [ ] Unique 64-character `OPENNOTEBOOK_SECRET_KEY`.
  - [ ] Strong `OPENNOTEBOOK_ADMIN_PASSWORD` (rotate after first login).
  - [ ] Accurate corporate `CORS_ORIGINS` (matching exact `https://...` hostname).
  - [ ] `ALLOW_CLOUD_OCR=False` and `OPENNOTEBOOK_AUTH_ENABLED=True` confirmed.
- [ ] Company TLS certificate & key placed at `deploy/nginx/ssl/server.crt` and `deploy/nginx/ssl/server.key`.

## Build & Model Warm-Up Verification
- [ ] `docker compose build` completes without errors.
- [ ] `ollama pull llama3.2:3b` and `ollama pull all-minilm` succeeded inside `./data/models/ollama`.
- [ ] PaddleOCR (`PP-OCRv6` & `PP-StructureV3`) preloaded into `./data/models/paddleocr` via `deploy/scripts/preload_ocr_models.py`.

## Runtime & Security Validation
- [ ] `docker compose ps` shows `ollama`, `backend`, and `frontend` running/healthy.
- [ ] Ports `8765` (backend) and `11434` (Ollama) are NOT reachable from external LAN machines (`ss -tulnp` / `netstat -ano`).
- [ ] Unauthenticated request to `https://<host>/api/notebooks` returns HTTP `401`.
- [ ] Login succeeds with Admin account and new employee accounts (`analyst` / `viewer`) created.
- [ ] Test PDF upload, page citation preview (`PageViewerModal`), RAG ON/OFF switching, and PO Comparison 5-section report + PDF/CSV/JSON exports end-to-end.
- [ ] Automated daily scheduled task/cron configured for `deploy/scripts/backup.ps1` and restore tested into staging.
