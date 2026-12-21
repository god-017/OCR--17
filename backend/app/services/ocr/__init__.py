"""
Unified OCR Engine Package for OpenNotebook AI.
Provides engine abstraction, PaddleOCR 3.x (PP-OCRv6 & PP-StructureV3) adapters,
engine registry, preprocessing utilities, and shared output normalizer.
"""
from .base import BaseOCREngine
from .normalizer import (
    normalize_paddleocr_result,
    normalize_pp_structurev3_result,
    normalize_empty_or_failed,
)
from .preprocessing import determine_skew_angle, preprocess_image_for_ocr
from .registry import OCREngineRegistry, get_ocr_registry

__all__ = [
    "BaseOCREngine",
    "OCREngineRegistry",
    "get_ocr_registry",
    "normalize_paddleocr_result",
    "normalize_pp_structurev3_result",
    "normalize_empty_or_failed",
    "determine_skew_angle",
    "preprocess_image_for_ocr",
]
