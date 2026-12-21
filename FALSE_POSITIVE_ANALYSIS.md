# False Positive Elimination Analysis (Before vs. After)

**Baseline Failing Artifact**: `C:\Users\Gokulkrishnan\Downloads\PO_Comparison_CMP-20261221-201240.pdf`  
**Documents**: `Kirloskar final Offer Document M 150 A.pdf` vs `Kirloskar PO Document.pdf`

---

## 1. High-Level False Positive Reduction Summary

| Metric | Old Pipeline (`CMP-20261221-201240`) | New Semantic Pipeline | Impact |
|---|---:|---:|---|
| **Matched / Bundled Equipment** | `0` | **`8`** mapped items (+ Training & Warranty `MATCH`/`RELATED`) | Eliminated 100% equipment blind spot |
| **False Mismatches from Legal / Warranty / Exclusion Prose** | **`21`** (`17 Missing`, `4 Extra`) | **`0`** | **100% false-positive elimination** |
| **Clause Numbers / Durations Mistaken as `Quantity`** | **`11`** (`120, 2, 4, 6, 8, 10, 11, 17, 18, 21, 18`) | **`0`** | **100% quantity hallucination elimination** |
| **True Commercial / Delivery / Legal Mismatches Surfaced** | `0` (completely missed!) | **`7`** verified real discrepancies | Real procurement risk now caught cleanly |

---

## 2. Specific False Mismatches Eliminated (Itemized Mapping)

| Old False Item # | Old Misleading Text / Quantity | Root Cause | New Corrected Classification & Handling |
|---|---|---|---|
| **Item 1** | `applicable at the time of dispatch. Any statutory variation...` (`MISSING IN PO`) | Unanchored substring keyword trigger + broken tax sentence | Classified under `COMMERCIAL_TERMS` (`Taxes & Duties` — `RELATED` to PO `IGST 18%`, p.5 vs p.1). |
| **Items 2–3** | `This Warranty is not valid for fast wearing items like Rubber seals, gaskets...` + `like motors, gear boxes, bearings, valves...` split into 2 `MISSING IN PO` items | Sentence wrapped across lines matched `"gasket"`, `"motor"`, `"valve"`, `"bearing"`, `"cylinder"` substrings | Reconstructed cleanly as single `WARRANTY_TERMS` segment -> surfaced under `Warranty` (`Warranty Exclusions & Bought-Out Items`, `NEEDS_REVIEW`, p.6). |
| **Item 4** | `() days, the parties shall settle the problem...` assigned **`Quantity = 120`** (`p.7`, `MISSING IN PO`) | Bare integer parser grabbed `(120)` inside Force Majeure clause | Classified under `CONTRACTUAL_CLAUSES` (`contractual_duration_days = 120`) -> surfaced under `Contractual Conditions` (`Force Majeure Threshold (120 Days)`, `NOT_SPECIFIED` in PO). |
| **Items 5–17** | Offer Exclusions `2.` (`Qty=2`), `4.` (`Qty=4`), `6.` split 3x (`Qty=6`), `8.` (`Qty=8`), `10.` (`Qty=10`), `11.` split 3x (`Qty=11`) | Bare clause numbers (`2.`, `4.`, etc.) extracted as quantities; exclusions on P.8–P.9 broke per wrapped line and matched `"steel"`, `"pump"`, `"motor"`, `"cable"`, `"switch"` | All 13 clauses parsed cleanly under `SCOPE_OF_SUPPLY` (with clause numbers preserved) -> consolidated cleanly under `Technical Scope` (`Vendor Scope Exclusions`, `NEEDS_REVIEW`), **0** bogus quantities. |
| **Items 18–21** | PO Annexure Clauses `17)` (`Qty=17` Bribery/Human rights), `18)` (`Qty=18` Environmental Code), `21)` (`Qty=21` Whistleblower), `B.18)` (`Qty=18` Whistleblower) reported as **`EXTRA IN PO`** equipment | Unanchored PO prose scanned on Pages 2–3; clause numbers `17)`, `18)`, `21)` treated as `Quantity` | Classified under `CONTRACTUAL_CLAUSES` (`PO Compliance, Ethics & Statutory Annexures` -> **`NOT_COMPARABLE`**), **0** false `EXTRA IN PO` items. |
