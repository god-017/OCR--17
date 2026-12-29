# Production Architecture — Single-Container OpenNotebook AI Deployment

## 1. Unified Single-Container Topology (`Dockerfile` + `docker-compose.yml`)

```
   Company Employee Browsers / Local Workstation
                 |
                 | HTTPS (TCP 443)  [HTTP 80 -> 301 HTTPS]
                 v
+-------------------------------------------------------------------------+
|  SINGLE CONTAINER: opennotebook-ai  (opennotebook-ai-allinone:1.0.0)     |
|                                                                         |
|  [1] Nginx HTTPS Edge (deploy/nginx/nginx.single.conf)                  |
|      - Terminates TLS, enforces HSTS/CSP/X-Frame-Options/rate limits    |
|      - Serves compiled React SPA (/usr/share/nginx/html)                |
|      - Proxies /api/ -> http://127.0.0.1:8765/api/                      |
|                               |                                         |
|  [2] FastAPI + PaddleOCR Backend (127.0.0.1:8765, workers=1)            |
|      - PBKDF2-HMAC-SHA256 Auth & RBAC (admin / analyst / viewer)        |
|      - PaddleOCR 3.7.0 (PP-OCRv6 warm; PP-StructureV3 lazy on demand)   |
|      - Default OCR_CPU_THREADS=6, OCR_REC_BATCH_SIZE=12 (6C/16GB tuned) |
|      - Adaptive 5-Section PO Comparison + RAG + PDF/CSV/JSON Exports    |
|                               |                                         |
|  [3] Ollama Internal Runtime (127.0.0.1:11434)                          |
|      - llama3.2:3b & all-minilm (OLLAMA_NUM_PARALLEL=1, MAX_LOADED=1)   |
+-------------------------------+-----------------------------------------+
                                |
                                v  Bind-Mounted Host Persistence
           ./data/database/opennotebook.db   (SQLite WAL + FTS5)
           ./data/documents/                 (SHA-256 Vault)
           ./data/thumbnails/                (Page PNG Previews)
           ./data/models/paddleocr & ollama/ (Persistent AI/OCR Weights)
           ./data/backups/ & ./logs/         (Verified Backups & Audit Logs)
```

## 2. Why This Works on Both 6-Core/16 GB PCs & Multi-Core Servers

- **Memory Cap Tuning**: Single unified memory ceiling (`11G` CPU / `12G` GPU in `docker-compose.yml`), `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1`, and lazy `PP-StructureV3` loading (`OPENNOTEBOOK_PRELOAD_STRUCTURE=0`) minimize idle RAM consumption.
- **CPU Thread Headroom**: `OCR_CPU_THREADS=6` avoids 100% OS/UI starvation on 6-core 11th Gen Intel i5 CPUs while remaining tunable upward via `.env` on larger servers (`OCR_CPU_THREADS=12`).
- **Loopback Isolation**: Neither FastAPI (`127.0.0.1:8765`) nor Ollama (`127.0.0.1:11434`) binds externally; only Nginx (`80`/`443`) accepts incoming connections.
- **Multi-Container Option**: Legacy split Dockerfiles remain under `deploy/docker/` (`backend.Dockerfile`, `frontend.Dockerfile`) for teams that later split services across separate hosts or migrate SQLite to PostgreSQL.
