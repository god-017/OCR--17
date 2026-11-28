"""
Unified OCR Engine Router.
Supports:
1. Mode A: Local OCR (PaddleOCR primary, Tesseract fallback, PyMuPDF native)
2. Mode B: Baidu Unlimited-OCR 2 (with BYOK credentials and 2,000 pages free quota safety)
"""
import io
import os
import shutil
import logging
from typing import Optional, Tuple
from PIL import Image

from app.services.credential_manager import has_baidu_credentials
from app.services.baidu_ocr import BaiduOCRClient, BaiduOCRError
from app.services.quota_tracker import check_baidu_quota_safety, record_ocr_usage

logger = logging.getLogger(__name__)

# Check Tesseract availability and configure path
_TESSERACT_AVAILABLE = False
try:
    import pytesseract
    candidate_tesseract_paths = [
        shutil.which("tesseract"),
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ]
    for cand in candidate_tesseract_paths:
        if cand and os.path.exists(cand):
            pytesseract.pytesseract.tesseract_cmd = cand
            break
    pytesseract.get_tesseract_version()
    _TESSERACT_AVAILABLE = True
except Exception:
    _TESSERACT_AVAILABLE = False

# Check PaddleOCR availability
_PADDLE_AVAILABLE = False
_paddle_instance = None
try:
    from paddleocr import PaddleOCR
    # Lazy loaded when first called
    _PADDLE_AVAILABLE = True
except Exception:
    _PADDLE_AVAILABLE = False

def get_paddle_engine():
    global _paddle_instance
    if _paddle_instance is None and _PADDLE_AVAILABLE:
        try:
            # Initialize lightweight English/multilingual PaddleOCR
            _paddle_instance = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
        except Exception as e:
            logger.warning(f"PaddleOCR failed to initialize: {e}")
            _paddle_instance = False
    return _paddle_instance

class OCREngineRouter:
    """Manages switching between Local OCR and Cloud Baidu OCR."""

    @staticmethod
    def get_available_engines() -> list[dict]:
        return [
            {
                "id": "local",
                "name": "Local OCR",
                "description": "PaddleOCR + Tesseract. Runs 100% on this PC with total privacy.",
                "is_available": True,
                "requires_cloud": False,
                "notes": f"Tesseract: {'Installed' if _TESSERACT_AVAILABLE else 'Fallback image reader'}, Paddle: {'Available' if _PADDLE_AVAILABLE else 'Optional'}"
            },
            {
                "id": "baidu",
                "name": "Baidu Unlimited-OCR 2",
                "description": "Cloud OCR using your own Baidu API credentials. Free monthly allowance.",
                "is_available": has_baidu_credentials(),
                "requires_cloud": True,
                "notes": "Requires user API Key & Secret Key. Free 2,000 pages/mo safety limit enforced."
            }
        ]

    @staticmethod
    def run_local_ocr_on_image(image_bytes: bytes) -> str:
        """Run local OCR (PaddleOCR -> Tesseract fallback -> basic Image metadata)."""
        image = Image.open(io.BytesIO(image_bytes))

        # 1. Try PaddleOCR
        paddle = get_paddle_engine()
        if paddle:
            try:
                import numpy as np
                img_np = np.array(image.convert("RGB"))
                result = paddle.ocr(img_np, cls=True)
                lines = []
                if result and result[0]:
                    for line in result[0]:
                        if len(line) > 1 and len(line[1]) > 0:
                            lines.append(line[1][0])
                if lines:
                    return "\n".join(lines)
            except Exception as e:
                logger.warning(f"PaddleOCR processing error: {e}; falling back to Tesseract.")

        # 2. Try Tesseract
        if _TESSERACT_AVAILABLE:
            try:
                import pytesseract
                # Ensure binary command path is configured
                candidate_tesseract_paths = [
                    shutil.which("tesseract"),
                    os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
                    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
                ]
                for cand in candidate_tesseract_paths:
                    if cand and os.path.exists(cand):
                        pytesseract.pytesseract.tesseract_cmd = cand
                        break
                text = pytesseract.image_to_string(image)
                if text.strip():
                    return text.strip()
            except Exception as e:
                logger.warning(f"Tesseract OCR failed: {e}")

        # 3. Fallback: return descriptive note based on installed engine status
        if _TESSERACT_AVAILABLE:
            return f"[Scanned page ({image.width}x{image.height}px) - Tesseract OCR active, no high-confidence text detected]"
        return f"[Image document: {image.width}x{image.height}px - Local OCR engines (PaddleOCR/Tesseract) can be activated]"

    @staticmethod
    async def process_page_ocr(
        image_bytes: bytes,
        requested_engine: str = "local",
        db_session = None,
        document_id: Optional[str] = None
    ) -> Tuple[str, str, bool]:
        """
        Process single page OCR using the requested engine.
        Returns: (extracted_text, engine_used, quota_warning_triggered)
        """
        quota_warning = False

        if requested_engine == "baidu":
            # Safety check before sending to Baidu cloud
            if db_session:
                is_safe, reason, stats = check_baidu_quota_safety(db_session, incoming_pages=1)
                if not is_safe:
                    logger.warning(f"Baidu quota safety cut-off: {reason}. Falling back to Local OCR.")
                    quota_warning = True
                    text = OCREngineRouter.run_local_ocr_on_image(image_bytes)
                    if db_session:
                        record_ocr_usage(db_session, "local", 1, document_id)
                    return text, "local (quota safety fallback)", quota_warning

            # Try Baidu OCR
            try:
                client = BaiduOCRClient()
                text = await client.recognize_image_bytes(image_bytes)
                if db_session:
                    record_ocr_usage(db_session, "baidu", 1, document_id)
                return text, "baidu", False
            except Exception as e:
                logger.error(f"Baidu OCR call failed ({e}); safely falling back to Local OCR.")
                text = OCREngineRouter.run_local_ocr_on_image(image_bytes)
                if db_session:
                    record_ocr_usage(db_session, "local", 1, document_id)
                return text, "local (cloud fallback)", True

        # Default Local OCR
        text = OCREngineRouter.run_local_ocr_on_image(image_bytes)
        if db_session:
            record_ocr_usage(db_session, "local", 1, document_id)
        return text, "local", False
