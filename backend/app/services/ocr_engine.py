"""
Unified OCR Engine Router.
Routes local OCR requests through OCREngineRegistry:
1. Primary Local OCR: PaddleOCR 3.x (PP-OCRv6 for text, PP-StructureV3 for layout/tables)
2. Optional Cloud Mode: Baidu Unlimited-OCR 2 (explicitly blocked for company documents)
"""
import io
import time
import logging
from typing import Optional, Tuple
from PIL import Image

from app.schemas.ocr_schemas import NormalizedOCRResult
from app.services.credential_manager import has_baidu_credentials
from app.services.baidu_ocr import BaiduOCRClient
from app.services.quota_tracker import check_baidu_quota_safety, record_ocr_usage
from app.services.ocr.registry import get_ocr_registry
from app.services.ocr.normalizer import normalize_empty_or_failed
from app.services.ocr.preprocessing import determine_skew_angle, preprocess_image_for_ocr

logger = logging.getLogger(__name__)


class OCREngineRouter:
    """Manages switching between Local OCR (PaddleOCR 3.x) and Cloud Baidu OCR."""

    @staticmethod
    def get_available_engines(is_company_document: bool = False) -> list[dict]:
        reg_status = get_ocr_registry().list_engines_status()
        paddle_info = reg_status.get("paddleocr", {})
        struct_info = reg_status.get("pp_structurev3", {})

        paddle_ok = bool(paddle_info.get("available"))
        struct_ok = bool(struct_info.get("available"))

        notes_str = (
            f"PaddleOCR: {paddle_info.get('engine_version', 'unavailable') if paddle_ok else 'Unavailable'}, "
            f"PP-StructureV3: {'Available' if struct_ok else 'Unavailable'}"
        )

        if is_company_document:
            return [
                {
                    "id": "local",
                    "name": "Local OCR (PaddleOCR PP-OCRv6 + PP-StructureV3)",
                    "description": "100% On-Device PaddleOCR with table structure parsing. Maximum privacy.",
                    "is_available": True,
                    "requires_cloud": False,
                    "notes": f"Verified Local Engine. Complies with Company Data Privacy Policy. ({notes_str})",
                },
                {
                    "id": "baidu",
                    "name": "Baidu Cloud OCR (Disabled)",
                    "description": "Cloud OCR is strictly disabled for company documents.",
                    "is_available": False,
                    "requires_cloud": True,
                    "notes": "POLICY ENFORCED: Company documents cannot leave this computer.",
                },
            ]

        return [
            {
                "id": "local",
                "name": "Local OCR (PaddleOCR 3.x)",
                "description": "PaddleOCR PP-OCRv6 & PP-StructureV3. Runs 100% locally.",
                "is_available": paddle_ok or struct_ok,
                "requires_cloud": False,
                "notes": notes_str,
            },
            {
                "id": "baidu",
                "name": "Baidu Unlimited-OCR 2",
                "description": "Cloud OCR using your own Baidu API credentials. Free monthly allowance.",
                "is_available": has_baidu_credentials(),
                "requires_cloud": True,
                "notes": "Requires user API Key & Secret Key. Free 2,000 pages/mo safety limit enforced.",
            },
        ]

    @staticmethod
    def run_local_ocr_normalized(
        image_bytes: bytes,
        preferred_engine: str = "paddleocr",
        document_id: Optional[str] = None,
        page_number: int = 1,
        preprocess: bool = True,
        has_tables_hint: bool = False,
    ) -> NormalizedOCRResult:
        """Execute local OCR via OCREngineRegistry and return canonical NormalizedOCRResult."""
        return get_ocr_registry().run_local_ocr(
            image_bytes=image_bytes,
            preferred_engine=preferred_engine,
            document_id=document_id,
            page_number=page_number,
            preprocess=preprocess,
            has_tables_hint=has_tables_hint,
        )

    @staticmethod
    def run_local_ocr_on_image(
        image_bytes: bytes,
        preprocess: bool = True,
        preferred_engine: str = "paddleocr",
    ) -> str:
        """Backwards-compatible helper returning extracted page text string."""
        norm = OCREngineRouter.run_local_ocr_normalized(
            image_bytes=image_bytes,
            preferred_engine=preferred_engine,
            preprocess=preprocess,
        )
        if norm.page_text.strip():
            return norm.page_text.strip()

        try:
            image = Image.open(io.BytesIO(image_bytes))
            return f"[Scanned page ({image.width}x{image.height}px) - {norm.engine} active, no high-confidence text detected]"
        except Exception:
            return "[Scanned page - no high-confidence text detected]"

    @staticmethod
    async def process_page_ocr_normalized(
        image_bytes: bytes,
        requested_engine: str = "local",
        db_session=None,
        document_id: Optional[str] = None,
        page_number: int = 1,
        is_company_document: bool = False,
        preferred_local_engine: str = "paddleocr",
    ) -> Tuple[NormalizedOCRResult, str, bool]:
        """
        Process a single page using requested engine and return:
        (NormalizedOCRResult, engine_label, quota_warning_triggered).
        """
        quota_warning = False

        if is_company_document:
            if requested_engine == "baidu":
                logger.error("Blocked attempt to route company document to Baidu Cloud OCR.")
                raise ValueError(
                    "Cloud OCR is strictly forbidden for company documents. All processing must remain local."
                )

            norm = OCREngineRouter.run_local_ocr_normalized(
                image_bytes=image_bytes,
                preferred_engine=preferred_local_engine,
                document_id=document_id,
                page_number=page_number,
                preprocess=True,
            )
            if db_session:
                record_ocr_usage(db_session, "local", 1, document_id)
            label = f"local ({norm.engine})"
            return norm, label, False

        if requested_engine == "baidu":
            if db_session:
                is_safe, reason, _stats = check_baidu_quota_safety(db_session, incoming_pages=1)
                if not is_safe:
                    logger.warning(f"Baidu quota safety cut-off: {reason}. Falling back to Local OCR.")
                    quota_warning = True
                    norm = OCREngineRouter.run_local_ocr_normalized(
                        image_bytes=image_bytes,
                        preferred_engine=preferred_local_engine,
                        document_id=document_id,
                        page_number=page_number,
                        preprocess=True,
                    )
                    if db_session:
                        record_ocr_usage(db_session, "local", 1, document_id)
                    return norm, "local (quota safety fallback)", quota_warning

            try:
                t0 = time.perf_counter()
                client = BaiduOCRClient()
                text = await client.recognize_image_bytes(image_bytes)
                elapsed = (time.perf_counter() - t0) * 1000.0
                if db_session:
                    record_ocr_usage(db_session, "baidu", 1, document_id)
                norm = NormalizedOCRResult(
                    document_id=document_id,
                    engine="baidu",
                    engine_version="Baidu Unlimited-OCR 2",
                    page_number=page_number,
                    page_text=text,
                    extraction_status="success" if text.strip() else "empty_page",
                    processing_time_ms=round(elapsed, 2),
                )
                return norm, "baidu", False
            except Exception as e:
                logger.error(f"Baidu OCR call failed ({type(e).__name__}); falling back to Local OCR.")
                norm = OCREngineRouter.run_local_ocr_normalized(
                    image_bytes=image_bytes,
                    preferred_engine=preferred_local_engine,
                    document_id=document_id,
                    page_number=page_number,
                    preprocess=True,
                )
                if db_session:
                    record_ocr_usage(db_session, "local", 1, document_id)
                return norm, "local (cloud fallback)", True

        # Default Local OCR (supports "local", "paddleocr", "pp_structurev3")
        pref = preferred_local_engine
        if requested_engine in ("paddleocr", "pp_structurev3"):
            pref = requested_engine

        norm = OCREngineRouter.run_local_ocr_normalized(
            image_bytes=image_bytes,
            preferred_engine=pref,
            document_id=document_id,
            page_number=page_number,
            preprocess=True,
        )
        if db_session:
            record_ocr_usage(db_session, "local", 1, document_id)
        engine_label = f"local ({norm.engine})" if norm.engine != "local" else "local"
        return norm, engine_label, False

    @staticmethod
    async def process_page_ocr(
        image_bytes: bytes,
        requested_engine: str = "local",
        db_session=None,
        document_id: Optional[str] = None,
        is_company_document: bool = False,
        page_number: int = 1,
    ) -> Tuple[str, str, bool]:
        """Backwards-compatible async OCR method returning (extracted_text, engine_used, quota_warning)."""
        norm, engine_used, quota_warning = await OCREngineRouter.process_page_ocr_normalized(
            image_bytes=image_bytes,
            requested_engine=requested_engine,
            db_session=db_session,
            document_id=document_id,
            page_number=page_number,
            is_company_document=is_company_document,
        )
        text = norm.page_text.strip()
        if not text:
            try:
                image = Image.open(io.BytesIO(image_bytes))
                text = f"[Scanned page ({image.width}x{image.height}px) - {norm.engine} active, no high-confidence text detected]"
            except Exception:
                text = "[Scanned page - no high-confidence text detected]"
        return text, engine_used, quota_warning
