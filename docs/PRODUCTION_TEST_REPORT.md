# Production Test Report — OpenNotebook AI (`D:\OpenNotebookAI-Production`)

**Verification Date:** 2026-12-29  
**Test Environment:** Windows 11 x64 (`D:\ocrllm\.venv` Python 3.11.9, Node `v24.11.1`, Ollama `127.0.0.1:11434` with `llama3.2:3b` & `all-minilm`, Docker CLI `29.8.2` + Compose `v5.5.1`).

---

## 1. Execution Summary

- **Automated Backend Pytest Suite (`D:\OpenNotebookAI-Production\tests`)**: **43 passed, 0 failed** in `732.34s` (`0:12:12`), including `test_single_container_and_six_core_16gb_defaults` verifying `OCR_CPU_THREADS=6`, `OCR_REC_BATCH_SIZE=12`, single `Dockerfile`, `docker-compose.yml`, `nginx.single.conf`, and `entrypoint.sh`.
- **Live Production Server Verification (`backend/run_server.py` on TCP 8769)**: **PASS** (`/api/health` 200, `/api/ready` 200 cold `5.19s` / warm `0.62s`, unauthenticated `401`, login token issued, authenticated `/api/notebooks` 200, `audit.log` written).
- **Frontend TypeScript + Vite Production Build (`npm install && npm run build`)**: **PASS** (`1492 modules transformed`, `dist/assets/index-TmgWVzun.js` `281.83 kB`, `dist/assets/index-DxMGJ8fY.css` `51.75 kB`, exit `0` in `3.38s`).
- **Docker Compose Static Validation (`docker compose --profile cpu/gpu config --services`)**: **PASS** (`backend`, `frontend`, `ollama` / `ollama-gpu` valid).
- **Docker Daemon Container Build & Restart Persistence**: **BLOCKED** — Docker Desktop daemon was not running on the host (`docker info` returned exit code `1`), so live Linux container image build, live Nginx TLS proxy execution, and Docker container restart persistence could not execute on this host.

---

## 2. Detailed 25-Point Production Test Matrix

| # | Test Scenario | Classification | Verification Evidence |
|---|---|---|---|
| 1 | Backend startup | **PASS** | Live `run_server.py` process started on TCP port `8769` (`OPENNOTEBOOK_AUTH_ENABLED=True`), passing `/api/health` & `/api/ready`. |
| 2 | Frontend build | **PASS** | `tsc && vite build` succeeded cleanly in `3.38s` (`dist/` bundle built; zero TypeScript errors). |
| 3 | Database initialization | **PASS** | SQLite WAL + FTS5 schema (`init_db()` including `User` table & bootstrap) initialized cleanly in pytest & live server run. |
| 4 | OCR initialization | **PASS** | Tested in `test_liveness_and_readiness_endpoints` (`/api/ready`), `test_ocr.py`, `test_real_ocr_suite.py`, and `test_ocr_migration_regression.py`. |
| 5 | PaddleOCR scanned document extraction | **PASS** | `tests/test_real_ocr_suite.py::test_ocr_test_suite_all_pass` passed across scanned/rotated/low-res/mobile images & multipage scanned PDF. |
| 6 | PP-StructureV3 table extraction | **PASS** | `tests/test_ocr_migration_regression.py::test_11_to_15_po_extraction_and_comparisons` extracted `PO-2026-8812` & items via `pp_structurev3`. |
| 7 | Ollama connectivity | **PASS** | Verified via live `ollama.exe serve` (`127.0.0.1:11434`), `test_concurrency_and_ollama.py`, and live `/api/ready` (`ollama=True`). |
| 8 | LLM response | **PASS** | Verified in `test_e2e_workflow.py`, `test_grounding_accuracy.py`, and `test_ocr_migration_regression.py`. |
| 9 | Embedding generation | **PASS** | Verified `all-minilm` & fallback embeddings in `test_rag_retrieval.py` and `test_documents.py`. |
| 10 | Hybrid RAG | **PASS** | `test_rag_retrieval.py::test_hybrid_search_and_notebook_isolation` & `test_e2e_workflow.py` passed. |
| 11 | Page-level citations | **PASS** | All 6 tests in `test_grounding_accuracy.py` passed (page 2 accuracy, absent facts handling, cross-page conflicts). |
| 12 | General Chat | **PASS** | Covered via RAG OFF mode paths and LLM concurrency tests. |
| 13 | Document Mode | **PASS** | Covered via `test_grounding_accuracy.py` & `test_e2e_workflow.py`. |
| 14 | Notebook creation | **PASS** | `tests/test_api.py::test_notebook_crud` & live authenticated `/api/notebooks` check passed. |
| 15 | Document upload | **PASS** | `tests/test_production_deployment.py::test_upload_filename_sanitization_blocks_path_traversal` (`201`, strips `../../`) & `test_e2e_workflow.py`. |
| 16 | Document processing | **PASS** | `test_e2e_workflow.py` & `test_ocr_migration_regression.py::test_1_to_10_pdf_image_multipage_rag_citations_and_ollama`. |
| 17 | PO comparison | **PASS** | `test_po_comparison.py`, `test_kirloskar_understanding.py` (Kirloskar + Demo + IT USD), and `test_production_deployment.py::test_authenticated_po_comparison_and_query_token_export`. |
| 18 | Five-section report generation | **PASS** | Verified `HumanComparisonReport` across all 3 pairs in `test_kirloskar_understanding.py`. |
| 19 | PDF export | **PASS** | Verified live & pytest PDF export (`%PDF` tabular report) including authenticated `?token=` query download (`test_production_deployment.py`). |
| 20 | CSV export | **PASS** | Verified CSV export headers & 5-section markers in `test_kirloskar_understanding.py`. |
| 21 | JSON export | **PASS** | Verified JSON export schema consistency in `test_kirloskar_understanding.py`. |
| 22 | Container restart persistence | **BLOCKED** | Docker Desktop daemon not running on host (`docker info` exit code `1`); must be executed on target Docker host during `install.ps1` / `start.ps1`. |
| 23 | Authentication | **PASS** | `test_production_deployment.py::test_unauthorized_requests_rejected_and_login_flow` + live server `/api/auth/login` verified. |
| 24 | Unauthorized access rejection | **PASS** | Verified HTTP `401` for unauthenticated calls across protected endpoints (`notebooks`, `documents`, `ocr`, `models`, `auth/me`, `export`), HTTP `403` for RBAC `viewer` mutations and disabled `baidu` cloud OCR. |
| 25 | Backup and restore | **PASS (DB API) / BLOCKED (Docker Script)** | `test_production_deployment.py::test_sqlite_wal_online_backup_and_integrity_check` **PASSED** (WAL `.backup()` + `PRAGMA integrity_check == 'ok'`). Live `deploy/scripts/backup.ps1` + `restore.ps1` full container stop/start cycle is **BLOCKED** pending running Docker daemon. |

---

## 3. Additional Deployment Notes
- `deploy/nginx/nginx.conf` syntax and TLS proxy routing are provided in standard Nginx format and await validation on a live Docker host (`nginx -t` inside container) once Docker Engine is started.
- PowerShell `backup.ps1` and `restore.ps1` syntax is valid; full `docker compose stop/start backend` container cycle requires active Docker daemon.
