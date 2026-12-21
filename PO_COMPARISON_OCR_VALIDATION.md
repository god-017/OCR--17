# PO COMPARISON — PADDLEOCR & PP-STRUCTUREV3 VALIDATION
**OpenNotebook AI — Phase 6 Validation**  
**Date**: 2026-12-02

---

## 1. Integration Architecture

`POExtractor` (`backend/app/services/po_extractor.py`) now routes scanned PDF pages (`len(text) < 30`) and uploaded PO images (`.png`, `.jpg`, `.jpeg`, `.tiff`, `.tif`) through `OCREngineRouter.run_local_ocr_normalized(preferred_engine="pp_structurev3")`:

1. **`PPStructureV3Engine`** runs document orientation classification, layout detection (`PP-DocLayout_plus-L`), table classification (`PP-LCNet_x1_0_table_cls`), wired/wireless table recognition (`SLANeXt_wired`, `SLANet_plus`, `RT-DETR-L_*`), and text OCR.
2. **`normalize_pp_structurev3_result()`** parses `pred_html` and `cell_box_list` into normalized `OCRTable` rows, columns, and cell coordinates (`NormalizedOCRResult`).
3. **`POExtractor._extract_items_from_structured_tables()`** maps detected table columns (`Item`, `Specifications`, `Quantity`, `Unit Rate`, `Delivery Date`) cleanly into `POExtractedItem` objects retaining `source_page`, `evidence` (row text), `confidence`, and `extraction_method="pp_structurev3_table"`.
4. **Deterministic Python Comparison (`POComparator`)**: Performs all numeric quantity/rate deltas, specification checks, and calendar delivery-date calculations without allowing the LLM to invent missing fields (`"Not found"` is preserved verbatim).

---

## 2. Scanned Image & Structured Table Test Results

### Test A: Scanned PO Image (`test_clear_printed_po.png`)
- **Engine**: `pp_structurev3` (`3.7.0 (PP-StructureV3 / PP-OCRv5)`)
- **Extracted Header Metadata**: `document_number = "PO-2026-8812"`
- **Extracted Structured Table** (`tables=1`, `cells=12`, `confidence=0.99+`):
  - Row 1: `Industrial Centrifugal Pump 5HP` | Qty: `25` | Rate: `45000` | Date: `2026-12-15` | Spec split: `5HP`
  - Row 2: `Stainless Steel Gate Valve 2 Inch` | Qty: `100` | Rate: `3200` | Date: `2026-12-20`
- **Comparison Deltas vs Synthetic Requirement (`test_11_to_15_po_extraction_and_comparisons`)**:
  - `Quantity`: `MISMATCH — Quantity difference: 25 units (PO deficit of 25).`
  - `Specifications`: `MISMATCH — Specification difference: Req '5 HP, Cast Iron' vs PO '5HP'`
  - `Rate`: `MISMATCH — Rate difference: ₹3,000.00 (PO is higher by ₹3,000.00).`
  - `Delivery Date`: `MISMATCH — Delivery delayed by 5 days (Committed: 2026-12-15 vs Req: 2026-12-10).`

### Test B: End-to-End API & Export Validation (`test_po_comparison_end_to_end`)
- `POST /api/po-comparison/compare-files` on `DEMO_REQUIREMENT_DOCUMENT.pdf` vs `DEMO_PURCHASE_ORDER.pdf`: **200 OK**, `overall_status="MISMATCH"`, `total_missing_in_po=1`, `total_extra_in_po=1`.
- Export endpoints verified: PDF (`/export/pdf`), CSV (`/export/csv`), JSON (`/export/json`).
- Privacy endpoint verified: `GET /api/po-comparison/privacy-status` confirms `cloud_ocr_permitted: false`.
