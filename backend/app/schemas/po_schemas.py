"""
Pydantic Schemas for General, Document-Driven Adaptive Procurement Comparison Engine.
Supports a 5-section executive procurement report:
  - Report Header (Document Metadata, Detected Roles, Dates, Page Counts)
  - Section 1: Technical and Item Comparison
  - Section 2: Important Commercial Differences
  - Section 3: Additional Contractual Differences
  - Section 4: Information That Cannot Yet Be Verified
  - Section 5: Overall Initial Status (Technical scope, Commercial terms, Pending verification)
While preserving backwards-compatible item/finding fields.
"""
from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field


DOCUMENT_TYPES = [
    "Internal Requirement Document",
    "Technical Specification",
    "Bill of Materials",
    "Vendor Quotation / Final Offer",
    "Purchase Order",
    "Proforma Invoice",
    "Commercial Agreement",
    "General Terms and Conditions",
    "Other / Unknown",
]

SEGMENT_CATEGORIES = [
    "HEADER_METADATA",
    "TECHNICAL_LINE_ITEM",
    "TECHNICAL_SPECIFICATION",
    "SCOPE_OF_SUPPLY",
    "COMMERCIAL_TERMS",
    "DELIVERY_TERMS",
    "WARRANTY_TERMS",
    "INSTALLATION_COMMISSIONING",
    "CONTRACTUAL_CLAUSES",
    "OTHER",
]

COMPARISON_STATUSES = [
    "MATCH",
    "MISMATCH",
    "MISSING",
    "EXTRA",
    "RELATED",
    "NOT_COMPARABLE",
    "NEEDS_REVIEW",
    "REVIEW",
    "NOT_SPECIFIED",
]


class DocumentClassification(BaseModel):
    upload_label: str = ""
    detected_type: str = "Other / Unknown"
    confidence: float = 0.0
    requires_confirmation: bool = False
    evidence_signals: List[str] = Field(default_factory=list)
    detection_method: str = "deterministic_rules"


class DocumentSegment(BaseModel):
    segment_id: str
    category: str = "OTHER"
    section_heading: Optional[str] = None
    clause_number: Optional[str] = None
    text: str
    source_page: int = 1
    end_page: Optional[int] = None
    bbox: Optional[List[float]] = None
    confidence: float = 0.90
    structured_fields: Dict[str, Any] = Field(default_factory=dict)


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
    extraction_method: str = "local_paddleocr"
    item_role: str = "equipment"  # equipment, accessory, engineering_deliverable, manual_training, service
    included_in_basic: Optional[bool] = None
    bbox: Optional[List[float]] = None


class PODocumentData(BaseModel):
    document_type: str
    document_name: str
    source_doc_id: str = ""
    page_count: int = 1
    upload_label: str = ""
    classification: Optional[DocumentClassification] = None
    document_number: str = "Not found"
    vendor_name: str = "Not found"
    company_name: str = "Not found"
    reference_number: str = "Not found"
    document_date: str = "Not found"
    currency: str = "Not found"
    total_amount: Any = "Not found"
    payment_terms: str = "Not found"
    delivery_basis: str = "Not found"
    items: List[POExtractedItem] = Field(default_factory=list)
    segments: List[DocumentSegment] = Field(default_factory=list)
    technical_specs: Dict[str, str] = Field(default_factory=dict)
    commercial_facts: Dict[str, Any] = Field(default_factory=dict)
    delivery_facts: Dict[str, Any] = Field(default_factory=dict)
    warranty_facts: Dict[str, Any] = Field(default_factory=dict)
    installation_facts: Dict[str, Any] = Field(default_factory=dict)
    contractual_facts: Dict[str, Any] = Field(default_factory=dict)
    scope_exclusions: List[DocumentSegment] = Field(default_factory=list)
    referenced_documents: List[Dict[str, Any]] = Field(default_factory=list)


class ItemFieldComparison(BaseModel):
    field_name: str
    req_value: str
    po_value: str
    status: str
    difference_summary: str
    req_evidence: Optional[str] = None
    req_page: Optional[int] = 1
    po_evidence: Optional[str] = None
    po_page: Optional[int] = 1


class ItemComparisonResult(BaseModel):
    item_id: str
    item_name: str
    matched_item_name: str
    overall_status: str
    field_comparisons: Dict[str, ItemFieldComparison]
    manual_review_required: bool = False
    review_reason: Optional[str] = None


class AdaptiveFinding(BaseModel):
    finding_id: str
    category: str
    aspect: str
    status: str
    req_or_offer_value: str
    po_value: str
    req_source_doc: str = ""
    req_page: Optional[int] = None
    req_source_text: str = ""
    po_source_doc: str = ""
    po_page: Optional[int] = None
    po_source_text: str = ""
    normalized_interpretation: str = ""
    comparison_explanation: str = ""
    relationship_type: Optional[str] = None
    confidence: float = 0.90
    needs_review: bool = False


class DocumentMetadataSummary(BaseModel):
    source_doc_id: str = ""
    document_name: str
    upload_label: str = ""
    detected_type: str = "Other / Unknown"
    classification_confidence: float = 0.0
    requires_confirmation: bool = False
    document_number: str = "Not available"
    document_date: str = "Not available"
    page_count: Optional[int] = None
    vendor_name: str = "Not available"
    buyer_name: str = "Not available"


class StructuredComparisonRow(BaseModel):
    row_id: str
    comparison_field: str
    category: str = ""
    doc_a_value: str
    doc_b_value: str
    status: str  # MATCH, MISMATCH, REVIEW, MISSING, EXTRA, RELATED, NOT_SPECIFIED, NOT_COMPARABLE
    explanation: str
    doc_a_source_doc: str = ""
    doc_a_page: Optional[int] = None
    doc_a_source_text: str = ""
    doc_a_normalized: str = ""
    doc_b_source_doc: str = ""
    doc_b_page: Optional[int] = None
    doc_b_source_text: str = ""
    doc_b_normalized: str = ""
    confidence: float = 0.90


class ContractualDifferenceEntry(BaseModel):
    clause_id: str
    clause_title: str
    doc_a_summary: str
    doc_b_summary: str
    finding: str  # MATCH, MISMATCH, REVIEW, NOT_SPECIFIED, NOT_COMPARABLE
    explanation: str
    doc_a_source_doc: str = ""
    doc_a_page: Optional[int] = None
    doc_a_source_text: str = ""
    doc_b_source_doc: str = ""
    doc_b_page: Optional[int] = None
    doc_b_source_text: str = ""
    confidence: float = 0.90


class PendingVerificationItem(BaseModel):
    item_id: str
    topic: str
    status: str  # NOT AVAILABLE, NEEDS REVIEW, NOT SPECIFIED
    affected_document: str
    page_number: Optional[int] = None
    source_text: str = ""
    reason: str


class OverallInitialStatus(BaseModel):
    technical_scope_assessment: str
    commercial_terms_assessment: str
    pending_verification_assessment: str
    overall_conclusion: str


class HumanComparisonReport(BaseModel):
    title: str
    status_banner: str = "Documents received — Initial comparison completed"
    document_a: DocumentMetadataSummary
    document_b: DocumentMetadataSummary
    technical_comparison: List[StructuredComparisonRow] = Field(default_factory=list)
    commercial_differences: List[StructuredComparisonRow] = Field(default_factory=list)
    contractual_differences: List[ContractualDifferenceEntry] = Field(default_factory=list)
    unverified_information: List[PendingVerificationItem] = Field(default_factory=list)
    overall_initial_status: OverallInitialStatus


class POComparisonReport(BaseModel):
    comparison_id: str
    created_at: str
    requirement_doc_name: str
    po_doc_name: str
    overall_status: str
    total_matched: int
    total_mismatched: int
    total_missing_in_po: int
    total_extra_in_po: int
    total_needs_review: int
    requirement_data: PODocumentData
    po_data: PODocumentData
    items: List[ItemComparisonResult]
    doc1_classification: Optional[DocumentClassification] = None
    doc2_classification: Optional[DocumentClassification] = None
    executive_summary: Dict[str, Any] = Field(default_factory=dict)
    findings: List[AdaptiveFinding] = Field(default_factory=list)
    category_counts: Dict[str, Dict[str, int]] = Field(default_factory=dict)
    status_counts: Dict[str, int] = Field(default_factory=dict)
    structured_report: Optional[HumanComparisonReport] = None
    disclaimer: str = (
        "AUTOMATED COMPARISON REPORT — FOR EVALUATION ONLY. "
        "Automated extraction does not constitute financial or legal authorization. "
        "Human verification and signatory approval required before purchase order release."
    )
    privacy_notice: str = "LOCAL PROCESSING — COMPANY DOCUMENTS STAY ON THIS DEVICE"


class POChatHistoryTurn(BaseModel):
    role: str
    content: str


class POChatRequest(BaseModel):
    message: str
    comparison_id: Optional[str] = None
    history: List[POChatHistoryTurn] = Field(default_factory=list)
    model_name: Optional[str] = None
    report_context: Optional[POComparisonReport] = None


class POChatResponse(BaseModel):
    answer: str
    grounded_in_report: bool = False
    comparison_id: Optional[str] = None
    model_name: str = "llama3.2:3b"
