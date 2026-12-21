# Kirloskar & Adaptive PO Comparison Regression Test Report

**Test Date**: 2026-12-21  
**Workspace**: `D:\ocrllm`  
**Test Suite**: `D:\ocrllm\.venv\Scripts\pytest.exe D:\ocrllm\backend\tests -v`  
**Principal Regression Pair**:
- Doc 1 (RD Upload Slot): `D:\ghost\Kirloskar final Offer Document M 150 A.pdf` (9 pages)
- Doc 2 (PO Upload Slot): `D:\ghost\Kirloskar PO Document.pdf` (3 pages)

---

## 1. Execution Summary

- **Full Backend Regression Result**: **`33 passed, 0 failed, 0 skipped`** in **`295.24s` (`0:04:55`)**
- **Frontend Production Build**: `tsc && vite build` passed in **`2.61s`** (`dist/assets/index-BxOFhJ-q.js`)

---

## 2. Verification of All 14 Mandatory Kirloskar Criteria (`test_kirloskar_all_14_mandatory_criteria`)

| # | Mandatory Criterion | Observed Test Result | Verdict |
|---:|---|---|---|
| **1** | Final Offer classified as quotation/final offer even in RD upload slot | `detected_type = "Vendor Quotation / Final Offer"` (`confidence = 0.99`, `upload_label = "Requirement / Reference Upload Slot"`, `requires_confirmation = False`) | **PASS** |
| **2** | PO classified as purchase order | `detected_type = "Purchase Order"` (`confidence = 0.99`) | **PASS** |
| **3** | Equipment descriptions extracted as Technical Scope | `10` equipment/deliverable items extracted cleanly from Offer P.2–P.3 multi-page tables; `1` consolidated item (`SMART POURING SYSTEM OF CAPACITY 2000KG...`) from PO P.1 borderless table; `8` Offer items mapped into PO bundle + Training matched | **PASS** |
| **4** | Warranty exclusions classified as warranty clauses | Offer P.6 exclusions (*rubber seals, gaskets*, *motors, gear boxes, bearings, valves...*) segmented as `WARRANTY_TERMS` and reported under `Warranty`, **0** occurrences in procurement items | **PASS** |
| **5** | Legal clauses classified as contractual conditions | Force Majeure, Arbitration, and PO Annexure compliance/safety clauses segmented under `CONTRACTUAL_CLAUSES` (≥ 5 segments in PO) | **PASS** |
| **6** | Clause numbers never interpreted as quantities | Numbers `2, 4, 6, 8, 10, 11, 17, 18, 21` from Exclusions & PO Annexures absent from all item quantities | **PASS** |
| **7** | `120`-day Force Majeure reference not treated as quantity | Preserved inside `CONTRACTUAL_CLAUSES` with `structured_fields["contractual_duration_days"] == 120`; absent from item quantities | **PASS** |
| **8** | Continuous paragraphs across page boundaries reconstructed | Offer Inspection sentence spanning P.4→P.5 stitched into single segment (`source_page = 4, end_page = 5`) | **PASS** |
| **9** | PO annexure clauses not reported as extra equipment | `total_extra_in_po == 0`; `NOT_COMPARABLE` summary entry in `Contractual Conditions` | **PASS** |
| **10** | Payment percentages compared correctly | Offer `['30', '70']` vs PO `['20', '70', '10']` → `Commercial Terms: Payment Terms & Milestones` (`MISMATCH`) | **PASS** |
| **11** | Delivery & Warranty compared in own categories | `Delivery Basis / Incoterms` (`MISMATCH`), `Delivery Lead Time` (`MISMATCH`), `Delayed Delivery Penalty` (`MISMATCH`), `Warranty Duration & Commencement` (`MATCH`), `Dispute Resolution & Legal Jurisdiction` (`MISMATCH`) | **PASS** |
| **12** | Missing values never invented | Blank PO rates/Grand Total set to `"Not found"` and classified as `NOT_SPECIFIED` (`Line Unit Rates & Total Order Value`) | **PASS** |
| **13** | Every finding has traceable source evidence | Every finding carries category, explanation, status in allowed enum, and non-null source page refs on comparisons | **PASS** |
| **14** | PDF, CSV, and JSON exports consistent | `GET /api/po-comparison/reports/{cid}/export/{pdf,csv,json}` all returned `200`, matching `comparison_id`, `overall_status`, finding counts (`27`), detected roles, and category headers | **PASS** |

Additional classification safeguard check:
- `test_low_confidence_classification_requests_confirmation`: Confirmed arbitrary misc text yields `requires_confirmation = True` and `confidence < 0.70` while preserving `upload_label`.

---

## 3. Backwards-Compatible RD-vs-PO & Full Platform Regression Coverage

All pre-existing regression suites passed alongside the Kirloskar tests:
- [`test_po_comparison.py`](file:///D:/ocrllm/backend/tests/test_po_comparison.py): `/api/po-comparison/privacy-status`, `DEMO_REQUIREMENT_DOCUMENT.pdf` vs `DEMO_PURCHASE_ORDER.pdf` (1-to-1 line mismatches, missing/extra item checks, PDF/CSV/JSON exports, `/api/po-comparison/chat`) → **`2 / 2 PASSED`**
- [`test_ocr_migration_regression.py`](file:///D:/ocrllm/backend/tests/test_ocr_migration_regression.py): `PP-StructureV3` scanned PO image extraction (`PO-2026-8812`, Pump qty `25`, rate `45000`, date `2026-12-15`, qty/rate/date mismatch checks), RAG ON/OFF, citations, SQLite persistence → **`4 / 4 PASSED`**
- [`test_grounding_accuracy.py`](file:///D:/ocrllm/backend/tests/test_grounding_accuracy.py): All 6 grounding/citation scenarios with live Ollama `llama3.2:3b` → **`6 / 6 PASSED`**
- [`test_real_ocr_suite.py`](file:///D:/ocrllm/backend/tests/test_real_ocr_suite.py), [`test_e2e_workflow.py`](file:///D:/ocrllm/backend/tests/test_e2e_workflow.py), [`test_concurrency_and_ollama.py`](file:///D:/ocrllm/backend/tests/test_concurrency_and_ollama.py), [`test_rag_retrieval.py`](file:///D:/ocrllm/backend/tests/test_rag_retrieval.py), [`test_ocr.py`](file:///D:/ocrllm/backend/tests/test_ocr.py), [`test_api.py`](file:///D:/ocrllm/backend/tests/test_api.py), [`test_documents.py`](file:///D:/ocrllm/backend/tests/test_documents.py) → **All PASSED (`33 / 33` total)**.
