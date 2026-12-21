# OpenNotebook AI — Comparison Report Architecture

## 1. Design Principles

The upgraded Purchase Order Comparison engine in `D:\ocrllm` implements a **general, document-driven, 100% local procurement comparison architecture**:

- **Zero Company/Product Hardcoding**: No company names, vendor codes, cities, or equipment strings (such as Kirloskar, SSEC, Smart Pour, or Koppal) are hardcoded in extraction, segmentation, matching, or reporting modules (`doc_understanding.py`, `po_extractor.py`, `po_comparator.py`).
- **Four-Stage Pipeline Separation**:
  1. **Extraction & Layout Layer (PaddleOCR 3.x + PyMuPDF)**: Extracts native PDF text, bordered tables, borderless ERP word-coordinate tables, multi-column footer forms, and scanned/image pages using local `PP-OCRv6` / `PP-StructureV3`.
  2. **Document Understanding Layer (`backend/app/services/doc_understanding.py`)**: Classifies document role (`Vendor Quotation / Final Offer`, `Purchase Order`, `Internal Requirement Document`, `Commercial Agreement`, etc.), strips repeating running headers/footers, stitches cross-page broken sentences (`source_page` + `end_page`), and segments content into typed sections (`TECHNICAL_ITEM`, `SCOPE_OF_SUPPLY`, `COMMERCIAL_TERMS`, `DELIVERY_TERMS`, `WARRANTY_TERMS`, `INSTALLATION_COMMISSIONING`, `CONTRACTUAL_CLAUSES`, `HEADER_METADATA`).
  3. **Structured Fact & Item Extraction (`backend/app/services/po_extractor.py`)**: Parses procurement tables and labeled line items across arbitrary industries and currencies (`INR`, `USD`, `EUR`, `GBP`, etc.), detects composite PO bundles vs itemized quotation lines, extracts structured commercial/delivery/warranty/contractual facts, and tracks external referenced documents (`LOI`, layout drawings, external schedules). Never invents blank prices or totals.
  4. **Hybrid Semantic + Deterministic Comparison Engine (`backend/app/services/po_comparator.py`)**: Optionally invokes local Ollama (`llama3.2:3b`) via `compare_async()` for ambiguous item/bundle semantic mapping while keeping all numerical, percentage, currency, date, and status verdicts deterministic in Python.

## 2. Canonical Schema (`backend/app/schemas/po_schemas.py`)

`POComparisonReport` carries both backwards-compatible fields (`items`, `findings`, `status_counts`, `category_counts`, `executive_summary`) and the executive 5-section `structured_report: Optional[HumanComparisonReport]`:

- **Report Header (`DocumentMetadataSummary`)**: `title`, `status_banner`, `document_a`, `document_b` (each preserving `source_doc_id`, `document_name`, `upload_label`, `detected_type`, `classification_confidence`, `requires_confirmation`, `document_number`, `document_date`, `page_count`, `vendor_name`, `buyer_name`).
- **Section 1 — Technical and Item Comparison (`technical_comparison: List[StructuredComparisonRow]`)**: Dynamically discovered rows covering primary equipment, bundled components, drawings, manuals, training, installation/commissioning, technical baseline parameters, and scope exclusions. Uses statuses `MATCH`, `MISMATCH`, `REVIEW`, `MISSING`, `EXTRA`, `RELATED`, `NOT_SPECIFIED`.
- **Section 2 — Important Commercial Differences (`commercial_differences: List[StructuredComparisonRow]`)**: Payment terms & milestones, advance payment & ABG, completion/PBG retention, packing & forwarding, price escalation/variation, taxes & duties, currency, unit prices & order totals, validity period, delivery basis/Incoterms, transportation & freight, transit insurance, and warranty period. Uses `MATCH`, `MISMATCH`, `REVIEW`, `NOT_SPECIFIED`, `NOT_COMPARABLE`.
- **Section 3 — Additional Contractual Differences (`contractual_differences: List[ContractualDifferenceEntry]`)**: Separate clause-by-clause entries (`A.`, `B.`, `C.`, ...) for Liquidated Damages/Delivery Penalties, Dispute Resolution & Jurisdiction, Force Majeure, Warranty Exclusions, Inspection & Acceptance, Cancellation/Termination, Liability/Indemnity, IP/Confidentiality, and Buyer Compliance Annexures.
- **Section 4 — Information That Cannot Yet Be Verified (`unverified_information: List[PendingVerificationItem]`)**: Blank unit prices/totals (`NOT AVAILABLE`), missing external references (`LOI`, layout drawings), unspecified insurance/validity (`NOT SPECIFIED`), and ambiguous scope boundaries (`NEEDS REVIEW`).
- **Section 5 — Overall Initial Status (`overall_initial_status: OverallInitialStatus`)**: Dynamic synthesis of **Technical scope**, **Commercial terms**, **Pending verification**, and **Overall conclusion** strictly computed from real findings.

## 3. Unified Export & API Pipeline

- **FastAPI Route (`backend/app/routes/po_comparison.py`)**: `POST /api/po-comparison/compare-files` executes `await POComparator.compare_async(...)`; `GET /api/po-comparison/reports/{comparison_id}/export/{pdf|csv|json}` exports synchronized representations via `POExporter`; `POST /api/po-comparison/chat` serializes the 5-section report concisely (`_format_report_for_chat`) for local Ollama `llama3.2:3b` Q&A.
- **Exporter (`backend/app/services/po_exporter.py`)**: `export_pdf` (6-page wrapped A4 report using PyMuPDF Helvetica with Latin-1 safe punctuation normalization), `export_csv`, and `export_json` all serialize identical counts, statuses, page references, and evidence across Sections 1–5.

## 4. Test Distinction Summary

| Verification Layer | Execution Method | Result Summary |
|---|---|---|
| Unit & Regression Suite | `pytest D:\ocrllm\backend\tests -v` | 35 total backend tests (executed after code edits; latest run results recorded in `FINAL_IMPLEMENTATION_REPORT.md`) |
| Backend HTTP API | Live Uvicorn `127.0.0.1:8765` (`/compare-files`, `/export/*`, `/chat`) | Verified HTTP 200 across Kirloskar pair, Demo pair, PDF/CSV/JSON downloads, and live Ollama `llama3.2:3b` chat |
| Frontend Build & Server | `tsc && vite build` + Vite dev server (`127.0.0.1:5173`) | Production bundle compiled (`0` errors); HTTP 200 served on port 5173; interactive Chrome MCP blocked due to missing `DevToolsActivePort` on host |
| Real Document Pairs | Kirloskar Offer/PO + Demo RD/PO + Synthetic IT USD Quotation/PO | All 3 distinct document pairs produced grounded, zero-hardcoding 5-section reports |
