"""
Pydantic Schemas for Purchase Order Comparison Module.
"""
from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field

class POExtractedItem(BaseModel):
    item: str
    quantity: Any = "Not found"
    specifications: str = "Not found"
    rate: Any = "Not found"
    currency: str = "INR"
    unit: str = "Nos"
    delivery_date: str = "Not found"
    source_page: int = 1
    evidence: str = "Not found"
    confidence: float = 0.90
    extraction_method: str = "local_tesseract_ocr"

class PODocumentData(BaseModel):
    document_type: str  # "purchase_order" or "requirement_document"
    document_name: str
    document_number: str = "Not found"
    vendor_name: str = "Not found"
    reference_number: str = "Not found"
    currency: str = "INR"
    total_amount: Any = "Not found"
    payment_terms: str = "Not found"
    items: List[POExtractedItem] = []

class ItemFieldComparison(BaseModel):
    field_name: str  # "Item", "Quantity", "Specifications", "Rate", "Delivery Date"
    req_value: str
    po_value: str
    status: str  # "MATCH", "MISMATCH", "NOT FOUND", "NEEDS MANUAL REVIEW"
    difference_summary: str
    req_evidence: str = ""
    req_page: int = 1
    po_evidence: str = ""
    po_page: int = 1

class ItemComparisonResult(BaseModel):
    item_id: str
    item_name: str
    matched_item_name: str
    overall_status: str  # "MATCH", "MISMATCH", "MISSING IN PO", "EXTRA IN PO", "NEEDS MANUAL REVIEW"
    field_comparisons: Dict[str, ItemFieldComparison]
    manual_review_required: bool = False
    review_reason: Optional[str] = None

class POComparisonReport(BaseModel):
    comparison_id: str
    created_at: str
    requirement_doc_name: str
    po_doc_name: str
    overall_status: str  # "MATCH", "MISMATCH", "NEEDS MANUAL REVIEW"
    total_matched: int
    total_mismatched: int
    total_missing_in_po: int
    total_extra_in_po: int
    total_needs_review: int
    requirement_data: PODocumentData
    po_data: PODocumentData
    items: List[ItemComparisonResult]
    disclaimer: str = (
        "AUTOMATED COMPARISON REPORT — FOR EVALUATION ONLY. "
        "Automated extraction does not constitute financial or legal authorization. "
        "Human verification and signatory approval required before purchase order release."
    )
    privacy_notice: str = "LOCAL PROCESSING — COMPANY DOCUMENTS STAY ON THIS DEVICE"
