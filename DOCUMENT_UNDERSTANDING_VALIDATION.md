# Document Understanding & Segmentation Validation

## 1. Audited & Fixed Failure Modes

Prior to this upgrade, clause numbers (`2.`), duration phrases (`120 days`), and exclusion lists could leak into procurement line items or break across page boundaries. The following deterministic safeguards were implemented and verified in `backend/app/services/doc_understanding.py` and `backend/app/services/po_extractor.py`:

1. **Cross-Page Paragraph Reconstruction (`reconstruct_paragraphs_and_segments`)**:
   - Strips repeating page headers/footers before merging paragraphs across page breaks.
   - Records both `source_page` and `end_page` when sentences wrap across pages (verified on Kirloskar Offer page 4 -> page 5: `"not carried out within 8 days"`).
2. **Borderless ERP Table & Side-by-Side Footer Parsing (`extract_digital_pdf_page`)**:
   - Detects borderless column headers (`Sl. No.`, `Item`, `Qty`, `Unit Rate`, `Delivery Date`, etc.) using word X/Y coordinates when explicit PDF grid borders are absent.
   - Prioritizes `"Unit Rate"` / `"Rate"` before `"Unit"` / `"UOM"` so rate columns are never misread as units of measurement.
   - Separates 2-column footer metadata forms without merging unrelated commercial blocks.
3. **Strict Clause vs Quantity Isolation**:
   - Leading clause numbers (`2. Any Steel work...`) and durations (`(120) days`) are tagged in `structured_fields` (`clause_number`, `contractual_duration_days`) and routed to `CONTRACTUAL_CLAUSES` / `SCOPE_OF_SUPPLY` / `WARRANTY_TERMS` — never extracted into `POExtractedItem.quantity`.
   - Warranty exclusions (`rubber seals`, `gaskets`, `bought out items`) are classified as `WARRANTY_TERMS`.
4. **Domain-Agnostic Line Item Detection**:
   - Labeled procurement lines (e.g., `1. Rack Server Node R760 | Qty: 8 Nos | Rate: 9500 | Delivery: 2026-10-15`) are explicitly classified as `TECHNICAL_ITEM` in `_infer_segment_category` prior to delivery keyword matching, enabling non-manufacturing domains (IT hardware, USD currency, CIF/DDP Incoterms) to parse accurately without closed noun lists.
5. **External Document Reference Extraction (`_extract_referenced_documents`)**:
   - Captures explicit missing external references (`TERMS AS PER LOI`, `AS Per our Layout`) while filtering out generic boilerplate prose (`"as per government..."`).

## 2. Document Role Classification Results

| Document Pair | Slot Label | Detected Role | Confidence | Confirmation Needed |
|---|---|---|---|---|
| `Kirloskar final Offer Document M 150 A.pdf` (9 pp) | Requirement / Reference Upload Slot | `Vendor Quotation / Final Offer` | 99% | No |
| `Kirloskar PO Document.pdf` (3 pp) | Purchase Order Upload Slot | `Purchase Order` | 99% | No |
| Synthetic ambiguous note (`misc_notes.txt`) | Upload Slot 1 (RD) | `Other / Unknown` | < 70% | Yes (`requires_confirmation = True`) |
| `apex_it_quotation.pdf` (2 pp) | Requirement / Reference Upload Slot | `Vendor Quotation / Final Offer` | >= 85% | No |
| `meridian_it_po.pdf` (2 pp) | Purchase Order Upload Slot | `Purchase Order` | >= 85% | No |

## 3. Verification Distinction

- **Unit Test**: Verified in `backend/tests/test_kirloskar_understanding.py` (`test_kirloskar_all_14_mandatory_criteria`, `test_non_kirloskar_demo_pair_five_section_report`, `test_non_kirloskar_it_server_usd_cif_pair`, `test_low_confidence_classification_requests_confirmation`).
- **Backend API**: Verified via `POST /api/po-comparison/compare-files` on live Uvicorn (`127.0.0.1:8765`).
- **Actual Frontend**: Verified React TypeScript compilation (`tsc && vite build`) and HTTP serving on `127.0.0.1:5173`; live Chrome DevTools automation was blocked because Chrome remote debugging was unavailable on the host (`DevToolsActivePort` missing).
- **Actual Document Comparison**: Verified zero fake clause items (`total_extra_in_po == 0`), `"120"` not in item quantities, 10 Offer items + 1 consolidated PO item extracted cleanly on Kirloskar, and 2 IT items extracted cleanly with `USD` currency on the IT hardware pair.
