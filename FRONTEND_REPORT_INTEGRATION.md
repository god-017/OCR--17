# Frontend Report Integration

## 1. TypeScript Contract (`frontend/src/types/index.ts`)

Added strict interfaces matching the backend Pydantic `HumanComparisonReport` schema on `POComparisonReport`:

- `DocumentMetadataSummary` (`source_doc_id`, `document_name`, `upload_label`, `detected_type`, `classification_confidence`, `requires_confirmation`, `document_number`, `document_date`, `page_count`, `vendor_name`, `buyer_name`)
- `StructuredComparisonRow` (`row_id`, `comparison_field`, `category`, `doc_a_value`, `doc_b_value`, `status`, `explanation`, `doc_a_source_doc`, `doc_a_page`, `doc_a_source_text`, `doc_a_normalized`, `doc_b_source_doc`, `doc_b_page`, `doc_b_source_text`, `doc_b_normalized`, `confidence`)
- `ContractualDifferenceEntry` (`clause_id`, `clause_title`, `doc_a_summary`, `doc_b_summary`, `finding`, `explanation`, page/evidence fields, `confidence`)
- `PendingVerificationItem` (`item_id`, `topic`, `status`, `affected_document`, `page_number`, `source_text`, `reason`)
- `OverallInitialStatus` (`technical_scope_assessment`, `commercial_terms_assessment`, `pending_verification_assessment`, `overall_conclusion`)
- `HumanComparisonReport` & optional `POComparisonReport.structured_report`

## 2. Dynamic React UI (`frontend/src/components/POComparisonView.tsx`)

- **Upload Experience**: Generic upload cards (`Document A — Offer / Requirement` and `Document B — Purchase Order`) supporting PDF (scanned/text), DOCX, PNG, JPG, and TIFF with strict local-processing indicator (`LOCAL PROCESSING — PaddleOCR & Llama 3.2 3B stay strictly on-device.`).
- **Executive 5-Section Report Presentation**:
  - Navigation tabs: `Full 5-Section Report` (default), `1. Technical`, `2. Commercial`, `3. Contractual`, `4. Unverified`, `5. Overall Status`, and `Line Items` (legacy matrix preserved).
  - **Report Header**: Title (`Vendor Quotation / Final Offer vs Purchase Order`), status banner (`Documents received — Initial comparison completed`), detected roles + confidence percentages, Document A & B numbers, dates, page counts, and low-confidence confirmation alert when `requires_confirmation === true`.
  - **Section 1 & Section 2 Dynamic Tables**: Render `Comparison Field / Field`, `Document A` (with `p.X` badge), `Document B` (with `p.X` badge), `Result / Finding` pill badge (`MATCH`, `MISMATCH`, `REVIEW`, `MISSING`, `EXTRA`, `RELATED`, `NOT_SPECIFIED`, `NOT_COMPARABLE`), confidence score, `Explanation`, and interactive `Inspect source evidence` accordion displaying verbatim `doc_a_source_text` / `doc_b_source_text`.
  - **Section 3 Contractual Clause Cards**: Renders `A.`, `B.`, `C.`, ... clauses with side-by-side summaries, `p.X` badges, practical difference explanations, and `View verbatim clause` toggles.
  - **Section 4 Verification Gaps**: Highlights `NOT AVAILABLE`, `NEEDS REVIEW`, and `NOT SPECIFIED` items with affected document, source page badge, reason, and quoted evidence.
  - **Section 5 Overall Initial Status**: Displays 3 distinct status cards (**Technical scope**, **Commercial terms**, **Pending verification**) and the **Overall Conclusion** panel above the mandatory human approval disclaimer.
- **Exports & PO Chat**: Export links for PDF, CSV, and JSON alongside the persistent bottom **PO Comparison Assistant** backed by `POST /api/po-comparison/chat`.

## 3. Build, Server & Browser Verification Distinction

- **Unit Test**: N/A (TypeScript static compilation + React bundle verification performed via `npm run build`).
- **Backend API**: Verified live FastAPI schema serialization from `POST /api/po-comparison/compare-files` matches TypeScript contracts cleanly.
- **Actual Frontend Result**:
  - `cd D:\ocrllm\frontend; npm run build` (`tsc && vite build`) exited with code `0` in `1.99s`, transforming `1491` modules (`dist/assets/index-DeiKBPAj.js` `275.08 kB`, `dist/assets/index-DSq46bOP.css` `51.17 kB`).
  - Live Vite dev server (`http://127.0.0.1:5173/`) returned HTTP `200` (`len: 750`).
  - **Known Host Limitation**: Interactive browser DOM automation via the `chrome_devtools` MCP (`browser` subagent) was attempted against `http://127.0.0.1:5173/` and returned blocked because Google Chrome remote debugging was not enabled on the host (`DevToolsActivePort` missing). Live visual click-through in Chrome remains to be checked when Chrome remote debugging is enabled.
- **Actual Document Comparison Result**: Exported A4 PDF (`live_kirloskar_export.pdf`, 6 pages, `87,812` bytes) was rendered and visually inspected page-by-page (pages 1–6) confirming complete text wrapping and visual presentation of Sections 1–5.
