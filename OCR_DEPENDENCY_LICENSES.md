# OCR DEPENDENCY LICENSES & MODEL NOTICES
**OpenNotebook AI — Phase 9 Packaging & Licensing Audit**  
**Date**: 2026-12-02

---

## 1. Installed OCR & Runtime Packages (`.venv`)

| Package | Pinned Version | License | Purpose |
|---|---|---|---|
| `paddlepaddle` | `3.3.1` | Apache License 2.0 | Deep learning inference runtime (CPU x64) |
| `paddleocr` | `3.7.0` (`[doc-parser]`) | Apache License 2.0 | PP-OCRv6 & PP-StructureV3 pipelines |
| `paddlex` | `3.7.2` | Apache License 2.0 | Underlying inference pipeline orchestration |
| `opencv-contrib-python` | `4.10.0.84` | Apache License 2.0 | Image array transforms for PaddleX |
| `numpy` | `2.3.5` | BSD-3-Clause | Tensor / array numeric operations |
| `scipy` | `1.17.1` | BSD-3-Clause | Geometry & post-processing utilities |
| `shapely` | `2.2.0` | BSD-3-Clause | Polygon/bounding box geometry |
| `pyclipper` | `1.4.0` | MIT | Text detection polygon unclipping |
| `pypdfium2` | `5.15.2` | Apache 2.0 / BSD-3-Clause | PDF rendering support in PaddleX |
| `pymupdf` | `2.1` | GNU AGPL v3 / Commercial | Primary PDF text & thumbnail rendering |
| `pytesseract` | `0.3.13` | Apache License 2.0 | Fallback wrapper for Tesseract OCR 5.4.0 |
| `psutil` | `7.2.2` | BSD-3-Clause | Process RAM resource telemetry |

---

## 2. Cached PaddleOCR 3.x Local Models (`%USERPROFILE%\.paddlex\official_models`)

All 13 models below were verified present locally (total size: **1,170.5 MB**):

| Model Directory | Role | Pipeline | License |
|---|---|---|---|
| `PP-OCRv6_medium_det` | Text detection | `PP-OCRv6` | Apache 2.0 |
| `PP-OCRv6_medium_rec` | Text recognition (EN/Latin/Multi) | `PP-OCRv6` | Apache 2.0 |
| `PP-LCNet_x1_0_doc_ori` | 0/90/180/270 doc orientation | Shared | Apache 2.0 |
| `PP-LCNet_x1_0_textline_ori` | Line orientation classification | Shared | Apache 2.0 |
| `PP-DocBlockLayout` | Layout block segmentation | `PP-StructureV3` | Apache 2.0 |
| `PP-DocLayout_plus-L` | High-precision document layout | `PP-StructureV3` | Apache 2.0 |
| `PP-OCRv5_server_det` | Structured pipeline detection | `PP-StructureV3` | Apache 2.0 |
| `PP-OCRv5_server_rec` | Structured pipeline recognition | `PP-StructureV3` | Apache 2.0 |
| `PP-LCNet_x1_0_table_cls` | Wired vs wireless table classifier | `PP-StructureV3` | Apache 2.0 |
| `SLANeXt_wired` | Wired table structure parser | `PP-StructureV3` | Apache 2.0 |
| `SLANet_plus` | Wireless table structure parser | `PP-StructureV3` | Apache 2.0 |
| `RT-DETR-L_wired_table_cell_det` | Wired table cell detector | `PP-StructureV3` | Apache 2.0 |
| `RT-DETR-L_wireless_table_cell_det` | Wireless table cell detector | `PP-StructureV3` | Apache 2.0 |

---

## 3. Packaging & Redistribution Notes

1. **Tesseract Fallback**: Retained cleanly in `installer_staging/runtime/tesseract/` (`LICENSES/LICENSE_TESSERACT.txt` preserved).
2. **PaddleOCR / PaddlePaddle Attribution**: Apache License 2.0 requires retaining copyright notices and `LICENSE` / `NOTICE` files when redistributing binaries and model weights.
3. **PyInstaller / Inno Setup Considerations**: When packaging `OpenNotebookAI_Setup.exe` after migration:
   - Collect `paddle`, `paddleocr`, `paddlex`, `cv2`, `shapely`, `pyclipper`, `scipy`, `yaml` in `test_pyinstaller.py` / `OpenNotebookAI.spec`.
   - Bundle `%USERPROFILE%\.paddlex\official_models` (~1.17 GB) into `{app}\models\paddlex` and set `PADDLE_PDX_CACHE_HOME` + `PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True` in `run_desktop.py` so clean offline Windows 11 machines require zero internet downloads.
   - Note: Total installer footprint will increase by ~1.2–1.5 GB (models + Paddle runtime wheels) when re-packaged.
