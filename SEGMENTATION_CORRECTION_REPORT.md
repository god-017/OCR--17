# Structure-Aware Document Segmentation & Paragraph Reconstruction Report

**Date**: 2026-12-21  
**Workspace**: `D:\ocrllm`  
**Core Implementation**: [`backend/app/services/doc_understanding.py`](file:///D:/ocrllm/backend/app/services/doc_understanding.py), [`backend/app/services/po_extractor.py`](file:///D:/ocrllm/backend/app/services/po_extractor.py)

---

## 1. Segmentation Architecture Overview

Instead of running flat keyword substring matching over raw line splits (`\n`), the ingestion pipeline now parses every PDF/DOCX/Image document into structured tables, spatial layout regions, and semantically typed `DocumentSegment` objects:

1. **Digital Native Table + Borderless ERP Table Extraction**:
   - **Bordered Tables**: `extract_digital_pdf_page()` extracts PyMuPDF `find_tables()` grids and refines cell spacing via `page.get_text("words", clip=cell_rect)` so multi-line descriptions keep clean word boundaries.
   - **Borderless ERP PO Tables**: `_extract_borderless_table_from_words()` detects ERP columnar header bands (e.g., `Sl. No. | MATERIAL | UOM | QUANTITY | RATE | VALUE | DELIVERY SCHEDULE`) while strictly rejecting prose sentences (`len(row_ws) > 10`, clause numbers `^\d{1,2}\s*[\.\)]`, legal verbs like `shall`, `must`, `unless`, `supplied`). It assigns every word below the header into exact column X-bounds and merges multi-line descriptions cleanly.
   - **Table Isolation**: Prose extraction clips strictly outside `table_bboxes` so line-item rows are never re-parsed as loose paragraphs.
   - **Multi-Page Continuation Tables**: `POExtractor._extract_from_tables_across_pages()` carries `col_map` across page boundaries (e.g., Offer Page 2 Items #1–#4 continuing onto Offer Page 3 Items #5–#10 without repeated headers).
   - **Specification vs Procurement Table Separation**: Key-value machine tables (`Moulding Machine Specifications | Customer Specification`) are stored in `PODocumentData.technical_specs` (`12` parameters) instead of being misread as purchasable items.

2. **Two-Column Footer & Clause-Number Pairing**:
   - In PO footer zones containing side-by-side key-value forms (`FOB`, `Carrier`, `Terms of Payment`, `Note to Vendor` on Left vs `Insurance By`, `Mode of Delivery`, `Freight` on Right), words are partitioned across the vertical midline (`width * 0.51`) and paired within each label's Y-window so left-column `Terms of Payment : 20% Adv ABG, 70% Prof Inv, 10% Compl & PBG` never merges into right-column `Freight : Paid`.
   - Outside tables, `page.get_text("words")` rows pair left-column clause markers (`1)`, `2)`, ..., `24)`, `2.`) horizontally with their paragraph bodies rather than separating numbers into a distinct PyMuPDF block.

3. **Running Header/Footer Stripping & Cross-Page Sentence Stitching**:
   - `_strip_running_headers_and_footers()` strips repeating page banners (`GST NO : ...`, company addresses, `Computer generated document...`, `Page X of Y`).
   - `reconstruct_paragraphs_and_segments()` attaches bare clause numbers (`"2."`, `"17)"`) to their following clause text, propagates section headings (`TERMS AND CONDITIONS`, `Warranty`, `Force Majeure`, `EXCLUSIONS`, `Annexure – General Terms and conditions`) across pages, and stitches sentences broken across page boundaries when the trailing line ends without terminal punctuation and the next page opens with a continuation.
   - **Verified Stitch on Kirloskar Offer**: `source_page=4, end_page=5` seamlessly reconstructed `"SSEC will give 8 days advance intimation for inspection of the equipment once they are ready. Customer should depute their authorized representative for inspecting the goods. If inspection is not carried out within 8 days notice period, then it is treated that the goods are cleared without inspection and we shall give our inspection certificate."`

---

## 2. Segment Category & Quantity Safeguards

| Segment Category | Assigned Elements | Safeguard Enforced |
|---|---|---|
| `HEADER_METADATA` | GST/PAN/CIN numbers, Order No, Date, Buyer/Vendor addresses | Excluded from `gst`/`igst` tax triggers and item lists |
| `TECHNICAL_LINE_ITEM` | Equipment/deliverable rows from structured item tables | Exact numeric/unit parsing; `'AS Per our Layout'` / `'Included'` preserved cleanly |
| `TECHNICAL_SPECIFICATION` | Customer Moulding Machine Specs (`12` params on Offer P.2) | Stored in `technical_specs`; not compared as missing PO items |
| `SCOPE_OF_SUPPLY` | Vendor `EXCLUSIONS` clauses `1.`–`13.` (P.8–P.9) | Never matched by item keywords; clause numbers preserved in `clause_number` |
| `COMMERCIAL_TERMS` | Payment milestones, Packing `2% Extra`, Price Variation, GST/IGST | Payment % parsed from milestone clauses, excluding overdue `@ 3%` interest |
| `DELIVERY_TERMS` | Delivery `12 Weeks`, `Ex-Works`, `EX - KFIL WORKS`, Transport, `1%/mo` LD | Durations stored as `delivery_weeks`, never `quantity` |
| `WARRANTY_TERMS` | `12 months after dispatch`, Rubber seal/gasket & bought-out exclusions | Warranty months & exclusions captured cleanly; never treated as missing spares |
| `INSTALLATION_COMMISSIONING` | `Erection charge Nil`, `User Training - for 7 Days`, PO `INCLUDED IN BASIC` | Cross-referenced against Offer P.9 Excl #13 |
| `CONTRACTUAL_CLAUSES` | Force Majeure (`(120) days`), Arbitration vs Koppal Court, Ethics/Compliance | `120` preserved in `structured_fields["contractual_duration_days"]`, NEVER `quantity` |

### Measured Kirloskar Segmentation Counts
- **Kirloskar Final Offer M 150 A (`9` pages)**: `{'OTHER': 6, 'HEADER_METADATA': 2, 'SCOPE_OF_SUPPLY': 15, 'TECHNICAL_SPECIFICATION': 2, 'COMMERCIAL_TERMS': 8, 'DELIVERY_TERMS': 4, 'INSTALLATION_COMMISSIONING': 5, 'WARRANTY_TERMS': 3, 'CONTRACTUAL_CLAUSES': 8, 'TECHNICAL_LINE_ITEM': 10}`, plus `TECH SPECS: 12`, `ITEMS: 10`, `CROSS-PAGE STITCHED (P.4→P.5)`.
- **Kirloskar PO Document (`3` pages)**: `{'OTHER': 31, 'HEADER_METADATA': 2, 'DELIVERY_TERMS': 9, 'COMMERCIAL_TERMS': 3, 'WARRANTY_TERMS': 1, 'CONTRACTUAL_CLAUSES': 10, 'TECHNICAL_LINE_ITEM': 1}`, **`ITEMS: 1`**.
