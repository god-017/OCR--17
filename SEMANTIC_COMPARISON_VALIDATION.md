# Semantic Comparison Validation Report

## 1. General Semantic & Deterministic Comparison Rules

`POComparator` (`backend/app/services/po_comparator.py`) separates semantic alignment from Python arithmetic and legal clause classification:

- **Composite Bundle Matching (`_match_against_composite_bundle`)**: When Document A itemizes system components and Document B consolidates them into a single turnkey PO line description, Python token-overlap + optional local Ollama `llama3.2:3b` semantic mapping aligns items accurately without false `MISSING` verdicts:
  - Equipment items present inside the PO description resolve to `MATCH` or `RELATED` (e.g., `"SMART POUR 2000KG"`, `"2000 kg Auto pouring Ladle"`, `"Drawing for 2000 kg ladle former"`, `"Centralised automatic lubrication system"`, `"Optical pyrometer"` -> `MATCH`; `"User Training"` / `"Auto-loading and unloading Ladle Handling"` -> `RELATED`).
  - Functionally nuanced assemblies (`"Auto pour track line"` with unspecified dimensions/layout) escalate cleanly to `REVIEW`.
  - Deliverables not named in the PO (`"Hard copy of the Instruction and Maintenance Manual Book"`) surface as `MISSING` rather than hidden.
- **Commercial Terms Normalization**:
  - Splits composite payment clauses into full milestone sequences (`Payment Terms & Milestones`), `Advance Payment & ABG` (`30.0%` vs `20.0%` -> `MISMATCH`), and `Completion / PBG Retention Milestone` (`10% Compl & PBG` -> `MISMATCH`).
  - Compares `Delivery Basis / Incoterms`, `Packing & Forwarding Charges`, `Price Escalation / Variation`, `Taxes & Duties`, `Currency`, `Unit Prices & Total Order Value`, `Offer Validity Period`, `Transportation & Freight`, `Transit Insurance Responsibility`, and `Warranty Period & Commencement` independently.
  - Blank unit prices and missing order totals strictly report `NOT_SPECIFIED` (`Unit Prices & Total Order Value` -> `NOT AVAILABLE` in Section 4) and are never calculated or hallucinated.
- **Contractual Separation**:
  - Liquidated damages/delivery penalties, dispute forum (`Arbitration at Coimbatore` vs `Court Jurisdiction at Koppal`), force majeure, warranty exclusions, inspection/acceptance, cancellation/termination charges, and 10 PO compliance annexures appear exclusively in **Section 3 — Additional Contractual Differences**, never as procurement items.

## 2. Multi-Domain Comparison Validation (3 Distinct Pairs)

To verify zero domain or company hardcoding, the engine was tested across three completely different procurement scenarios:

1. **Industrial Capital Equipment (Kirloskar Pair)**:
   - `Kirloskar final Offer Document M 150 A.pdf` (9 pp) vs `Kirloskar PO Document.pdf` (3 pp).
   - Generated `13` Technical rows, `13` Commercial rows, `7` Contractual clause analyses, `11` Unverified items (`Currency`, `Unit Prices`, `Offer Validity Period`, `Transportation & Freight`, `Transit Insurance Responsibility`, `Referenced Document: TERMS AS PER LOI`, `Referenced Document: AS Per our Layout`, `Manual Book`, `Auto pour track line`, `Installation & Commissioning`, `Scope Exclusions`), and dynamic Section 5 verdict (`MISMATCH`).
2. **Standard Procurement Demo Pair (`DEMO_REQUIREMENT_DOCUMENT.pdf` vs `DEMO_PURCHASE_ORDER.pdf`)**:
   - Generated `5` Technical rows, `3` Commercial rows, `0` Contractual differences, `3` Unverified items, overall status `MISMATCH`, with zero references to Kirloskar/SSEC/Smart Pour in serialized JSON output.
3. **Enterprise IT Server Hardware Quotation vs PO (`apex_it_quotation.pdf` vs `meridian_it_po.pdf`, USD / CIF Singapore vs DDP Bengaluru)**:
   - Correctly detected `USD` currency in both documents, extracted both IT hardware line items (Qty `8 vs 6`, Rate `9500 vs 9200`), flagged quantity/rate/payment (`30%/70%` vs `20%/70%/10%`)/warranty (`36m vs 24m`) mismatches (`>= 2` mismatches), populated Section 1 (>= 2 rows) and Section 2 (>= 4 rows), exported valid PDF (`> 4000` bytes), and contained zero Kirloskar strings.

## 3. Verification Distinction

- **Unit Test**: Covered by `backend/tests/test_kirloskar_understanding.py` and `backend/tests/test_po_comparison.py`.
- **Backend API**: Executed over live Uvicorn `http://127.0.0.1:8765/api/po-comparison/compare-files` and `/api/po-comparison/chat`.
- **Actual Frontend**: `POComparisonView.tsx` consumes `report.structured_report` directly via TypeScript interfaces in `frontend/src/types/index.ts`; Chrome browser click-through was blocked by missing `DevToolsActivePort`.
- **Actual Document Comparison**: All counts above were measured directly from tool outputs on real PDF uploads.
