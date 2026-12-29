"""
PP-StructureV3 Adapter (Document Layout & Table Extraction) — CPU Optimized.
Uses PaddleOCR 3.7.0 `PPStructureV3` with fast mobile recognition (`en_PP-OCRv5_mobile_rec`),
tuned CPU threads & batching, disabled formula/chart/seal/region overhead,
and `use_table_orientation_classify=False` (~3.8x faster on CPU while preserving HTML/JSON tables).
"""
import io
import os
import time
import threading
import logging
from typing import Optional
import numpy as np
from PIL import Image, ImageOps

os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
os.environ.setdefault("PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT", "False")

from app.config import settings
from app.schemas.ocr_schemas import NormalizedOCRResult
from .base import BaseOCREngine
from .normalizer import normalize_pp_structurev3_result, normalize_empty_or_failed
from .preprocessing import determine_skew_angle

logger = logging.getLogger(__name__)


class PPStructureV3Engine(BaseOCREngine):
    """Singleton adapter for PaddleOCR 3.x PP-StructureV3 optimized for tables & PO layouts."""

    def __init__(
        self,
        cpu_threads: Optional[int] = None,
        rec_batch_size: Optional[int] = None,
        det_limit_side_len: int = 960,
    ) -> None:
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
        return "pp_structurev3"

    @property
    def engine_version(self) -> str:
        return f"{self._pkg_version} (PP-StructureV3 / en_PP-OCRv5_mobile)"

    @property
    def supports_tables(self) -> bool:
        return True

    def is_available(self) -> bool:
        try:
            from paddleocr import PPStructureV3  # noqa: F401
            import paddle  # noqa: F401
            return True
        except Exception:
            return False

    def initialize(self) -> bool:
        """Load tuned PP-StructureV3 pipeline once in a thread-safe singleton."""
        if self._pipeline is not None:
            return True
        with self._lock:
            if self._pipeline is not None:
                return True
            try:
                t0 = time.perf_counter()
                from paddleocr import PPStructureV3

                self._pipeline = PPStructureV3(
                    text_detection_model_name="PP-OCRv5_server_det",
                    text_recognition_model_name="en_PP-OCRv5_mobile_rec",
                    text_recognition_batch_size=self._rec_batch_size,
                    text_det_limit_side_len=self._det_limit_side_len,
                    text_det_limit_type="max",
                    use_doc_orientation_classify=False,
                    use_doc_unwarping=False,
                    use_textline_orientation=False,
                    use_table_recognition=True,
                    use_formula_recognition=False,
                    use_chart_recognition=False,
                    use_seal_recognition=False,
                    use_region_detection=False,
                    enable_mkldnn=False,
                    cpu_threads=self._cpu_threads,
                )
                self._init_error = None
                logger.info(
                    f"Initialized optimized PPStructureV3 {self._pkg_version} "
                    f"[threads={self._cpu_threads}, batch={self._rec_batch_size}, limit={self._det_limit_side_len}] "
                    f"in {time.perf_counter() - t0:.2f}s"
                )
                return True
            except Exception as exc:
                self._init_error = str(exc)
                logger.warning(f"PPStructureV3 initialization failed: {type(exc).__name__}: {exc}")
                return False

    def _prepare_bgr_array(self, image_bytes: bytes, preprocess: bool = True) -> np.ndarray:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(image_bytes))).convert("RGB")
        if preprocess:
            w, h = img.size
            max_dim = max(w, h)
            if w < 700:
                scale = 1100.0 / float(w)
                img = img.resize((int(w * scale), int(h * scale)), resample=Image.Resampling.LANCZOS)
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
                error_information=self._init_error or "PP-StructureV3 runtime not available.",
                processing_time_ms=(time.perf_counter() - t0) * 1000.0,
            )

        try:
            img_bgr = self._prepare_bgr_array(image_bytes, preprocess=preprocess)
            with self._lock:
                raw_results = self._pipeline.predict(
                    img_bgr,
                    use_table_orientation_classify=False,
                )
            elapsed = (time.perf_counter() - t0) * 1000.0

            norm = normalize_pp_structurev3_result(
                raw_results=raw_results,
                engine=self.engine_id,
                engine_version=self.engine_version,
                document_id=document_id,
                page_number=page_number,
                processing_time_ms=elapsed,
            )
            logger.info(
                f"PPStructureV3 page={page_number} status={norm.extraction_status} "
                f"tables={len(norm.tables)} time={elapsed:.0f}ms"
            )
            return norm
        except Exception as exc:
            elapsed = (time.perf_counter() - t0) * 1000.0
            logger.warning(f"PPStructureV3 inference error on page {page_number}: {type(exc).__name__}")
            return normalize_empty_or_failed(
                engine=self.engine_id,
                engine_version=self.engine_version,
                document_id=document_id,
                page_number=page_number,
                status="failed",
                error_information=f"PPStructureV3 error: {str(exc)}",
                processing_time_ms=elapsed,
            )
