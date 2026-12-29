"""
Pre-download / Warm Initialize PaddleOCR 3.x (PP-OCRv6 & PP-StructureV3) into persistent storage.
Run during deployment setup (`install.ps1` / container warm-up) so runtime restarts stay offline-fast.
"""
import os
import sys
from pathlib import Path

ROOT_BACKEND = Path(__file__).resolve().parents[2] / "backend"
if str(ROOT_BACKEND) not in sys.path:
    sys.path.insert(0, str(ROOT_BACKEND))

from app.config import settings
from app.services.ocr.registry import get_ocr_registry


def main() -> int:
    print(f"Pre-initializing PaddleOCR models into: {settings.MODELS_DIR / 'paddleocr'}")
    os.environ["PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK"] = "False"
    reg = get_ocr_registry()
    res = reg.initialize_startup_pipelines(preload_structure=True)
    print(f"OCR model cache initialization results: {res}")
    return 0 if all(res.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
