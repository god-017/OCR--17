"""
OCR Engine Registry & Smart Routing Manager.
Implements:
1. Singleton startup pipeline lifecycle (no per-request model reloading).
2. Smart Routing Policy (100% PaddleOCR 3.x + PyMuPDF):
   - Native searchable digital PDF -> PyMuPDF fast text extraction (no redundant OCR).
   - Standard text page -> PaddleOCR PP-OCRv6.
   - Document/page with tables -> PP-StructureV3.
   - Low-confidence / suspected handwritten content -> review flag in normalized metadata.
"""
import logging
import re
from typing import Dict, Optional

from app.schemas.ocr_schemas import NormalizedOCRResult
from .base import BaseOCREngine
from .paddle_adapter import PaddleOCREngine
from .structure_adapter import PPStructureV3Engine
from .normalizer import normalize_empty_or_failed

logger = logging.getLogger(__name__)


def is_reliable_digital_pdf_text(text: Optional[str], min_chars: int = 30) -> bool:
    """Determine if a PDF page already has reliable embedded text (avoid unnecessary OCR)."""
    if not text:
        return False
    clean = text.strip()
    if len(clean) < min_chars:
        return False
    alnum = sum(1 for ch in clean if ch.isalnum())
    if alnum / max(1, len(clean)) < 0.35:
        return False
    words = re.findall(r"[A-Za-z0-9]{2,}", clean)
    return len(words) >= 4


class OCREngineRegistry:
    """Registry holding singleton local PaddleOCR engine adapters and smart routing policy."""

    def __init__(self) -> None:
        self._engines: Dict[str, BaseOCREngine] = {
            "paddleocr": PaddleOCREngine(lang="en", ocr_version="PP-OCRv6"),
            "pp_structurev3": PPStructureV3Engine(),
        }
        self._initialized = False

    def get(self, engine_id: str) -> Optional[BaseOCREngine]:
        key = (engine_id or "paddleocr").lower().strip()
        if key in ("local", "paddle", "ppocr", "pp-ocrv6"):
            key = "paddleocr"
        elif key in ("structure", "pp-structurev3", "ppstructurev3"):
            key = "pp_structurev3"
        return self._engines.get(key)

    def initialize_startup_pipelines(self, preload_structure: bool = True) -> Dict[str, bool]:
        """Initialize model pipelines once at FastAPI startup."""
        results: Dict[str, bool] = {}
        results["paddleocr"] = self._engines["paddleocr"].initialize()
        if preload_structure:
            results["pp_structurev3"] = self._engines["pp_structurev3"].initialize()
        self._initialized = True
        logger.info(f"OCR Registry startup status: {results}")
        return results

    def list_engines_status(self) -> Dict[str, Dict[str, object]]:
        return {
            eid: {
                "engine_id": eng.engine_id,
                "engine_version": eng.engine_version,
                "available": eng.is_available(),
                "supports_tables": eng.supports_tables,
                "requires_cloud": eng.requires_cloud,
            }
            for eid, eng in self._engines.items()
        }

    def route_digital_text_page(
        self,
        digital_text: str,
        document_id: Optional[str] = None,
        page_number: int = 1,
    ) -> NormalizedOCRResult:
        """Package native searchable PDF text cleanly into NormalizedOCRResult without OCR."""
        clean = (digital_text or "").strip()
        return NormalizedOCRResult(
            document_id=document_id,
            engine="pymupdf_native",
            engine_version="PyMuPDF",
            page_number=page_number,
            page_text=clean,
            text_blocks=[],
            bounding_boxes=[],
            confidence=1.0,
            tables=[],
            rows=[],
            columns=[],
            cell_coordinates=[],
            extraction_status="success" if clean else "empty_page",
            error_information=None,
            processing_time_ms=0.0,
            metadata={"routing_policy": "native_digital_pdf_text"},
        )

    def run_local_ocr(
        self,
        image_bytes: bytes,
        preferred_engine: str = "paddleocr",
        document_id: Optional[str] = None,
        page_number: int = 1,
        preprocess: bool = True,
        has_tables_hint: bool = False,
        review_confidence_threshold: float = 0.78,
    ) -> NormalizedOCRResult:
        """
        Execute local OCR via Smart Routing Policy:
        - Standard page -> PP-OCRv6 (`paddleocr`)
        - Table/PO page (`has_tables_hint=True`) -> PP-StructureV3 (`pp_structurev3`)
        - If `pp_structurev3` fails or produces empty output, retry with `paddleocr`
        - Uncertain / suspected handwritten (< 0.78) -> `needs_manual_review=True` metadata flag
        """
        target_id = preferred_engine
        if has_tables_hint and (not preferred_engine or preferred_engine in ("local", "paddleocr")):
            target_id = "pp_structurev3"

        engine = self.get(target_id) or self._engines["paddleocr"]

        if engine.is_available():
            res = engine.process_image_bytes(
                image_bytes=image_bytes,
                document_id=document_id,
                page_number=page_number,
                preprocess=preprocess,
            )
            res.metadata.setdefault("routing_policy", engine.engine_id)

            # If structure pipeline failed unexpectedly, retry with standard PP-OCRv6
            if res.extraction_status == "failed" and engine.engine_id == "pp_structurev3":
                std_engine = self._engines["paddleocr"]
                if std_engine.is_available():
                    logger.warning(
                        f"PP-StructureV3 failed on page {page_number}; retrying with PP-OCRv6."
                    )
                    retry_res = std_engine.process_image_bytes(
                        image_bytes=image_bytes,
                        document_id=document_id,
                        page_number=page_number,
                        preprocess=preprocess,
                    )
                    if retry_res.extraction_status != "failed":
                        retry_res.metadata["routing_policy"] = "paddleocr_structure_recovery"
                        self._apply_review_flag(retry_res, review_confidence_threshold)
                        return retry_res

            self._apply_review_flag(res, review_confidence_threshold)
            return res

        return normalize_empty_or_failed(
            engine=engine.engine_id,
            engine_version=engine.engine_version,
            document_id=document_id,
            page_number=page_number,
            status="failed",
            error_information=f"Requested engine '{engine.engine_id}' is not available.",
        )

    @staticmethod
    def _apply_review_flag(res: NormalizedOCRResult, threshold: float) -> None:
        """Flag low-confidence or potential handwritten pages for human verification."""
        if res.extraction_status in ("success", "fallback_success") and res.confidence is not None:
            if res.confidence < threshold:
                res.metadata["needs_manual_review"] = True
                res.metadata["review_reason"] = (
                    f"Low OCR confidence ({res.confidence:.2f} < {threshold:.2f}) — "
                    "possible handwritten or degraded scan; verify manually."
                )


_registry_singleton: Optional[OCREngineRegistry] = None


def get_ocr_registry() -> OCREngineRegistry:
    global _registry_singleton
    if _registry_singleton is None:
        _registry_singleton = OCREngineRegistry()
    return _registry_singleton
