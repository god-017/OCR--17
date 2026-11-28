"""
Intelligent Item Matching and Comparison Engine for Purchase Order vs Requirement Document.
Strictly local, deterministic, and verifiable.
"""
import re
import uuid
from datetime import datetime
from typing import List, Dict, Tuple, Optional, Any

from app.schemas.po_schemas import (
    PODocumentData, POExtractedItem, ItemFieldComparison,
    ItemComparisonResult, POComparisonReport
)

ABBREVIATIONS = {
    r"\bhp\b": "horsepower",
    r"\bss\b": "stainless steel",
    r"\bms\b": "mild steel",
    r"\bnos\b": "units",
    r"\bpcs\b": "units",
    r"\binch\b": "in",
    r"\bmm\b": "millimeter"
}

def normalize_text(text: str) -> str:
    """Normalize text for intelligent matching."""
    if not text or text.lower() == "not found":
        return ""
    t = text.lower().strip()
    for pattern, repl in ABBREVIATIONS.items():
        t = re.sub(pattern, repl, t)
    t = re.sub(r"[^\w\s]", " ", t)
    return " ".join(t.split())

def calculate_token_similarity(str1: str, str2: str) -> float:
    """Compute Jaccard token similarity for flexible item matching."""
    s1 = set(normalize_text(str1).split())
    s2 = set(normalize_text(str2).split())
    if not s1 or not s2:
        return 0.0
    intersection = s1.intersection(s2)
    union = s1.union(s2)
    return float(len(intersection)) / float(len(union))

def parse_number(val: Any) -> Optional[float]:
    """Parse integer or float from messy string."""
    if val is None:
        return None
    clean = re.sub(r"[^\d\.]", "", str(val))
    try:
        return float(clean) if clean else None
    except ValueError:
        return None

def parse_date(date_str: str) -> Optional[datetime]:
    """Parse multiple common date formats."""
    if not date_str or date_str.lower() == "not found":
        return None
    clean = date_str.strip()
    formats = [
        "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%m/%d/%Y",
        "%d %b %Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y"
    ]
    for fmt in formats:
        try:
            return datetime.strptime(clean, fmt)
        except ValueError:
            pass
    return None

class POComparator:
    @staticmethod
    def compare(
        requirement_data: PODocumentData,
        po_data: PODocumentData
    ) -> POComparisonReport:
        """
        Compare Requirement Document items against Purchase Order items.
        """
        matched_pairs: List[Tuple[POExtractedItem, POExtractedItem, float]] = []
        unmatched_req: List[POExtractedItem] = []
        unmatched_po: List[POExtractedItem] = list(po_data.items)

        # 1. Intelligent Matching Algorithm
        for req_item in requirement_data.items:
            best_match: Optional[POExtractedItem] = None
            best_score = 0.0
            candidate_matches = []

            for po_item in po_data.items:
                score = calculate_token_similarity(req_item.item, po_item.item)
                if score >= 0.50:
                    candidate_matches.append((po_item, score))
                if score > best_score:
                    best_score = score
                    best_match = po_item

            if best_match and best_score >= 0.70 and len(candidate_matches) == 1:
                matched_pairs.append((req_item, best_match, best_score))
                if best_match in unmatched_po:
                    unmatched_po.remove(best_match)
            elif len(candidate_matches) > 1 or (0.45 <= best_score < 0.70):
                # Ambiguous: multiple potential matches or borderline similarity
                target = best_match if best_match else candidate_matches[0][0]
                matched_pairs.append((req_item, target, -1.0))  # -1 indicates manual review needed
                if target in unmatched_po:
                    unmatched_po.remove(target)
            else:
                unmatched_req.append(req_item)

        # 2. Detailed Field Comparisons
        results: List[ItemComparisonResult] = []
        total_matched = 0
        total_mismatched = 0
        total_needs_review = 0

        # Process matched items
        for req_item, po_item, match_score in matched_pairs:
            is_ambiguous = (match_score < 0)
            item_result = POComparator._compare_single_pair(req_item, po_item, is_ambiguous)
            results.append(item_result)
            if item_result.overall_status == "MATCH":
                total_matched += 1
            elif item_result.overall_status == "MISMATCH":
                total_mismatched += 1
            elif item_result.overall_status == "NEEDS MANUAL REVIEW":
                total_needs_review += 1

        # Process Missing in PO items
        for req_item in unmatched_req:
            field_comps = {
                "Item": ItemFieldComparison(
                    field_name="Item",
                    req_value=req_item.item,
                    po_value="MISSING IN PO",
                    status="MISSING IN PO",
                    difference_summary="Item required by RD but completely missing from PO.",
                    req_evidence=req_item.evidence,
                    req_page=req_item.source_page
                ),
                "Quantity": ItemFieldComparison(
                    field_name="Quantity",
                    req_value=str(req_item.quantity),
                    po_value="Not found",
                    status="MISSING IN PO",
                    difference_summary="Item missing in Purchase Order",
                    req_evidence=req_item.evidence,
                    req_page=req_item.source_page
                ),
                "Specifications": ItemFieldComparison(
                    field_name="Specifications",
                    req_value=req_item.specifications,
                    po_value="Not found",
                    status="MISSING IN PO",
                    difference_summary="Item missing in Purchase Order",
                    req_evidence=req_item.evidence,
                    req_page=req_item.source_page
                ),
                "Rate": ItemFieldComparison(
                    field_name="Rate",
                    req_value=str(req_item.rate),
                    po_value="Not found",
                    status="MISSING IN PO",
                    difference_summary="Item missing in Purchase Order",
                    req_evidence=req_item.evidence,
                    req_page=req_item.source_page
                ),
                "Delivery Date": ItemFieldComparison(
                    field_name="Delivery Date",
                    req_value=req_item.delivery_date,
                    po_value="Not found",
                    status="MISSING IN PO",
                    difference_summary="Item missing in Purchase Order",
                    req_evidence=req_item.evidence,
                    req_page=req_item.source_page
                )
            }
            results.append(ItemComparisonResult(
                item_id=str(uuid.uuid4())[:8],
                item_name=req_item.item,
                matched_item_name="Not found in PO",
                overall_status="MISSING IN PO",
                field_comparisons=field_comps,
                manual_review_required=True,
                review_reason="Critical requirement line item missing in vendor Purchase Order"
            ))
            total_mismatched += 1

        # Process Extra in PO items
        for po_item in unmatched_po:
            field_comps = {
                "Item": ItemFieldComparison(
                    field_name="Item",
                    req_value="MISSING IN REQUIREMENT",
                    po_value=po_item.item,
                    status="EXTRA IN PO",
                    difference_summary="Extra item added in PO not found in Requirement Document.",
                    po_evidence=po_item.evidence,
                    po_page=po_item.source_page
                ),
                "Quantity": ItemFieldComparison(
                    field_name="Quantity",
                    req_value="Not found",
                    po_value=str(po_item.quantity),
                    status="EXTRA IN PO",
                    difference_summary="Unrequested item present in PO",
                    po_evidence=po_item.evidence,
                    po_page=po_item.source_page
                ),
                "Specifications": ItemFieldComparison(
                    field_name="Specifications",
                    req_value="Not found",
                    po_value=po_item.specifications,
                    status="EXTRA IN PO",
                    difference_summary="Unrequested item present in PO",
                    po_evidence=po_item.evidence,
                    po_page=po_item.source_page
                ),
                "Rate": ItemFieldComparison(
                    field_name="Rate",
                    req_value="Not found",
                    po_value=str(po_item.rate),
                    status="EXTRA IN PO",
                    difference_summary="Unrequested item present in PO",
                    po_evidence=po_item.evidence,
                    po_page=po_item.source_page
                ),
                "Delivery Date": ItemFieldComparison(
                    field_name="Delivery Date",
                    req_value="Not found",
                    po_value=po_item.delivery_date,
                    status="EXTRA IN PO",
                    difference_summary="Unrequested item present in PO",
                    po_evidence=po_item.evidence,
                    po_page=po_item.source_page
                )
            }
            results.append(ItemComparisonResult(
                item_id=str(uuid.uuid4())[:8],
                item_name="Extra item in PO",
                matched_item_name=po_item.item,
                overall_status="EXTRA IN PO",
                field_comparisons=field_comps,
                manual_review_required=True,
                review_reason="Vendor Purchase Order contains item not requested in requirement document"
            ))
            total_mismatched += 1

        # 3. Overall Status Determination
        if total_mismatched > 0:
            overall_status = "MISMATCH"
        elif total_needs_review > 0:
            overall_status = "NEEDS MANUAL REVIEW"
        else:
            overall_status = "MATCH"

        return POComparisonReport(
            comparison_id=f"CMP-{datetime.now().strftime('%Y%m%d-%H%M%S')}",
            created_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            requirement_doc_name=requirement_data.document_name,
            po_doc_name=po_data.document_name,
            overall_status=overall_status,
            total_matched=total_matched,
            total_mismatched=total_mismatched,
            total_missing_in_po=len(unmatched_req),
            total_extra_in_po=len(unmatched_po),
            total_needs_review=total_needs_review,
            requirement_data=requirement_data,
            po_data=po_data,
            items=results
        )

    @staticmethod
    def _compare_single_pair(
        req: POExtractedItem,
        po: POExtractedItem,
        is_ambiguous: bool
    ) -> ItemComparisonResult:
        field_comps: Dict[str, ItemFieldComparison] = {}
        has_mismatch = False

        # 1. Item Name Comparison
        if is_ambiguous:
            field_comps["Item"] = ItemFieldComparison(
                field_name="Item",
                req_value=req.item,
                po_value=po.item,
                status="NEEDS MANUAL REVIEW",
                difference_summary="Item description similarity is ambiguous. Manual verification required.",
                req_evidence=req.evidence,
                req_page=req.source_page,
                po_evidence=po.evidence,
                po_page=po.source_page
            )
        else:
            item_match = (normalize_text(req.item) == normalize_text(po.item)) or (calculate_token_similarity(req.item, po.item) >= 0.75)
            field_comps["Item"] = ItemFieldComparison(
                field_name="Item",
                req_value=req.item,
                po_value=po.item,
                status="MATCH" if item_match else "MISMATCH",
                difference_summary="Identical item description" if item_match else f"Variation in item names: '{req.item}' vs '{po.item}'",
                req_evidence=req.evidence,
                req_page=req.source_page,
                po_evidence=po.evidence,
                po_page=po.source_page
            )
            if not item_match:
                has_mismatch = True

        # 2. Quantity Comparison
        req_q = parse_number(req.quantity)
        po_q = parse_number(po.quantity)
        if req_q is not None and po_q is not None:
            diff_q = po_q - req_q
            if diff_q == 0:
                q_status = "MATCH"
                q_summary = f"Quantities match perfectly ({int(req_q)} units)."
            else:
                q_status = "MISMATCH"
                has_mismatch = True
                diff_units = abs(int(diff_q))
                q_summary = f"Quantity difference: {diff_units} units ({'PO surplus' if diff_q > 0 else 'PO deficit of ' + str(diff_units)})."
        else:
            q_status = "NOT FOUND" if (req.quantity == "Not found" or po.quantity == "Not found") else "MISMATCH"
            q_summary = f"Unable to parse exact quantities (Req: {req.quantity}, PO: {po.quantity})"
            if q_status == "MISMATCH":
                has_mismatch = True

        field_comps["Quantity"] = ItemFieldComparison(
            field_name="Quantity",
            req_value=str(req.quantity),
            po_value=str(po.quantity),
            status=q_status,
            difference_summary=q_summary,
            req_evidence=req.evidence,
            req_page=req.source_page,
            po_evidence=po.evidence,
            po_page=po.source_page
        )

        # 3. Specifications Comparison
        req_s = normalize_text(req.specifications)
        po_s = normalize_text(po.specifications)
        if not req_s and not po_s:
            s_status = "MATCH"
            s_summary = "Standard specification."
        elif req_s == po_s or calculate_token_similarity(req_s, po_s) >= 0.80:
            s_status = "MATCH"
            s_summary = "Technical specifications match."
        elif req.specifications == "Not found" or po.specifications == "Not found":
            s_status = "NOT FOUND"
            s_summary = "Specification not explicitly recorded."
        else:
            s_status = "MISMATCH"
            has_mismatch = True
            s_summary = f"Specification difference: Req '{req.specifications}' vs PO '{po.specifications}'"

        field_comps["Specifications"] = ItemFieldComparison(
            field_name="Specifications",
            req_value=req.specifications,
            po_value=po.specifications,
            status=s_status,
            difference_summary=s_summary,
            req_evidence=req.evidence,
            req_page=req.source_page,
            po_evidence=po.evidence,
            po_page=po.source_page
        )

        # 4. Rate Comparison
        req_r = parse_number(req.rate)
        po_r = parse_number(po.rate)
        if req_r is not None and po_r is not None:
            diff_r = po_r - req_r
            if abs(diff_r) < 0.01:
                r_status = "MATCH"
                r_summary = f"Unit rates match (₹{req_r:,.2f})."
            else:
                r_status = "MISMATCH"
                has_mismatch = True
                r_summary = f"Rate difference: ₹{abs(diff_r):,.2f} ({'PO is higher by ₹' + f'{diff_r:,.2f}' if diff_r > 0 else 'PO is lower by ₹' + f'{abs(diff_r):,.2f}'})."
        else:
            r_status = "NOT FOUND" if (req.rate == "Not found" or po.rate == "Not found") else "MISMATCH"
            r_summary = f"Rates: Req: {req.rate}, PO: {po.rate}"
            if r_status == "MISMATCH":
                has_mismatch = True

        field_comps["Rate"] = ItemFieldComparison(
            field_name="Rate",
            req_value=str(req.rate),
            po_value=str(po.rate),
            status=r_status,
            difference_summary=r_summary,
            req_evidence=req.evidence,
            req_page=req.source_page,
            po_evidence=po.evidence,
            po_page=po.source_page
        )

        # 5. Delivery Date Comparison
        req_d = parse_date(req.delivery_date)
        po_d = parse_date(po.delivery_date)
        if req_d and po_d:
            diff_days = (po_d - req_d).days
            if diff_days == 0:
                d_status = "MATCH"
                d_summary = f"Delivery date matches ({req_d.strftime('%Y-%m-%d')})."
            elif diff_days > 0:
                d_status = "MISMATCH"
                has_mismatch = True
                d_summary = f"Delivery delayed by {diff_days} days (Committed: {po_d.strftime('%Y-%m-%d')} vs Req: {req_d.strftime('%Y-%m-%d')})."
            else:
                d_status = "MISMATCH"
                d_summary = f"Delivery early by {abs(diff_days)} days (Committed: {po_d.strftime('%Y-%m-%d')} vs Req: {req_d.strftime('%Y-%m-%d')})."
        else:
            d_status = "NOT FOUND" if (req.delivery_date == "Not found" or po.delivery_date == "Not found") else "MISMATCH"
            d_summary = f"Dates: Req: {req.delivery_date}, PO: {po.delivery_date}"
            if d_status == "MISMATCH":
                has_mismatch = True

        field_comps["Delivery Date"] = ItemFieldComparison(
            field_name="Delivery Date",
            req_value=req.delivery_date,
            po_value=po.delivery_date,
            status=d_status,
            difference_summary=d_summary,
            req_evidence=req.evidence,
            req_page=req.source_page,
            po_evidence=po.evidence,
            po_page=po.source_page
        )

        overall_item_status = "NEEDS MANUAL REVIEW" if is_ambiguous else ("MISMATCH" if has_mismatch else "MATCH")
        review_reason = "Ambiguous item matching across document descriptions" if is_ambiguous else (
            "Field discrepancies detected between Requirement and Purchase Order" if has_mismatch else None
        )

        return ItemComparisonResult(
            item_id=str(uuid.uuid4())[:8],
            item_name=req.item,
            matched_item_name=po.item,
            overall_status=overall_item_status,
            field_comparisons=field_comps,
            manual_review_required=(is_ambiguous or has_mismatch),
            review_reason=review_reason
        )
