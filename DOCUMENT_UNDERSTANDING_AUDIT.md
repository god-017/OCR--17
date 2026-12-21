# Document Understanding & Purchase Order Comparison Audit

**Audit Date**: 2026-12-21  
**Workspace**: `D:\ocrllm`  
**Principal Failure Case Audited**:
- Upload 1 (RD slot): `D:\ghost\Kirloskar final Offer Document M 150 A.pdf` (9 pages)
- Upload 2 (PO slot): `D:\ghost\Kirloskar PO Document.pdf` (3 pages)
- Observed Failing Output: `C:\Users\Gokulkrishnan\Downloads\PO_Comparison_CMP-20261221-201240.pdf` (`0 Matched`, `21 Mismatches`, `17 Missing in PO`, `4 Extra in PO`, `0 Needs Review`)

---

## 1. End-to-End Pipeline Inspection

### 1.1 Document Ingestion & OCR Layer
- **PO Entrypoint**: [`backend/app/routes/po_comparison.py`](file:///D:/ocrllm/backend/app/routes/po_comparison.py) (`/api/po-comparison/compare-files`) passes both uploaded byte streams unconditionally to `POExtractor.extract_document(..., document_type="requirement_document" | "purchase_order")`.
- **Extractor Path Split**: [`backend/app/services/po_extractor.py`](file:///D:/ocrllm/backend/app/services/po_extractor.py) inspects `.pdf` pages via PyMuPDF (`page.get_text("words")`), groups words into 6-pixel Y-coordinate buckets (`round(w[1] / 6.0) * 6`), and only routes to PaddleOCR `pp_structurev3` (`OCREngineRouter.run_local_ocr_normalized`) when `is_reliable_digital_pdf_text(text)` is `False`.
- **Digital PDF Gap**: Both `Kirloskar final Offer Document M 150 A.pdf` (794–2,642 text chars/page) and `Kirloskar PO Document.pdf` (1,912–5,959 text chars/page) are digital PDFs. Consequently:
  1. `structured_pages` remains **empty (`[]`)** for digital PDFs — PyMuPDF native tables (`page.find_tables()`) are completely ignored even though `Kirloskar final Offer` pages 2–3 contain structured Equipment & Specification tables and `Kirloskar PO` page 1 contains the primary PO table.
  2. Multi-column wrapped table cells (such as PO Item 1's 6-line equipment block or Offer Item 10's multi-line track specification) get broken into separate Y-bucket lines without preserving table boundaries, paragraph continuity, or cross-page sentences.
- **OCR Normalizer Status**: [`backend/app/services/ocr/normalizer.py`](file:///D:/ocrllm/backend/app/services/ocr/normalizer.py) preserves `text_blocks`, `bounding_boxes`, `confidence`, and `tables` (`OCRTable` from `pred_html` + `cell_box_list`) for scanned PDFs/images, and `_group_boxes_reading_order()` reconstructs visual rows, though it performs single-page text output without cross-page sentence stitching or section classification.

### 1.2 Document Classification & Role Detection
- **Current Behavior**: Completely absent. `POComparisonReport` and `PODocumentData` trust the frontend upload slot blindly (`"requirement_document"` vs `"purchase_order"`).
- **Impact**: `Kirloskar final Offer Document M 150 A.pdf` is actually a **Vendor Quotation / Final Offer** from `SREE SAKTHI ENGINEERING COMPANY` (`Sub : Final Offer Offer for Smart Pour - Reg..`), not an internal customer Requirement Document. Without role detection, the comparison cannot distinguish quotation exclusions/offers from internal requisitions or recognize when commercial/contractual counter-proposals apply.

### 1.3 Text Chunking & Section Segmentation
- **Notebook RAG Chunking**: `chunk_text_by_page()` in [`document_processor.py`](file:///D:/ocrllm/backend/app/services/document_processor.py) slices text every 500 chars with 80-char overlap strictly inside single-page boundaries (good for citation lookup, unsuitable for multi-line clause or cross-page paragraph assembly).
- **PO Extractor Segmentation**: `_extract_items_hybrid()` in `po_extractor.py` does **no section detection, heading tracking, clause grouping, or paragraph reconstruction**. Every individual line inside `pages_content` is tested independently for equipment keywords.

### 1.4 Ollama Prompts, Schemas & Model Responses
- **Current LLM Usage in `POExtractor`**: Only runs as an unguided single JSON array fallback when **deterministic regex produces `len(items) == 0`**, truncating to `pages_content[:3]` (`[:800]` chars/page). Because the broken substring heuristic always emits dozens of false matches on multi-page offers/POs, Ollama is never invoked on documents like Kirloskar.
- **Schema Rigidness**: [`backend/app/schemas/po_schemas.py`](file:///D:/ocrllm/backend/app/schemas/po_schemas.py) only models `PODocumentData.items: List[POExtractedItem]` with mandatory 5-field item structure (`item`, `quantity`, `specifications`, `rate`, `delivery_date`). There are no typed models for Scope Exclusions, Commercial/Payment Terms, Delivery/Freight/Insurance, Warranty Clauses, Installation/Commissioning, or Contractual/Jurisdiction Clauses.

### 1.5 Comparison Engine & Matching Logic
- **Matching**: [`backend/app/services/po_comparator.py`](file:///D:/ocrllm/backend/app/services/po_comparator.py) matches solely via flat token Jaccard similarity (`calculate_token_similarity(req_item.item, po_item.item) >= 0.70`) without semantic grouping. Because Kirloskar PO consolidates Offer items #1, #2, #3, #4, #7, #8, #9, and #10 into a single consolidated PO line item (`"SMART POURING SYSTEM OF CAPACITY 2000KG WITH 2NOS 2000KG AUTO POURING LADLES & COVERS (...)"`), token Jaccard fails to discover the 1-to-many / composite equipment relationship.
- **Unrelated Category Collision**: Every unmatched text line is unconditionally categorized as `MISSING IN PO` or `EXTRA IN PO` equipment, forcing legal terms, exclusions, and warranty sentences into the procurement item table.

### 1.6 Report Generation & Frontend Rendering
- **Exporters** ([`po_exporter.py`](file:///D:/ocrllm/backend/app/services/po_exporter.py)) & **Frontend** ([`POComparisonView.tsx`](file:///D:/ocrllm/frontend/src/components/POComparisonView.tsx)) hardcode KPI cards (`Matched Items`, `Mismatched Items`, `Missing in PO`, `Needs Manual Review`) and force every row into a 5-row subtable (`Item`, `Quantity`, `Specifications`, `Rate`, `Delivery Date`).

---

## 2. Exact Failure Modes Observed in `PO_Comparison_CMP-20261221-201240.pdf`

| Failure Category | Root Cause in Code | Concrete Failing Evidence from Kirloskar Run |
|---|---|---|
| **1. Wrapped lines / paragraphs become independent items** | `po_extractor.py` splits raw text on `\n` (6px Y-buckets) and evaluates every line independently without paragraph or clause merging. | Offer Warranty sentence *"This Warranty is not valid for fast wearing items like Rubber seals , gaskets trade brought out items"* (Item 2) and its continuation *"like motors, gear boxes, bearings, valves , electrical components , magnets, cylinders, liner Etc."* (Item 3) became two separate missing equipment items. Exclusion Clause 6 split into Items 7, 8, and 9; Clause 11 split into Items 15, 16, and 17. |
| **2. Keyword substring match hits legal/exclusion prose** | `_extract_items_hybrid()` checks `any(kw in lower_line for kw in ["pump", "valve", "motor", "cylinder", "gasket", "steel", "unit", "switch", "cable", ...])` as an unanchored substring check across prose. | Matches triggered on `"gaskets"`, `"motors/valves/cylinders"`, `"Steel work"`, `"Sumps and pumps"`, `"switch(es)"`, `"cables"`, `"unit"` (or embedded substrings), classifying warranty exclusions, civil exclusions, and PO ethics/environmental clauses as procurement equipment! |
| **3. Clause numbers & legal durations mistaken for `Quantity`** | `cand_qty` in `_extract_items_hybrid()` extracts any standalone integer `<= 500` not in a hardcoded blocklist. | `"(120) days, the parties shall settle the problem..."` (p.7 Force Majeure) became **`Quantity = 120`** (Item 4). Exclusion clauses `2.`, `4.`, `6.`, `8.`, `10.`, `11.` became **`Quantity = 2, 4, 6, 8, 10, 11`**. PO Annexure clauses `17)`, `18)`, `21)`, and `B-18)` became **`Quantity = 17, 18, 21, 18`** (Items 18–21). |
| **4. Cross-page sentence breaks** | Page loop processes each page separately (`pages_content`), cutting multi-page clauses (e.g., Offer Inspection p.4→p.5, Offer Exclusions p.8→p.9). | Sentences split at page footer/header boundary produce fragmented trailing lines such as Item 15–17 across p.9. |
| **5. One-sided PO Annexure legal clauses become `EXTRA IN PO`** | Any unmatched item in `po_data.items` is emitted as `"EXTRA IN PO"` (`total_mismatched += 1`). | Kirloskar PO Annexure Clauses `17)`, `18)`, `21)` (anti-bribery, environmental Code of Conduct, Whistleblower/Ethics policy) were reported as 4 unrequested PO equipment items. |
| **6. Composite PO item vs itemized Offer** | `POComparator` only supports 1-to-1 line similarity without semantic bundling/component discovery. | Offer Items #1–#4, #7–#10 (all listed inside the Offer equipment table on pages 2–3) are explicitly summarized inside Kirloskar PO Line Item 1, yet received `0 Matched`. |
| **7. Commercial, Delivery, Warranty & Jurisdiction terms ignored or distorted** | Comparator ignores document-level terms (`30% ABG + 70% PI` vs `20% Adv ABG + 70% Prof Inv + 10% Compl & PBG`; `Ex-works SSEC Coimbatore` vs `EX - KFIL WORKS`; `Packing 2% extra` vs `No packing allowed`; `Coimbatore Arbitration` vs `Koppal Court`). | Real high-impact commercial/legal discrepancies were completely missed while 21 false clause/fragment mismatches filled the report. |

---

## 3. Audit Conclusion & Redesign Target

To satisfy all requirements cleanly while preserving backwards compatibility for existing RD-vs-PO tests:
1. Introduce **Content-Based Document Classification** (distinguishing `Vendor Quotation / Final Offer`, `Purchase Order`, `Internal Requirement Document`, `Technical Specification`, `Bill of Materials`, `Proforma Invoice`, `Commercial Agreement`, `General Terms & Conditions`, etc.) while keeping the user's upload slot labels intact.
2. Replace flat keyword line scanning with **Structure-Aware Document Segmentation**:
   - Extract both digital PyMuPDF tables (`find_tables()`) and scanned `PP-StructureV3` tables.
   - Strip repeating headers/footers/GST/page numbers (`Page X of Y`), reconstruct cross-page broken sentences, group numbered clauses (`1.`, `17)`, `(a)`), associate headings with child clauses, and separate segments cleanly into semantic categories (**Header/Metadata**, **Technical Line Items / Specs**, **Scope of Supply & Exclusions**, **Commercial Terms**, **Delivery & Logistics**, **Warranty**, **Installation & Commissioning**, **Contractual/Legal Clauses**).
   - Never treat clause numbers, percentages, durations (`120 days`), notice windows (`8 days`, `14 days`), or warranty periods (`12 months`) as item quantities.
3. Build an **Adaptive Semantic Comparison & Relationship Discovery Engine**:
   - Semantic equipment matching (including composite PO bundle matching `"SMART POUR 2000KG"` + sub-items <-> `"SMART POURING SYSTEM OF CAPACITY 2000KG WITH ..."` + unit normalization `"2 Nos"` <-> `"2NOS"`, `"One"`, `"Two numbers"` + Ollama verification where helpful).
   - Category-specific comparison schemas for **Technical Scope**, **Commercial Terms**, **Delivery & Transportation**, **Warranty**, **Installation & Commissioning**, and **Contractual Conditions** with the full redesign status set (`MATCH`, `MISMATCH`, `MISSING`, `EXTRA`, `RELATED`, `NOT_COMPARABLE`, `NEEDS_REVIEW`, `NOT_SPECIFIED`).
   - Preserve 100% traceable source evidence, page numbers, normalized interpretation, confidence, and clean backwards-compatible fields on `POComparisonReport` so existing exports and regression tests continue functioning cleanly.
4. Upgrade **Report Exporters (PDF/CSV/JSON)** and **React UI (`POComparisonView.tsx`)** to render adaptive category sections dynamically without forcing legal clauses into `Item / Qty / Spec / Rate / Date` tables.
