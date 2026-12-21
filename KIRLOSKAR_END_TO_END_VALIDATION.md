# Kirloskar End-to-End Validation Report

## 1. Test Inputs & Detected Metadata

| Field | Document A | Document B |
|---|---|---|
| Uploaded File | `D:\ghost\Kirloskar final Offer Document M 150 A.pdf` | `D:\ghost\Kirloskar PO Document.pdf` |
| Upload Slot Label | `Requirement / Reference Upload Slot` | `Purchase Order Upload Slot` |
| Detected Role | `Vendor Quotation / Final Offer` (99%) | `Purchase Order` (99%) |
| Document Number | `SSEC : M 150 A :2026 – 2027` | `32704419` |
| Document Date | `30.05.2026` | `21-JUL-2026` |
| Page Count | `9` | `3` |
| Vendor / Buyer | `SREE SAKTHI ENGINEERING COMPANY` / `M/S.KIRLOSKAR FERROUS INDUSTRIES LIMITED` | `SREE SAKTHI ENGINEERING COMPANY` / `Kirloskar Ferrous Industries Limited` |

## 2. Observed End-to-End Output Across All 5 Report Sections

Executed live against FastAPI (`http://127.0.0.1:8765/api/po-comparison/compare-files`), returning Comparison ID `CMP-20261221-215436`, Overall Status `MISMATCH`, and counts `{'MATCH': 7, 'MISSING': 1, 'RELATED': 3, 'NEEDS_REVIEW': 7, 'MISMATCH': 7, 'NOT_SPECIFIED': 6, 'NOT_COMPARABLE': 1}`:

### Section 1 — Technical and Item Comparison (`13` rows)
- Semantic bundle matching verified `SMART POUR 2000KG`, `2000 kg Auto pouring Ladle and Auto pouring ladle cover.` (`2 Nos`), `Drawing for 2000 kg ladle former`, `Centralised automatic lubrication system`, `Optical pyrometer`, and `Automatic metal stream Inoculation addition system` -> `MATCH` (covered inside PO Line 1 consolidated bundle).
- `User Training` (`7 Days`) vs `INSTALLATION AND TRAINING IS INCLUDED IN BASIC`, `Auto-loading and unloading Ladle Handling roller conveyor system`, and `Technical Baseline Specifications (12 parameters)` -> `RELATED`.
- `Hard copy of the Instruction and Maintenance Manual Book` (Doc A p.3) -> `MISSING` in PO.
- `SSEC – Auto pour track line`, `Installation & Commissioning`, and `Scope Exclusions (13 clauses)` -> `REVIEW`.
- Zero fake procurement items generated from clause numbers (`2.`, `17.`) or durations (`120 days`).

### Section 2 — Important Commercial Differences (`13` rows)
- `Payment Terms & Milestones`: `30% ABG + 70% before delivery + 100% taxes` (p.4) vs `20% Adv ABG, 70% Prof Inv, 10% Compl & PBG` (p.1) -> `MISMATCH`.
- `Advance Payment & ABG`: `30.0%` vs `20.0%` -> `MISMATCH`.
- `Completion / PBG Retention Milestone`: Not included vs `10% Compl & PBG` -> `MISMATCH`.
- `Packing & Forwarding Charges`: Extra @ 2% vs Disallowed unless agreed -> `MISMATCH`.
- `Price Escalation / Variation`: Formula (raw material > 5%) vs Fixed price (`No variation in prices`) -> `MISMATCH`.
- `Taxes & Duties`: `RELATED` (`IGST 18%`).
- `Currency` (`Not specified` vs `INR`) & `Offer Validity Period` (`30 days` vs `Not specified`) & `Transit Insurance Responsibility` -> `NOT_SPECIFIED`.
- `Unit Prices & Total Order Value`: Both blank -> `NOT_SPECIFIED` (never invented).
- `Delivery Basis / Incoterms`: `Ex-works SSEC Plant, Coimbatore` vs `EX - KFIL WORKS` -> `MISMATCH`.
- `Transportation & Freight`: `REVIEW`.
- `Warranty Period & Commencement`: `12 months` -> `MATCH`.

### Section 3 — Additional Contractual Differences (`7` entries)
- `A. Delivery Penalties & Liquidated Damages` (`NOT_SPECIFIED` — 1%/month up to 5% in PO only)
- `B. Dispute Resolution & Legal Jurisdiction` (`MISMATCH` — Arbitration Coimbatore vs Court Koppal)
- `C. Force Majeure` (`NOT_SPECIFIED`)
- `D. Warranty Exclusions & Post-Acceptance Conditions` (`REVIEW`)
- `E. Inspection & Acceptance Conditions` (`REVIEW` — includes cross-page p.4->p.5 reconstructed text `"not carried out within 8 days"`)
- `F. Order Cancellation & Termination Charges` (`REVIEW`)
- `G. Buyer Compliance, Ethics & Site Safety Annexures (10 clauses)` (`NOT_COMPARABLE`)

### Section 4 — Information That Cannot Yet Be Verified (`11` items)
- `NOT SPECIFIED | Currency`
- `NOT AVAILABLE | Unit Prices & Total Order Value`
- `NOT SPECIFIED | Offer Validity Period`
- `NEEDS REVIEW | Transportation & Freight`
- `NOT SPECIFIED | Transit Insurance Responsibility`
- `NOT AVAILABLE | Referenced Document: TERMS AS PER LOI`
- `NOT AVAILABLE | Referenced Document: AS Per our Layout`
- `NEEDS REVIEW | Deliverable — Hard copy of the Instruction and Maintenance Manual Book`
- `NEEDS REVIEW | Equipment / Supply Item — SSEC – Auto pour track line`
- `NEEDS REVIEW | Installation & Commissioning`
- `NEEDS REVIEW | Scope Exclusions (13 clauses)`

### Section 5 — Overall Initial Status & Grounded PO Chat & Exports
- Dynamic 3-part assessment (`Technical scope`, `Commercial terms`, `Pending verification`) + `Overall Conclusion` confirmed in API JSON, CSV (`40,420` chars), JSON (`214,031` chars), and 6-page A4 PDF (`87,812` bytes, visually inspected pages 1–6 via image rendering with zero text clipping).
- Live grounded `/api/po-comparison/chat` with Ollama `llama3.2:3b` returned `grounded_in_report: true` and accurately summarized Doc A vs Doc B payment (`30% ABG + 70%` vs `20% Adv ABG + 70% + 10% PBG`), packing, escalation, taxes, delivery, and blank pricing differences.

## 3. Layer-by-Layer Result Distinction

| Verification Layer | Status | Scope & Notes |
|---|---|---|
| **Unit-test result** | Passed (`4/4` in `test_kirloskar_understanding.py`, `24.00s`) | Ran after exporter & chat fixes; final full 35-test run results recorded in `FINAL_IMPLEMENTATION_REPORT.md` |
| **Backend API result** | Passed (HTTP 200) | Live `uvicorn 127.0.0.1:8765`: `/compare-files`, `/export/{pdf,csv,json}`, `/chat` |
| **Actual frontend result** | Partial (Build + HTTP 200 passed; Chrome MCP blocked) | `npm run build` compiled (`0` errors); `127.0.0.1:5173` returned HTTP 200; live Chrome DOM click-through blocked by missing `DevToolsActivePort` on host |
| **Actual document comparison result** | Passed (3 pairs verified) | Kirloskar Offer vs PO (`13` Tech / `13` Comm / `7` Contract / `11` Unverified), Demo RD vs PO (`5` Tech / `3` Comm / `0` Contract / `3` Unverified), Synthetic IT USD Quotation vs PO |
