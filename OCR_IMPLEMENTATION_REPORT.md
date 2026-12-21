# OCR IMPLEMENTATION REPORT — PADDLEOCR 3.x (PP-OCRv6 & PP-StructureV3)
**OpenNotebook AI — OCR Engine Migration**  
**Date**: 2026-12-02  
**Installed Stack**: `paddleocr==3.7.0`, `paddlepaddle==3.3.1` (CPU), `paddlex==3.7.2`, `numpy==2.3.5`, `pytesseract==0.3.13` (fallback)

---

## 1. Architecture Summary

OpenNotebook AI now routes all OCR operations through a unified, adapter-based OCR abstraction package (`backend/app/services/ocr/`), separating engine-specific execution from downstream RAG and Purchase Order Comparison consumers:

- **`BaseOCREngine`** (`backend/app/services/ocr/base.py`): Abstract interface defining `engine_id`, `engine_version`, `supports_tables`, `requires_cloud`, `is_available()`, `initialize()`, and `process_image_bytes(...) -> NormalizedOCRResult`.
- **`PaddleOCREngine`** (`backend/app/services/ocr/paddle_adapter.py`): Wraps PaddleOCR 3.7.0 `PaddleOCR(lang="en", ocr_version="PP-OCRv6", use_doc_orientation_classify=True, use_doc_unwarping=False, use_textline_orientation=True, enable_mkldnn=False)` using the 3.x `.predict()` API.
- **`PPStructureV3Engine`** (`backend/app/services/ocr/structure_adapter.py`): Wraps PaddleOCR 3.7.0 `PPStructureV3(lang="en", ocr_version="PP-OCRv5", use_doc_orientation_classify=True, use_textline_orientation=True, use_table_recognition=True, use_formula_recognition=False, use_chart_recognition=False, use_seal_recognition=False, use_region_detection=True, enable_mkldnn=False)` for layout parsing and structured table extraction.
- **`TesseractOCREngine`** (`backend/app/services/ocr/tesseract_adapter.py`): Preserves Tesseract 5.4.0 with projection-profile deskewing and contrast normalization as an explicit fallback adapter.
- **`OCREngineRegistry`** (`backend/app/services/ocr/registry.py`): Thread-safe singleton manager (`get_ocr_registry()`) initialized once at FastAPI startup via `lifespan()` in `backend/app/main.py` (never reloaded per request).
- **Shared Normalizer** (`backend/app/services/ocr/normalizer.py`): Converts raw `PP-OCRv6`, `PP-StructureV3` (including `pred_html` + `cell_box_list` tables), and Tesseract `image_to_data` outputs into one canonical `NormalizedOCRResult`.
- **`OCREngineRouter`** (`backend/app/services/ocr_engine.py`): Backwards-compatible router preserving company-document cloud bans (`Baidu Cloud OCR` raises `ValueError` when `is_company_document=True`).

---

## 2. Normalized JSON Schema (`backend/app/schemas/ocr_schemas.py`)

Every page processed by any OCR engine emits `NormalizedOCRResult`:

| Field | Type | Description |
|---|---|---|
| `document_id` | `Optional[str]` | Source document identifier |
| `engine` | `str` | `"paddleocr"`, `"pp_structurev3"`, `"tesseract"`, or `"baidu"` |
| `engine_version` | `str` | Exact installed engine/model version string |
| `page_number` | `int` | 1-indexed page number preserved across multipage PDFs |
| `page_text` | `str` | Line-ordered reconstructed page text |
| `text_blocks` | `List[OCRTextBlock]` | Blocks with `block_id`, `block_type`, `text`, `bbox`, `confidence`, `reading_order` |
| `bounding_boxes` | `List[OCRBoundingBox]` | `[x1, y1, x2, y2]` coordinates plus 4-point `polygon` |
| `confidence` | `Optional[float]` | Mean line confidence score (`None` when unavailable) |
| `tables` | `List[OCRTable]` | Structured tables (`table_id`, `rows`, `columns`, `cells`, `html`) |
| `rows` | `List[List[str]]` | Flattened table rows across tables on the page |
| `columns` | `List[str]` | Detected header column names |
| `cell_coordinates` | `List[OCRTableCell]` | Per-cell row/column indices and `[x1, y1, x2, y2]` coordinates |
| `extraction_status` | `str` | `"success"`, `"empty_page"`, `"failed"`, or `"fallback_success"` |
| `error_information` | `Optional[str]` | Diagnostic message if failed; never guessed text |
| `processing_time_ms` | `float` | Per-page processing duration |

---

## 3. Compatibility & Offline Runtime Findings

1. **PaddlePaddle 3.3.1 PIR / oneDNN Fix**: Default `enable_mkldnn=True` in PaddlePaddle 3.3.1 raises `NotImplementedError: ConvertPirAttribute2RuntimeAttribute not support [pir::ArrayAttribute<pir::DoubleAttribute>]` on `PP-OCRv6_medium_det`. Setting `enable_mkldnn=False` and `PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT="False"` resolves this cleanly on Windows CPU.
2. **Offline Model Cache**: Setting `PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK="True"` skips network hoster checks and runs 100% offline against the 13 locally cached models in `%USERPROFILE%\.paddlex\official_models\` (1,170.5 MB total).
3. **Database Migration**: Added `ocr_metadata_json` to `document_pages` via a non-destructive `ALTER TABLE` check inside `init_db()` (`backend/app/database/session.py`), preserving all existing notebooks, documents, chunks, FTS5 indices, and chat history.
4. **Confidentiality**: OCR adapters log only page number, block/table count, status, and duration—never document text.
