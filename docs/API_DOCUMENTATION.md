# API Documentation — OpenNotebook AI Production Server

Base URL (through Nginx reverse proxy): `https://<company-host>/api`

## Authentication Header
Except `/api/health`, `/api/ready`, `/api/auth/status`, and `/api/auth/login`, all endpoints require:
`Authorization: Bearer <access_token>` (or `?token=<access_token>` on direct file download / `<img>` preview GET routes).

---

## 1. System & Authentication Endpoints
- `GET /api/health` — Public liveness check (`status`, `version`, `env`, `auth_enabled`, `cloud_ocr_allowed`).
- `GET /api/ready` — Readiness check (`database: connected`, `ocr_engines` status, `ollama` reachability & version). Returns HTTP `503` if SQLite cannot execute `SELECT 1`.
- `GET /api/auth/status` — Public check reporting `auth_enabled` and `bootstrap_required`.
- `POST /api/auth/login` — Body: `{"username", "password"}` -> Returns `access_token`, `user` (`user_id`, `username`, `role`).
- `GET /api/auth/me` — Returns current authenticated `user`.
- `GET / POST / DELETE /api/auth/users` — Admin-only (`role == "admin"`) company user provisioning & removal.

## 2. Notebooks & Documents (`/api/notebooks`, `/api/documents`)
- `GET / POST /api/notebooks` and `GET / PUT / DELETE /api/notebooks/{id}` — List, view (`admin/analyst/viewer`), create/update/delete (`admin/analyst`).
- `POST /api/documents/upload` — Multipart upload (`files[]`, `notebook_id`, `ocr_engine`). Validates extensions & `MAX_UPLOAD_SIZE_MB`, computes SHA-256, deduplicates, stores safely, and starts asynchronous OCR + chunking + FTS5 indexing (`admin/analyst`).
- `GET /api/documents` & `GET /api/documents/{id}` — Lists documents & processing status.
- `GET /api/documents/{id}/pages/{page_number}` — Returns extracted page text & OCR flags.
- `GET /api/documents/{id}/pages/{page_number}/thumbnail` — Streams PNG thumbnail with path-traversal boundary check.
- `POST /api/documents/{id}/reprocess` & `DELETE /api/documents/{id}` — Reprocess or remove document (`admin/analyst`).

## 3. Chat & Models (`/api/chat`, `/api/models`)
- `POST /api/chat` — Mode-aware inference: `rag_enabled=true` runs Hybrid FTS5 + `all-minilm` RRF Top-6 grounded citations; `rag_enabled=false` runs multi-turn General AI chat directly on Ollama (`llama3.2:3b`).
- `GET / PATCH / DELETE /api/chat/conversations/{id}` — Conversation history & per-conversation `rag_enabled` toggle persistence.
- `GET /api/models` & `GET /api/models/status` & `POST /api/models/select` & `POST /api/models/pull`.

## 4. OCR Policy (`/api/ocr`)
- `GET /api/ocr/engines` & `GET /api/ocr/settings`
- `POST /api/ocr/settings` & `POST /api/ocr/baidu/credentials` — Admin-only; switching to `baidu` is blocked with HTTP `403` when `ALLOW_CLOUD_OCR=False`.

## 5. Adaptive Purchase Order Comparison (`/api/po-comparison`)
- `GET /api/po-comparison/privacy-status` — Confirms 100% local processing policy (`cloud_ocr_permitted: false`).
- `POST /api/po-comparison/compare-files` — Multipart upload (`requirement_file`, `po_file`, `admin/analyst`). Executes 100% local `doc_understanding` + `POExtractor` + `POComparator.compare_async` returning `POComparisonReport` containing the 5-section `structured_report` (`HumanComparisonReport`) + legacy `items`.
- `GET /api/po-comparison/reports/{comparison_id}/export/{pdf|csv|json}` — Streams synchronized corporate tabular A4 PDF, structured CSV, or canonical JSON.
- `POST /api/po-comparison/chat` — Local `llama3.2:3b` PO Assistant grounded strictly on the active 5-section comparison report.
