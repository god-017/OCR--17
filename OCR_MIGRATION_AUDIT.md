# OCR MIGRATION AUDIT — OPENNOTEBOOK AI
**Audit Date**: 2026-12-02  
**Workspace**: `D:\ocrllm`  
**Target Migration**: Tesseract OCR 5.4.0 (`pytesseract 0.3.13`) → PaddleOCR 3.x (`PP-OCR` + `PP-StructureV3`) with Tesseract preserved as fallback.

---

## 1. Environment & Hardware Inventory (Actual Measured State)

| Item | Observed Value |
|---|---|
| **OS / Platform** | Windows 11 x64 (`win32` / `AMD64`) |
| **Python Runtime** | `.venv\Scripts\python.exe` — Python 3.11.9 |
| **System RAM** | 23.71 GB |
| **GPU 0 (Discrete)** | NVIDIA GeForce RTX 3050 6GB Laptop GPU (Driver 581.86, CUDA Driver API 13.0, 6144 MiB VRAM) |
| **GPU 1 (Integrated)** | Intel(R) UHD Graphics |
| **Local CUDA Toolkit** | Not installed (`C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA` absent; `nvcc` not found) |
| **Existing OCR Engine** | Tesseract OCR 5.4.0 (`C:\Users\Gokulkrishnan\AppData\Local\Programs\Tesseract-OCR\tesseract.EXE`) via `pytesseract==0.3.13` |
| **PDF & Image Libs** | `pymupdf==2.1` (`fitz`), `pillow==13.0.0`, `numpy==2.4.6` |
| **PaddleOCR / PaddlePaddle (Pre-migration)** | Neither `paddleocr` nor `paddlepaddle` installed in `.venv` |

---

## 2. Repository Architecture Audit (Actual Paths & Responsibilities)

### A. OCR Engine & Wrapper Layer
- `backend/app/services/ocr_engine.py`:
  - Configures `pytesseract.pytesseract.tesseract_cmd` from PATH, `%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe`, `Program Files`, and `installer_staging\runtime\tesseract\tesseract.exe`.
  - Image preprocessing: `determine_skew_angle()` (horizontal projection profile variance across `-10.0` to `+10.0` degrees) and `preprocess_image_for_ocr()` (bicubic deskew, LANCZOS upscale if width < 700px, autocontrast when std < 50).
  - Contains an older 2.x-style `PaddleOCR(use_angle_cls=True, lang="en", show_log=False)` lazy stub that is currently non-functional because `paddleocr` is not installed and uses PaddleOCR 2.x constructor kwargs.
  - `OCREngineRouter`: exposes `get_available_engines(is_company_document)`, `run_local_ocr_on_image(image_bytes, preprocess)`, and `process_page_ocr(...)`. Returns plain `str` only—no bounding boxes, confidence scores, or table structures.
- `backend/app/services/baidu_ocr.py`, `credential_manager.py`, `quota_tracker.py`:
  - Cloud OCR (Baidu Unlimited-OCR 2) with Windows Credential Manager storage (`keyring`) and 2,000-page monthly safety cap. Strictly blocked when `is_company_document=True` or inside PO Comparison.

### B. PDF Rendering, Ingestion, & Background Processing
- `backend/app/routes/documents.py`:
  - `POST /api/documents/upload`: validates extension against `settings.ALLOWED_EXTENSIONS`, enforces `MAX_UPLOAD_SIZE_MB`, computes SHA-256 deduplication per notebook, stores files under `settings.DOCUMENTS_DIR`, creates `Document` row (`processing_status="pending"`), enqueues `background_tasks.add_task(background_process, doc.id)`.
  - `POST /api/documents/{document_id}/reprocess`: resets status to `"pending"` and re-enqueues `background_process`.
  - `GET /api/documents/{document_id}/pages/{page_number}` and `/thumbnail`: serves extracted page text and PNG thumbnails.
- `backend/app/services/document_processor.py`:
  - `DocumentProcessor.process_document(document_id)`:
    - `.pdf`: opens via `fitz.open`, renders 150 DPI thumbnail (`{doc_id}_p{page_num}.png`), detects scanned pages when `len(text) < 30 and len(images) > 0`, extracts embedded image or renders 300 DPI PNG, calls `OCREngineRouter.process_page_ocr(...)`.
    - `.png/.jpg/.jpeg/.tiff/.tif`: saves PNG thumbnail, calls `OCREngineRouter.process_page_ocr(...)`.
    - `.docx/.pptx/.xlsx/.txt/.md`: native text extraction (`python-docx`, `python-pptx`, `openpyxl`, UTF-8 read).
  - `chunk_text_by_page()`: splits strictly within page boundaries (`target_chunk_size=500`, `overlap=80`), keeping `page_number` and `source_filename`.
  - Computes embeddings via `embedding_service.get_embedding()` (`all-minilm` on Ollama or 384-dim deterministic fallback) outside DB transactions, then atomically writes `DocumentPage`, `DocumentChunk`, and `chunks_fts` (FTS5).

### C. Database Schema & Persistence
- `backend/app/database/session.py` & `backend/app/database/models.py`:
  - SQLite (`DATA_DIR / "opennotebook.db"`) with `PRAGMA foreign_keys = ON`, `PRAGMA journal_mode = WAL`, `PRAGMA busy_timeout = 10000`, `PRAGMA synchronous = NORMAL`.
  - Tables: `notebooks`, `documents`, `document_pages`, `document_chunks`, `conversations` (with `rag_enabled`), `messages`, `citations`, `app_settings`, `ocr_usage`, plus virtual table `chunks_fts` (`fts5`, `unicode61 remove_diacritics 2`).
  - Retry wrapper `execute_with_retry()` / `safe_commit()` handles transient SQLite locks.
  - Note: Existing user DB at `%APPDATA%\OpenNotebookAI\opennotebook.db` must NOT be deleted or reset. Any new OCR metadata columns or tables must use non-destructive additive migrations in `init_db()` (or `metadata_json` / additive nullable columns).

### D. RAG Retrieval, Grounding & Citations
- `backend/app/services/hybrid_retrieval.py`: `search_hybrid()` fuses SQLite FTS5 BM25 (`LIMIT 30`) and cosine similarity over `DocumentChunk.embedding_json` (`[:40]`) via Reciprocal Rank Fusion (`k=60`).
- `backend/app/services/local_llm.py`: `LocalLLMService` uses Ollama (`llama3.2:3b`), builds strict grounding prompts (`build_rag_prompt`, temperature `0.1`), enforces `"Not found in the document."` when unsupported, validates citations via `verify_and_filter_citations()`, and supports RAG OFF direct chat via `/api/chat`.
- `backend/app/routes/chat.py`: `POST /api/chat` branches cleanly on `payload.rag_enabled`.

### E. Purchase Order Comparison Module
- `backend/app/routes/po_comparison.py`:
  - `GET /api/po-comparison/privacy-status`
  - `POST /api/po-comparison/compare-files`
  - `GET /api/po-comparison/reports/{comparison_id}/export/{export_format}` (`pdf`, `csv`, `json`)
- `backend/app/services/po_extractor.py`:
  - Uses `fitz` word Y-bucketing (`round(w[1] / 6.0) * 6`) for text PDFs and falls back to `OCREngineRouter.run_local_ocr_on_image` when `len(text) < 30`.
  - Extracts document metadata and line items via deterministic regex + optional Ollama JSON fallback (`_extract_items_hybrid`). Currently receives flat text only—cannot leverage structured HTML/JSON tables from `PP-StructureV3`.
- `backend/app/services/po_comparator.py` & `po_exporter.py`:
  - Jaccard token matching + abbreviation expansion, field-level numeric/date/spec comparison (`MATCH`, `MISMATCH`, `MISSING IN PO`, `EXTRA IN PO`, `NEEDS MANUAL REVIEW`, `NOT FOUND`), PDF/CSV/JSON export.

### F. Frontend, Desktop & Packaging
- `frontend/src/components/`: `DocumentUploader.tsx`, `SettingsModal.tsx`, `POComparisonView.tsx`, `ChatView.tsx`, `SourcesPanel.tsx`, `PageViewerModal.tsx`, `TopBar.tsx`, `RightDock.tsx`.
- `frontend/src-tauri/`: Tauri 2 shell (`tauri.conf.json`).
- `run_desktop.py`, `test_pyinstaller.py`, `OpenNotebookAI.spec`, `stage_installer_assets.py`, `opennotebook_setup.iss`: desktop launcher and Inno Setup installer packaging.

### G. Existing Tests
- `backend/tests/test_api.py`
- `backend/tests/test_ocr.py`
- `backend/tests/test_real_ocr_suite.py`
- `backend/tests/test_documents.py`
- `backend/tests/test_rag_retrieval.py`
- `backend/tests/test_grounding_accuracy.py`
- `backend/tests/test_e2e_workflow.py`
- `backend/tests/test_po_comparison.py`
- `backend/tests/test_concurrency_and_ollama.py`

---

## 3. Identified Migration Gaps

1. **No PaddleOCR 3.x / PaddlePaddle Installed**: Need to install compatible `paddlepaddle` and `paddleocr` 3.x (`PP-OCR` + `PP-StructureV3`) and verify model availability offline after setup.
2. **Legacy 2.x API Stub in `ocr_engine.py`**: `PaddleOCR(use_angle_cls=True, show_log=False)` and `paddle.ocr(img_np, cls=True)` are PaddleOCR 2.x patterns that break under PaddleOCR 3.x (`predict()`, `use_textline_orientation`, `PPStructureV3`).
3. **Lack of Engine Abstraction & Registry**: No unified adapter interface (`BaseOCREngine`), registry, or normalized JSON schema carrying bounding boxes, confidence scores, tables, rows, columns, and cell coordinates.
4. **No Startup Singleton Lifecycle**: FastAPI `lifespan` does not initialize OCR pipelines once at startup; currently models would risk per-request initialization if added naively.
5. **PO Extractor Lacks Table Structure Integration**: `POExtractor` currently parses flat OCR text lines via regex rather than ingesting structured `PP-StructureV3` table rows/cells when available.
6. **Hardware/GPU Compatibility Unverified**: System has RTX 3050 6GB without local CUDA Toolkit; CPU vs GPU execution for PaddlePaddle 3.x must be tested empirically.
