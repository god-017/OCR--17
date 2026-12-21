"""
Shared Image Preprocessing Utilities for Local OCR (Deskew & Adaptive Contrast).
Pure Pillow + NumPy implementation.
"""
import numpy as np
from PIL import Image, ImageOps


def determine_skew_angle(image: Image.Image) -> float:
    """Detect slight document skew angle (-10 to +10 deg) using horizontal projection variance."""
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
    except Exception:
        return 0.0


def preprocess_image_for_ocr(
    image: Image.Image,
    enable_deskew: bool = True,
    enable_contrast: bool = True,
) -> Image.Image:
    """Deskew, gently upscale tiny images, and normalize low-contrast scans."""
    processed = ImageOps.exif_transpose(image).copy()

    if enable_deskew:
        correction_angle = determine_skew_angle(processed)
        if abs(correction_angle) >= 0.5:
            processed = processed.rotate(
                correction_angle,
                resample=Image.Resampling.BICUBIC,
                expand=True,
                fillcolor=(255, 255, 255),
            )

    w, h = processed.size
    if w < 700:
        scale = 1200.0 / float(w)
        processed = processed.resize((int(w * scale), int(h * scale)), resample=Image.Resampling.LANCZOS)

    gray = processed.convert("L")
    if enable_contrast:
        stat_arr = np.array(gray)
        if np.std(stat_arr) < 50:
            return ImageOps.autocontrast(gray, cutoff=1)
    return gray
