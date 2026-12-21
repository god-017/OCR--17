# Adaptive Semantic Comparison & Relationship Discovery Report

**Date**: 2026-12-21  
**Implementation Files**:
- [`backend/app/schemas/po_schemas.py`](file:///D:/ocrllm/backend/app/schemas/po_schemas.py)
- [`backend/app/services/doc_understanding.py`](file:///D:/ocrllm/backend/app/services/doc_understanding.py)
- [`backend/app/services/po_comparator.py`](file:///D:/ocrllm/backend/app/services/po_comparator.py)
- [`backend/app/services/po_exporter.py`](file:///D:/ocrllm/backend/app/services/po_exporter.py)

---

## 1. Content-Based Document Classification (`classify_document`)

Instead of assuming Upload Slot 1 is always an internal Requirement Document, `classify_document()` evaluates multi-signal structural and lexical patterns (plus local Ollama verification when heuristic margins are tight or uncertain), while keeping the user's upload label in `upload_label`:

| Document Tested | Upload Slot Label | Detected Role | Confidence | Confirmation Prompt |
|---|---|---|---:|---|
| `Kirloskar final Offer Document M 150 A.pdf` | `Requirement / Reference Upload Slot` | **`Vendor Quotation / Final Offer`** | `0.99` | `False` |
| `Kirloskar PO Document.pdf` | `Purchase Order Upload Slot` | **`Purchase Order`** | `0.99` | `False` |
| `misc_notes.txt` (unclassified synthetic note) | `Upload Slot 1 (RD)` | `Other / Unknown` | `0.25` | **`True`** (`< 0.70`) |

---

## 2. Semantic Relationship Discovery (`_match_against_composite_po`)

Standard POs frequently bundle equipment sub-assemblies offered in itemized vendor quotations into a single CAPEX PO line item. `POComparator` discovers both **1-to-1 line relationships** (with domain normalization: `"2Nos"` ↔ `"2 units"`, `"Two numbers"` ↔ `"2"`, `"Pour"` ↔ `"Pouring"`, `"Centralised"` ↔ `"Centralized"`) AND **composite bundled scope containment**:

- On the Kirloskar pair, PO Sl. No. 1 (`SMART POURING SYSTEM OF CAPACITY 2000KG WITH 2NOS 2000KG AUTO POURING LADLES & COVERS (DRAWING FOR LADLE FORMER ,CENTRALISED LUBRICATION SYSTEM, OPTICAL PYROMETER,METAL STREAM INOCULATION, TRACK LINE & ROLLER CONVEYOR FOR LADLE EXTENSION)`) automatically matched **8 of 10** itemized Offer equipment lines:
  - `SMART POUR 2000KG` → `MATCH` (`0.96`, `bundle_included`)
  - `2000 kg Auto pouring Ladle and Auto pouring ladle cover.` (`Qty: 2`) → `MATCH` (`0.90`, `Sub-quantity 2 Nos explicitly confirmed in PO bundle`)
  - `Drawing for 2000 kg ladle former` → `MATCH` (`0.90`, `bundle_included`)
  - `Centralised automatic lubrication system` → `MATCH` (`0.96`, `bundle_included`)
  - `Optical pyrometer for continuous measurement of metal temperature` → `MATCH` (`0.90`, `bundle_included`)
  - `Automatic metal stream Inoculation addition system with screw feeder` → `RELATED` (`0.86`, `bundle_included`)
  - `Auto-loading and unloading Ladle Handling roller conveyor system` → `RELATED` (`0.84`, `bundle_included`)
  - `SSEC – Auto pour track line ... Precision ± 10mm` (`AS Per our Layout`) → `NEEDS_REVIEW` (`0.88`, confirms track line bundled; flags encoder spec/layout verification)
- Cross-section semantic matching:
  - Offer Item #6 `User Training - for 7 Days` matched PO P.1 Note `INSTALLATION AND TRAINING IS INCLUDED IN BASIC` → `RELATED` (`0.90`, `"Installation & Commissioning"`).
  - Offer Item #5 `Hard copy of the Instruction and Maintenance Manual Book` cleanly flagged as `MISSING` (`0.88`, `"Confirm deliverable obligation"`).

---

## 3. Adaptive Status Redesign & Category Coverage

All findings (`AdaptiveFinding`) use the 8 redesigned statuses (`MATCH`, `MISMATCH`, `MISSING`, `EXTRA`, `RELATED`, `NOT_COMPARABLE`, `NEEDS_REVIEW`, `NOT_SPECIFIED`) across domain categories rather than forcing clauses into `Item | Quantity | Specifications | Rate | Delivery Date`:

- **Verified Substantive Mismatches Found on Kirloskar Pair (`7`)**:
  1. **Commercial Terms — Payment Terms & Milestones**: `30% Adv ABG + 70% before dispatch` vs `20% Adv ABG, 70% Prof Inv, 10% Compl & PBG` → `MISMATCH`
  2. **Commercial Terms — Packing & Forwarding Charges**: `Packing 2% Extra` (p.4) vs `Annexure A Cl. 9: No charges allowed for carriage or packing unless agreed` (p.2) → `MISMATCH`
  3. **Commercial Terms — Price Variation / Material Escalation**: `>5% raw material fluctuation borne by customer` (p.4) vs `Annexure A Cl. 12: No variation in prices entertained` (p.2) → `MISMATCH`
  4. **Delivery & Transportation — Delivery Basis / Incoterms**: `Ex-Works Supplier Plant (Coimbatore)` (p.4) vs `FOB : EX - KFIL WORKS` (p.1) → `MISMATCH`
  5. **Delivery & Transportation — Delivery Lead Time / Schedule**: `12 Weeks from cleared order + advance` (p.5) vs `23-SEP-2026` (`64 days / ~9.1 weeks` from `21-JUL-2026`) → `MISMATCH`
  6. **Delivery & Transportation — Delayed Delivery Penalty / LD**: `No LD accepted` (p.5) vs `1% penalty per month max 5% + risk purchase` (p.2) → `MISMATCH`
  7. **Contractual Conditions — Dispute Resolution & Legal Jurisdiction**: `Arbitration at Coimbatore (1996 Act)` (p.7) vs `KOPPAL Court jurisdiction` (p.2) → `MISMATCH`
- **Safely Classified Non-Mismatches**:
  - **Warranty Duration & Commencement**: `12 months after dispatch` vs `12 MONTHS FROM DATE OF DISPATCH` → `MATCH`
  - **Line Unit Rates & Grand Total** (blank in PO copy) → `NOT_SPECIFIED` (never invented)
  - **Force Majeure `(120) days`** → `NOT_SPECIFIED` under `Contractual Conditions` (preserved as `120` contractual days)
  - **PO Compliance & Safety Annexures (`10` clauses)** → `NOT_COMPARABLE` under `Contractual Conditions`
  - **Vendor Scope Exclusions & Bought-Out Warranty Restrictions** → `NEEDS_REVIEW` in their proper categories
