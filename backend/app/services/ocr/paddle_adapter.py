"""
PaddleOCR 3.x (PP-OCRv6) Adapter — CPU Optimized.
Uses PaddleOCR 3.7.0 `predict()` API with thread-safe singleton initialization,
tuned CPU threading & recognition batching, capped detection side length,
smart image resizing, batch page support, and offline local cache.
"""
import io
import os
import time
import threading
import logging
from typing import List, Optional
import numpy as np
from PIL import Image, ImageOps

os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
os.environ.setdefault("PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT", "False")

from app.config import settings
from app.schemas.ocr_schemas import NormalizedOCRResult
from .base import BaseOCREngine
from .normalizer import normalize_paddleocr_result, normalize_empty_or_failed
from .preprocessing import determine_skew_angle

logger = logging.getLogger(__name__)


class PaddleOCREngine(BaseOCREngine):
    """Singleton adapter for PaddleOCR 3.x PP-OCRv6 optimized for CPU execution."""

    def __init__(
        self,
        lang: str = "en",
        ocr_version: str = "PP-OCRv6",
        cpu_threads: Optional[int] = None,
        rec_batch_size: Optional[int] = None,
        det_limit_side_len: int = 960,
    ) -> None:
        self._lang = lang
        self._ocr_version = ocr_version
        self._cpu_threads = cpu_threads if cpu_threads is not None else settings.OCR_CPU_THREADS
        self._rec_batch_size = rec_batch_size if rec_batch_size is not None else settings.OCR_REC_BATCH_SIZE
        self._det_limit_side_len = det_limit_side_len
        self._lock = threading.Lock()
        self._pipeline = None
        self._init_error: Optional[str] = None
        self._pkg_version = self._detect_pkg_version()

    @staticmethod
    def _detect_pkg_version() -> str:
        try:
            import paddleocr
            return str(getattr(paddleocr, "__version__", "3.x"))
        except Exception:
            return "unavailable"

    @property
    def engine_id(self) -> str:
        return "paddleocr"

    @property
    def engine_version(self) -> str:
        return f"{self._pkg_version} ({self._ocr_version})"

    def is_available(self) -> bool:
        try:
            import paddleocr  # noqa: F401
            import paddle  # noqa: F401
            return True
        except Exception:
            return False

    def initialize(self) -> bool:
        """Load tuned PP-OCRv6 pipeline once in a thread-safe singleton."""
        if self._pipeline is not None:
            return True
        with self._lock:
            if self._pipeline is not None:
                return True
            try:
                t0 = time.perf_counter()
                from paddleocr import PaddleOCR

                self._pipeline = PaddleOCR(
                    lang=self._lang,
                    ocr_version=self._ocr_version,
                    use_doc_orientation_classify=False,
                    use_doc_unwarping=False,
                    use_textline_orientation=False,
                    text_det_limit_side_len=self._det_limit_side_len,
                    text_det_limit_type="max",
                    text_recognition_batch_size=self._rec_batch_size,
                    enable_mkldnn=False,
                    cpu_threads=self._cpu_threads,
                )
                self._init_error = None
                logger.info(
                    f"Initialized optimized PaddleOCR {self._pkg_version} ({self._ocr_version}) "
                    f"[threads={self._cpu_threads}, batch={self._rec_batch_size}, limit={self._det_limit_side_len}] "
                    f"in {time.perf_counter() - t0:.2f}s"
                )
                return True
            except Exception as exc:
                self._init_error = str(exc)
                logger.warning(f"PaddleOCR initialization failed: {type(exc).__name__}: {exc}")
                return False

    def _prepare_bgr_array(self, image_bytes: bytes, preprocess: bool = True) -> np.ndarray:
        """Decode image bytes, apply EXIF rotation, fast deskew/resize, and return BGR ndarray."""
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(image_bytes))).convert("RGB")
        if preprocess:
            w, h = img.size
            max_dim = max(w, h)
            # Upscale tiny scans (< 700px wide) cleanly
            if w < 700:
                scale = 1100.0 / float(w)
                img = img.resize((int(w * scale), int(h * scale)), resample=Image.Resampling.LANCZOS)
            # Downscale oversized (> 1800px) scans early to save CPU detection overhead
            elif max_dim > 1800:
                scale = 1400.0 / float(max_dim)
                img = img.resize((int(w * scale), int(h * scale)), resample=Image.Resampling.LANCZOS)

            angle = determine_skew_angle(img)
            if 1.5 <= abs(angle) <= 12.0:
                img = img.rotate(
                    angle,
                    resample=Image.Resampling.BICUBIC,
                    expand=True,
                    fillcolor=(255, 255, 255),
                )

            gray = np.array(img.convert("L"))
            if float(np.std(gray)) < 45.0:
                img = ImageOps.autocontrast(img, cutoff=1)

        rgb = np.array(img, dtype=np.uint8)
        return rgb[:, :, ::-1].copy()

    def process_image_bytes(
        self,
        image_bytes: bytes,
        document_id: Optional[str] = None,
        page_number: int = 1,
        preprocess: bool = True,
    ) -> NormalizedOCRResult:
        t0 = time.perf_counter()
        if not self.initialize() or self._pipeline is None:
            return normalize_empty_or_failed(
                engine=self.engine_id,
                engine_version=self.engine_version,
                document_id=document_id,
                page_number=page_number,
                status="failed",
                error_information=self._init_error or "PaddleOCR runtime not available.",
                processing_time_ms=(time.perf_counter() - t0) * 1000.0,
            )

        try:
            img_bgr = self._prepare_bgr_array(image_bytes, preprocess=preprocess)
            with self._lock:
                raw_results = self._pipeline.predict(img_bgr)
            elapsed = (time.perf_counter() - t0) * 1000.0

            norm = normalize_paddleocr_result(
                raw_results=raw_results,
                engine=self.engine_id,
                engine_version=self.engine_version,
                document_id=document_id,
                page_number=page_number,
                processing_time_ms=elapsed,
            )
            logger.info(
                f"PaddleOCR page={page_number} status={norm.extraction_status} "
                f"blocks={len(norm.text_blocks)} time={elapsed:.0f}ms"
            )
            return norm
        except Exception as exc:
            elapsed = (time.perf_counter() - t0) * 1000.0
            logger.warning(f"PaddleOCR inference error on page {page_number}: {type(exc).__name__}")
            return normalize_empty_or_failed(
                engine=self.engine_id,
                engine_version=self.engine_version,
                document_id=document_id,
                page_number=page_number,
                status="failed",
                error_information=f"PaddleOCR error: {str(exc)}",
                processing_time_ms=elapsed,
            )

    def process_batch(
        self,
        pages: List[tuple[int, bytes]],
        document_id: Optional[str] = None,
        preprocess: bool = True,
    ) -> List[NormalizedOCRResult]:
        """Run batched multi-page OCR inference for scanned PDFs."""
        if not pages:
            return []
        if not self.initialize() or self._pipeline is None:
            return [
                normalize_empty_or_failed(
                    engine=self.engine_id,
                    engine_version=self.engine_version,
                    document_id=document_id,
                    page_number=pnum,
                    status="failed",
                    error_information=self._init_error or "PaddleOCR runtime not available.",
                )
                for pnum, _ in pages
            ]

        t0 = time.perf_counter()
        bgr_list = []
        valid_indices = []
        results: List[Optional[NormalizedOCRResult]] = [None] * len(pages)

        for idx, (pnum, img_bytes) in enumerate(pages):
            try:
                bgr_list.append(self._prepare_bgr_array(img_bytes, preprocess=preprocess))
                valid_indices.append((idx, pnum))
            except Exception as exc:
                results[idx] = normalize_empty_or_failed(
                    engine=self.engine_id,
                    engine_version=self.engine_version,
                    document_id=document_id,
                    page_number=pnum,
                    status="failed",
                    error_information=f"Image decode error: {exc}",
                )

        if bgr_list:
            try:
                with self._lock:
                    raw_batch = self._pipeline.predict(bgr_list)
                per_page_ms = ((time.perf_counter() - t0) * 1000.0) / max(1, len(bgr_list))
                for b_idx, (orig_idx, pnum) in enumerate(valid_indices):
                    raw_item = [raw_batch[b_idx]] if b_idx < len(raw_batch) else []
                    results[orig_idx] = normalize_paddleocr_result(
                        raw_results=raw_item,
                        engine=self.engine_id,
                        engine_version=self.engine_version,
                        document_id=document_id,
                        page_number=pnum,
                        processing_time_ms=per_page_ms,
                    )
            except Exception as exc:
                for orig_idx, pnum in valid_indices:
                    results[orig_idx] = normalize_empty_or_failed(
                        engine=self.engine_id,
                        engine_version=self.engine_version,
                        document_id=document_id,
                        page_number=pnum,
                        status="failed",
                        error_information=f"Batch inference error: {exc}",
                    )

        return [r for r in results if r is not None]
