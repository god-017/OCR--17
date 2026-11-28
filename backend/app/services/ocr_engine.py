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

from PIL import Image, ImageEnhance, ImageOps, ImageFilter
import numpy as np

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
        r"D:\ocrllm\installer_staging\runtime\tesseract\tesseract.exe",
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "runtime", "tesseract", "tesseract.exe")
    ]
    for cand in candidate_tesseract_paths:
        if cand and os.path.exists(cand):
            pytesseract.pytesseract.tesseract_cmd = cand
            break
    pytesseract.get_tesseract_version()
    _TESSERACT_AVAILABLE = True
except Exception:
    _TESSERACT_AVAILABLE = False

def determine_skew_angle(image: Image.Image) -> float:
    """
    Detect document skew angle (-10 to +10 deg) using horizontal projection profile variance.
    Returns the angle needed to un-rotate the image to horizontal.
    """
    try:
        gray = image.convert("L")
        w, h = gray.size
        if w > 800:
            scale = 800.0 / float(w)
            gray = gray.resize((800, int(h * scale)), resample=Image.Resampling.BILINEAR)

        arr = np.array(gray)
        bin_arr = (arr < 135).astype(np.float32)

        best_correction_angle = 0.0
        max_variance = 0.0

        for angle in np.arange(-10.0, 10.5, 0.5):
            if angle == 0.0:
                rot_arr = bin_arr
            else:
                rot_img = Image.fromarray((bin_arr * 255).astype(np.uint8)).rotate(
                    angle, resample=Image.Resampling.BILINEAR, fillcolor=0
                )
                rot_arr = np.array(rot_img) > 0

            proj = np.sum(rot_arr, axis=1)
            var = float(np.var(proj))
            if var > max_variance:
                max_variance = var
                best_correction_angle = angle

        return best_correction_angle
    except Exception as e:
        logger.debug(f"Skew estimation note: {e}")
        return 0.0

def preprocess_image_for_ocr(
    image: Image.Image,
    enable_deskew: bool = True,
    enable_contrast: bool = True
) -> Image.Image:
    """
    Optimized preprocessing for local Tesseract OCR:
    1. Deskewing using horizontal projection profile
    2. Resolution upscaling only for severely undersized images (< 700px width)
    3. Mild autocontrast enhancement preserving font stroke geometry
    """
    processed = image.copy()

    # 1. Deskewing
    if enable_deskew:
        correction_angle = determine_skew_angle(processed)
        if abs(correction_angle) >= 0.5:
            processed = processed.rotate(
                correction_angle,
                resample=Image.Resampling.BICUBIC,
                expand=True,
                fillcolor=(255, 255, 255)
            )

    # 2. Upscale only if image is tiny (< 700px width)
    w, h = processed.size
    if w < 700:
        scale = 1200.0 / float(w)
        processed = processed.resize((int(w * scale), int(h * scale)), resample=Image.Resampling.LANCZOS)

    # 3. Contrast adjustment
    if enable_contrast:
        gray = processed.convert("L")
        # Check standard deviation of grayscale intensities
        stat_arr = np.array(gray)
        if np.std(stat_arr) < 50:  # Low contrast image
            processed = ImageOps.autocontrast(gray, cutoff=1)
        else:
            processed = gray
    else:
        processed = processed.convert("L")

    return processed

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
    def get_available_engines(is_company_document: bool = False) -> list[dict]:
        if is_company_document:
            return [
                {
                    "id": "local",
                    "name": "Local OCR (Tesseract + Preprocessing)",
                    "description": "100% On-Device OCR with deskewing and contrast optimization. Maximum privacy.",
                    "is_available": True,
                    "requires_cloud": False,
                    "notes": "Verified Local Engine. Complies with Company Data Privacy Policy."
                },
                {
                    "id": "baidu",
                    "name": "Baidu Cloud OCR (Disabled)",
                    "description": "Cloud OCR is strictly disabled for company documents.",
                    "is_available": False,
                    "requires_cloud": True,
                    "notes": "POLICY ENFORCED: Company documents cannot leave this computer."
                }
            ]

        return [
            {
                "id": "local",
                "name": "Local OCR",
                "description": "Tesseract + Advanced Preprocessing. Runs 100% on this PC with total privacy.",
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
    def run_local_ocr_on_image(image_bytes: bytes, preprocess: bool = True) -> str:
        """Run local OCR (Preprocessing -> Tesseract -> Paddle fallback)."""
        image = Image.open(io.BytesIO(image_bytes))

        # Apply image preprocessing (upscaling, deskewing, noise reduction, contrast enhancement)
        processed_img = preprocess_image_for_ocr(image) if preprocess else image

        # 1. Primary: Tesseract OCR with preprocessing
        if _TESSERACT_AVAILABLE:
            try:
                import pytesseract
                candidate_tesseract_paths = [
                    shutil.which("tesseract"),
                    os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
                    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
                    r"D:\ocrllm\installer_staging\runtime\tesseract\tesseract.exe",
                ]
                for cand in candidate_tesseract_paths:
                    if cand and os.path.exists(cand):
                        pytesseract.pytesseract.tesseract_cmd = cand
                        break
                
                # Use psm 6 (assume uniform block of text) or psm 3 (fully automatic)
                text = pytesseract.image_to_string(processed_img, config="--psm 3")
                if not text.strip():
                    # Retry with raw image if preprocessing was too aggressive
                    text = pytesseract.image_to_string(image)
                if text.strip():
                    return text.strip()
            except Exception as e:
                logger.warning(f"Tesseract OCR failed: {e}")

        # 2. Try PaddleOCR if available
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
                logger.warning(f"PaddleOCR processing error: {e}")

        # 3. Fallback: return descriptive note based on installed engine status
        if _TESSERACT_AVAILABLE:
            return f"[Scanned page ({image.width}x{image.height}px) - Tesseract OCR active, no high-confidence text detected]"
        return f"[Image document: {image.width}x{image.height}px - Local OCR engines (Tesseract) can be activated]"

    @staticmethod
    async def process_page_ocr(
        image_bytes: bytes,
        requested_engine: str = "local",
        db_session = None,
        document_id: Optional[str] = None,
        is_company_document: bool = False
    ) -> Tuple[str, str, bool]:
        """
        Process single page OCR using the requested engine.
        Enforces strict company data privacy: if is_company_document=True, Cloud OCR is blocked.
        Returns: (extracted_text, engine_used, quota_warning_triggered)
        """
        quota_warning = False

        # STRICT PRIVACY ENFORCEMENT
        if is_company_document:
            if requested_engine == "baidu":
                logger.error("Attempted to request Baidu Cloud OCR for a company document. Blocked.")
                raise ValueError("Cloud OCR is strictly forbidden for company documents. All processing must remain local.")
            
            # Local-only processing
            text = OCREngineRouter.run_local_ocr_on_image(image_bytes, preprocess=True)
            if db_session:
                record_ocr_usage(db_session, "local", 1, document_id)
            return text, "local_tesseract", False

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
        text = OCREngineRouter.run_local_ocr_on_image(image_bytes, preprocess=True)
        if db_session:
            record_ocr_usage(db_session, "local", 1, document_id)
        return text, "local", False
