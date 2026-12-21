"""
Abstract Base Class for all OCR Engine Adapters.
"""
from abc import ABC, abstractmethod
from typing import Optional
from app.schemas.ocr_schemas import NormalizedOCRResult


class BaseOCREngine(ABC):
    """Common interface implemented by PaddleOCR and PP-StructureV3 adapters."""

    @property
    @abstractmethod
    def engine_id(self) -> str:
        """Canonical identifier (e.g., 'paddleocr', 'pp_structurev3')."""

    @property
    @abstractmethod
    def engine_version(self) -> str:
        """Installed engine/model version string."""

    @property
    def supports_tables(self) -> bool:
        return False

    @property
    def requires_cloud(self) -> bool:
        return False

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if runtime binary/library is available locally."""

    def initialize(self) -> bool:
        """Initialize model pipelines once at startup. Returns True if ready."""
        return self.is_available()

    @abstractmethod
    def process_image_bytes(
        self,
        image_bytes: bytes,
        document_id: Optional[str] = None,
        page_number: int = 1,
        preprocess: bool = True,
    ) -> NormalizedOCRResult:
        """Run OCR on raw image bytes and return a NormalizedOCRResult."""
