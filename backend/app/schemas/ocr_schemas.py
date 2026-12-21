"""
Normalized OCR Output Schema (Phase 4).
Shared contract consumed by DocumentProcessor (RAG), POExtractor (PO Comparison),
and API endpoints regardless of underlying OCR engine (PaddleOCR PP-OCRv6,
PP-StructureV3, PyMuPDF native, or Baidu OCR).
"""
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class OCRBoundingBox(BaseModel):
    """Axis-aligned bounding box plus optional 4-point polygon."""
    x1: float
    y1: float
    x2: float
    y2: float
    polygon: Optional[List[List[float]]] = None


class OCRTextBlock(BaseModel):
    """Single recognized text region/line in reading order."""
    block_id: int
    block_type: str = "text"  # text, paragraph_title, table, etc.
    text: str
    bbox: Optional[OCRBoundingBox] = None
    confidence: Optional[float] = None
    reading_order: int = 0


class OCRTableCell(BaseModel):
    """Normalized table cell with row/col indices and bounding coordinates."""
    row_index: int
    col_index: int
    row_span: int = 1
    col_span: int = 1
    text: str
    bbox: Optional[OCRBoundingBox] = None
    confidence: Optional[float] = None


class OCRTable(BaseModel):
    """Normalized structured table extracted by PP-StructureV3 (or compatible engine)."""
    table_id: int = 0
    bbox: Optional[OCRBoundingBox] = None
    rows: List[List[str]] = Field(default_factory=list)
    columns: List[str] = Field(default_factory=list)
    cells: List[OCRTableCell] = Field(default_factory=list)
    html: Optional[str] = None


class NormalizedOCRResult(BaseModel):
    """
    Canonical normalized OCR output JSON schema for a single document page/image.
    All downstream RAG and PO extraction consumers rely strictly on this structure.
    """
    document_id: Optional[str] = None
    engine: str
    engine_version: str
    page_number: int = 1
    page_text: str = ""
    text_blocks: List[OCRTextBlock] = Field(default_factory=list)
    bounding_boxes: List[OCRBoundingBox] = Field(default_factory=list)
    confidence: Optional[float] = None
    tables: List[OCRTable] = Field(default_factory=list)
    rows: List[List[str]] = Field(default_factory=list)
    columns: List[str] = Field(default_factory=list)
    cell_coordinates: List[OCRTableCell] = Field(default_factory=list)
    extraction_status: str = "success"  # success, empty_page, failed, fallback_success
    error_information: Optional[str] = None
    processing_time_ms: float = 0.0
    metadata: Dict[str, Any] = Field(default_factory=dict)
