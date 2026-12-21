# Smart OCR Routing Policy

**Document Version**: 2026-12-03  
**Implementation Files**:
- [`backend/app/services/ocr/registry.py`](file:///D:/ocrllm/backend/app/services/ocr/registry.py)
- [`backend/app/services/document_processor.py`](file:///D:/ocrllm/backend/app/services/document_processor.py)
- [`backend/app/services/ocr_engine.py`](file:///D:/ocrllm/backend/app/services/ocr_engine.py)
- [`backend/app/services/po_extractor.py`](file:///D:/ocrllm/backend/app/services/po_extractor.py)

---

## 1. Routing Decision Matrix

Rather than running every OCR engine on every page or sending digitally searchable pages through vision pipelines, OpenNotebook AI applies the following deterministic per-page routing rules:

| Page / Document Condition | Selected Engine | Provenance / Metadata | Rationale |
|---|---|---|---|
| **Searchable Digital PDF Page** (`is_reliable_digital_pdf_text(text)` passes) | **`pymupdf_native`** | `engine="pymupdf_native"`, `confidence=1.0`, `metadata={"routing_policy": "native_digital_pdf_text"}` | Zero OCR compute latency (`0.0 ms` OCR time); avoids unnecessary rasterization and CPU contention. |
| **Standard Scanned / Image Document Page** (`has_tables_hint=False`) | **`paddleocr` (`PP-OCRv6`)** | `engine="paddleocr"`, `metadata={"routing_policy": "paddleocr"}` | Preserves high transcription accuracy (`CER=0.0048`, `WER=0.0285`) at lower CPU cost than full layout parsing. |
| **Table / Purchase Order / RD Structured Page** (`has_tables_hint=True` in PO extractor, or explicit `pp_structurev3`) | **`pp_structurev3` (`PP-StructureV3`)** | `engine="pp_structurev3"`, structured `tables`, `rows`, `columns`, `cell_coordinates` | Optimized with `PP-OCRv5_server_det` + `en_PP-OCRv5_mobile_rec` and disabled non-table modules (~2.41x faster across benchmark, ~3.8x faster on single PO page). |
| **Structure Recovery** (`pp_structurev3` returns `extraction_status == "failed"`) | **`paddleocr` Recovery** | `metadata["routing_policy"] = "paddleocr_structure_recovery"` | Retries once with `PP-OCRv6` if layout/table pipeline fails unexpectedly. |
| **Uncertain / Suspected Handwritten Page** (`confidence < 0.78`) | **Retained + Review Flag** | `metadata["needs_manual_review"] = True`, descriptive `metadata["review_reason"]` | Alerts operators when degraded scans or cursive handwriting require manual verification without discarding output. |

---

## 2. Implementation Details & Preservation Guarantees

### A. Reliable Digital PDF Gate (`is_reliable_digital_pdf_text`)
Defined in [`registry.py`](file:///D:/ocrllm/backend/app/services/ocr/registry.py#L26-L38):
- Requires stripped text length `>= 30` characters (`min_chars=30`).
- Requires alphanumeric character ratio `>= 0.35`.
- Requires at least `4` alphanumeric tokens of length `>= 2` (`[A-Za-z0-9]{2,}`).
- Applied in both [`DocumentProcessor._process_pdf()`](file:///D:/ocrllm/backend/app/services/document_processor.py#L277-L320) and [`po_extractor.py`](file:///D:/ocrllm/backend/app/services/po_extractor.py).
- When true, `route_digital_text_page()` wraps the native text into `NormalizedOCRResult` and serializes `ocr_metadata_json` onto `DocumentPage`, avoiding unnecessary OCR passes.

### B. Rasterization & Coordinate Preservation
- Fallback PDF rendering DPI in [`DocumentProcessor._process_pdf()`](file:///D:/ocrllm/backend/app/services/document_processor.py#L300-L303) was tuned from `300 DPI` to `200 DPI` to balance crisp text recognition against memory bandwidth and detection scaling.
- `NormalizedOCRResult` preserves every coordinate and provenance field across all engines:
  - `page_text`, `text_blocks`, `bounding_boxes`, `confidence`
  - `tables`, `rows`, `columns`, `cell_coordinates`
  - `extraction_status`, `error_information`, `processing_time_ms`, `metadata`

### C. Purchase Order Comparison Routing
- Scanned PDFs and image uploads (`PNG`, `JPG`, `JPEG`, `TIFF`, `WEBP`, `BMP`) in `po_extractor.py` call `OCREngineRouter.run_local_ocr_normalized(..., has_tables_hint=True)`, which automatically upgrades `"paddleocr"` requests to `"pp_structurev3"` so line-item quantity/rate/specification tables are parsed into structured HTML/cell grids before rule-based + LLM comparison.
- Digital PDFs in `po_extractor.py` check `is_reliable_digital_pdf_text()` per page and preserve word Y-coordinate row clustering directly from PyMuPDF.
