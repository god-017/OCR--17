# Source Code Audit Report — OpenNotebook AI (`D:\ocrllm` -> `D:\OpenNotebookAI-Production`)

**Audit Date:** 2026-12-29  
**Source Inspected:** `D:\ocrllm` (original development workspace; left untouched)

---

## 1. Existing Architecture Summary

OpenNotebook AI was built as a single-user local-first Windows desktop application combining:

- **Desktop & Web Frontend (`D:\ocrllm\frontend`)**: React 18.3, TypeScript 5.2, Vite 5.2, Tailwind CSS 3.4, wrapped by Tauri 2.0 (`src-tauri/Cargo.toml`). Communicates with FastAPI via `/api` Vite dev proxy (`vite.config.ts` -> `http://127.0.0.1:8765`).
- **Backend API (`D:\ocrllm\backend`)**: Python 3.11+ FastAPI (`backend/app/main.py`) exposing 6 routers:
  - `/api/notebooks` (`routes/notebooks.py`)
  - `/api/documents` (`routes/documents.py`)
  - `/api/ocr` (`routes/ocr.py`)
  - `/api/chat` (`routes/chat.py`)
  - `/api/models` (`routes/models.py`)
  - `/api/po-comparison` (`routes/po_comparison.py`)
- **Database (`database/models.py`, `database/session.py`, `database/__init__.py`)**: SQLite (`opennotebook.db`) with `PRAGMA journal_mode = WAL`, `PRAGMA foreign_keys = ON`, `PRAGMA busy_timeout = 10000`, `PRAGMA synchronous = NORMAL`, bounded exponential-backoff lock retry (`execute_with_retry`), plus FTS5 virtual table (`chunks_fts`).
- **OCR Subsystem (`services/ocr/*`)**: Singleton `OCREngineRegistry` (`paddle_adapter.py` using PaddleOCR 3.7.0 `PP-OCRv6`; `structure_adapter.py` using PaddleX 3.7.2 `PP-StructureV3`), smart native digital PDF bypass via PyMuPDF, and strict local-only blocking for company PO comparison documents.
- **RAG & LLM (`services/embeddings.py`, `services/hybrid_retrieval.py`, `services/local_llm.py`)**: Ollama (`127.0.0.1:11434`) running `llama3.2:3b` and `all-minilm` (with 384-dim subword hash fallback if Ollama is unreachable during embedding), fused with SQLite FTS5 `bm25()` via Reciprocal Rank Fusion (RRF).
- **PO Comparison Module (`services/doc_understanding.py`, `po_extractor.py`, `po_comparator.py`, `po_exporter.py`)**: Produces a 5-section `HumanComparisonReport` (`structured_report`) + legacy line-item matrix + executive tabular A4 PDF, CSV, and JSON exports.

---

## 2. Verified Dependencies

- **Backend (`backend/requirements.txt`)**: `fastapi>=0.110.0`, `uvicorn[standard]>=0.28.0`, `pydantic>=2.6.0`, `pydantic-settings>=2.2.0`, `sqlalchemy>=2.0.28`, `python-multipart>=0.0.9`, `httpx>=0.27.0`, `keyring>=24.3.0`, `pymupdf>=1.23.26`, `python-docx>=1.1.0`, `python-pptx>=0.6.23`, `openpyxl>=3.1.2`, `pillow>=10.2.0`, `numpy==2.3.5`, `paddlepaddle==3.3.1`, `paddleocr[doc-parser]==3.7.0`, `paddlex==3.7.2`, `psutil>=7.0.0`, `pytest>=8.0.0`, `pytest-asyncio>=0.23.5`.
- **Frontend (`frontend/package.json`)**: `react`, `react-dom`, `lucide-react`, `clsx`, `tailwind-merge`, Vite 5.2, TypeScript 5.2, Tailwind CSS 3.4.
- **Host Environment Observed (`2026-12-29`)**: Docker CLI `29.8.2` + Docker Compose `v5.5.1` installed (Docker Desktop daemon stopped at audit time), Node `v24.11.1`, Ollama installed, NVIDIA GeForce RTX 3050 6GB Laptop GPU (`6144 MiB`, Driver `581.86`).

---

## 3. Identified Desktop Assumptions, Hardcoded URLs & Compatibility Issues

| Finding Area | Original Code Location | Issue Found for Company Server Deployment |
|---|---|---|
| Host & Port Binding | `backend/app/config.py:21-22`, `run_server.py` | Hardcoded `APP_HOST = "127.0.0.1"`, `APP_PORT = 8765`, refusing Docker container/bridge traffic from Nginx unless overridden cleanly by env vars (`0.0.0.0` inside Docker network). |
| Windows APPDATA Path | `backend/app/config.py:29`, `SettingsModal.tsx:611` | `DATA_DIR` defaults to `%APPDATA%\OpenNotebookAI` (`C:\Users\<User>\...`), and `SettingsModal.tsx` displays hardcoded Windows paths in UI. Server needs explicit `OPENNOTEBOOK_DATA_DIR`, `DB_PATH`, `DOCUMENTS_DIR`, `THUMBNAILS_DIR`, `LOGS_DIR` backed by persistent volumes. |
| Ollama URL Assumption | `backend/app/config.py:49`, `routes/models.py:75`, `SettingsModal.tsx:500` | Assumes `http://127.0.0.1:11434`. Inside Docker Compose, the backend container cannot reach Ollama on `127.0.0.1`; it must connect to `http://ollama:11434` (or an approved internal LAN URL via `OLLAMA_BASE_URL`). |
| CORS Restrictions | `backend/app/main.py:49-57` | Hardcoded to `localhost:5173`, `127.0.0.1:8765`, and `tauri://localhost`. Must read `CORS_ORIGINS` from environment config for the company HTTPS domain/hostname. |
| Missing Server Auth & RBAC | All routers in `backend/app/routes/*` | No user authentication, password hashing, session/token verification, role checks, or rate limiting (single-user desktop design). |
| Path Traversal Risk | `backend/app/routes/documents.py:173-180` | `FileResponse(page.thumbnail_path)` serves stored path without canonical `.resolve()` boundary verification inside `THUMBNAILS_DIR`. |
| Baidu Cloud OCR Exposure | `backend/app/routes/ocr.py`, `services/credential_manager.py`, `SettingsModal.tsx` | Relies on Windows Credential Manager (`keyring`) and allows enabling Baidu Cloud OCR via API settings. Company server policy must allow disabling cloud OCR globally (`ALLOW_CLOUD_OCR=false`). |
| PaddleOCR Cache Path & Startup | `paddle_adapter.py`, `structure_adapter.py`, `main.py` | Default PaddleOCR/PaddleX caches download into container user `~/.paddlex` / `~/.paddleocr` ephemeral container layers unless pinned to persistent storage (`/app/data/models/paddleocr`) and pre-initialized. |
| In-Memory PO Report Cache | `backend/app/routes/po_comparison.py` (`_report_cache`) | `_report_cache` is an in-process dictionary. Multi-worker Uvicorn processes (`--workers > 1`) would break `/reports/{id}/export/*` AND contend on SQLite WAL writes. Single Uvicorn worker (`workers=1`) + atomic SQLite is required until PostgreSQL migration. |
| Tauri Build Footprint | `frontend/src-tauri/` | Not required on Linux/Docker server; removed from the production web server deployment package. |

---

## 4. Deployment Risks & Controls

1. **SQLite Multi-Writer Lock Risk**: Running multiple Uvicorn worker containers/processes against one SQLite DB causes write contention. **Mitigation**: Enforce `workers = 1` in Uvicorn (`backend.Dockerfile`), keep WAL + `busy_timeout=10000`, and provide an explicit PostgreSQL future migration note in `docs/DATABASE` / `PRODUCTION_ARCHITECTURE.md`.
2. **Container Cold-Start Model Downloads**: Downloading PaddleOCR weights on first request in air-gapped or restricted company networks will fail/timeout. **Mitigation**: Store `PADDLEX_HOME` / `HF_HOME` on `/app/data/models/paddleocr` persistent volume + provide a dedicated pre-warm script (`deploy/scripts/preload_ocr_models.py` called during install).
3. **Host Ollama Network Isolation**: Publishing port `11434` exposes unauthenticated LLM inference to the LAN. **Mitigation**: Bind Ollama inside `opennotebook-internal` Docker network with zero `ports:` published to host.

---

## 5. Migration Strategy

1. Isolate `D:\OpenNotebookAI-Production` as a standalone deployment tree copying clean source code (`backend`, `frontend`, `tests`, `LICENSES`) without `.venv`, `node_modules`, dev `.db`, secrets, or Tauri.
2. Add environment-driven `Settings` (`backend/app/config.py`), structured + audit logging (`app/services/logging_config.py`), authentication & RBAC (`app/services/auth.py`, `app/routes/auth.py`), rate-limiting & security headers/path guards (`app/main.py`, `documents.py`, `ocr.py`), and readiness probe (`/api/ready`).
3. Update `frontend/src/services/api.ts`, `App.tsx`, and components for reverse-proxy `/api` communication, session authentication, and clean server-safe Settings display.
4. Package multi-stage Dockerfiles (`backend.Dockerfile`, `frontend.Dockerfile`), Nginx HTTPS reverse proxy (`deploy/nginx/nginx.conf`), CPU/GPU Compose profiles (`docker-compose.yml`), PowerShell + Bash ops scripts (`deploy/scripts/`), complete docs (`docs/`), automated tests (`tests/test_production_deployment.py`), and verified release archive (`D:\OpenNotebookAI-Production-Release.zip`).
