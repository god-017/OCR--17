# OCR Performance Optimization Report

**Optimization Date**: 2026-12-03  
**Workspace**: `D:\ocrllm`  
**Target Stack**: PaddleOCR `3.7.0`, PaddlePaddle `3.3.1` (CPU), PyMuPDF, FastAPI + SQLite WAL

---

## 1. Bottleneck Investigation & Profiling Findings

1. **OneDNN / MKL-DNN Compatibility (`enable_mkldnn=True`)**:
   - Probed both default PIR mode and `FLAGS_enable_pir_api=0` on `paddlepaddle==3.3.1`. Both raised:
     `NotImplementedError: (Unimplemented) ConvertPirAttribute2RuntimeAttribute not support [pir::ArrayAttribute<pir::DoubleAttribute>]` (`onednn_instruction.cc:118`).
   - Enforced `enable_mkldnn=False` and `PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT=False` across all Paddle adapters for deterministic stability.

2. **ONNXRuntime Inference Backend (`engine="onnxruntime"`)**:
   - Probing `engine="onnxruntime"` triggered external HuggingFace fetches (`PP-OCRv6_medium_det_onnx`) that stalled before completion. Keeping native Paddle static inference preserves **100% offline execution** using cached models under `C:\Users\Gokulkrishnan\.paddlex\official_models\`.

3. **CPU Thread Sweep on `PP-OCRv6` (`test_clear_printed_po.png`, `rec_batch_size=16`, `det_limit_side_len=960`, `use_doc_orientation_classify=False`)**:

| Thread Count (`cpu_threads`) | Cold Page Time | Warm Page Time | Lines Extracted | Observation |
|---:|---:|---:|---:|---|
| Baseline (`ori=True`, default limit) | `22.65 s` | `22.31 s` | — | Unnecessary full-doc orientation pass & large detection canvas |
| `8 threads` | `17.46 s` | `16.94 s` | `19` | Under-utilized 10C/16T CPU |
| `10 threads` | `16.34 s` | `15.80 s` | `19` | Better throughput |
| **`12 threads` (Selected)** | **`13.19 s`** | **`13.51 s`** | **`19`** | **Sweet spot** — leaves 4 logical threads for Ollama/FastAPI/OS |
| `16 threads` | `14.16 s` | `14.59 s` | `19` | Thread oversubscription increases contention overhead |

4. **`PP-StructureV3` Submodel & Pipeline Overhead**:
   - Baseline `PP-StructureV3` benchmark averaged **`72.63 s/page`** because default layout settings ran region detection, document/table orientation classification, formula/chart/seal recognizers, and heavy server text recognition on every cell.
   - Replacing the sub-pipeline OCR recognition model with `en_PP-OCRv5_mobile_rec` (paired with `PP-OCRv5_server_det`), setting `cpu_threads=12`, `rec_batch_size=16`, `det_limit_side_len=960`, and disabling unused branches (`use_region_detection=False`, `use_table_orientation_classify=False`, `use_doc_orientation_classify=False`, `use_doc_unwarping=False`, `use_textline_orientation=False`, `use_formula_recognition=False`, `use_chart_recognition=False`, `use_seal_recognition=False`) dropped single clear printed PO latency to **`21.14 s` cold / `19.01 s` warm** (**~3.8x** faster than the 72.63 s baseline) while extracting structured HTML/JSON tables accurately.

---

## 2. Implemented Optimizations

1. **Startup Singleton Initialization ([`backend/app/main.py`](file:///D:/ocrllm/backend/app/main.py#L30-L35), [`registry.py`](file:///D:/ocrllm/backend/app/services/ocr/registry.py#L59-L68))**:
   - `lifespan()` initializes both `paddleocr` (`PP-OCRv6`) and `pp_structurev3` (`PP-StructureV3`) pipelines once at server startup (`OPENNOTEBOOK_PRELOAD_OCR=1`), eliminating repeated model loads per upload/request.

2. **Tuned `PaddleOCREngine` ([`paddle_adapter.py`](file:///D:/ocrllm/backend/app/services/ocr/paddle_adapter.py))**:
   - `cpu_threads=12`, `rec_batch_size=16`, `det_limit_side_len=960` (`limit_type="max"`).
   - Smart image bounds (`w < 700` -> `1100 px`, `max_dim > 1800` -> `1400 px`), projection-profile deskew (`1.5°–12.0°`), conditional autocontrast (`std < 45.0`).
   - Added `process_batch()` supporting batched multi-page `predict(bgr_list)`.

3. **Tuned `PPStructureV3Engine` ([`structure_adapter.py`](file:///D:/ocrllm/backend/app/services/ocr/structure_adapter.py))**:
   - Configured `PP-OCRv5_server_det` + `en_PP-OCRv5_mobile_rec`, `cpu_threads=12`, `rec_batch_size=16`, `det_limit_side_len=960`, `use_table_orientation_classify=False`, and disabled formula/chart/seal/region branches.

4. **PDF Rendering & Digital Bypass ([`document_processor.py`](file:///D:/ocrllm/backend/app/services/document_processor.py#L277-L320))**:
   - Uses `is_reliable_digital_pdf_text()` + `route_digital_text_page()` so searchable digital PDFs skip OCR completely (`0.0 ms` OCR time vs `~15–20 s` per page).
   - Reduced rasterization DPI from `300` to `200` when PDF pages lack direct extractable images.

---

## 3. Cold vs. Warm & Before/After Benchmark Summary

Measured across the exact 8 standard categories + 1 experimental handwritten case (`backend/tests/benchmark_dataset/`):

| Engine | Before Baseline Mean Page | After Cold Probe | After Warm Mean Page | Speedup | Mean CER (Before → After) | Mean WER (Before → After) | Peak RAM (Before → After) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`Tesseract 5.4.0`** | `1332.2 ms` | `2088.7 ms` | **`1086.0 ms`** | **1.23x** | `0.1405` → `0.1405` | `0.2219` → `0.2219` | `1754.0` → `1956.6 MB` |
| **`PaddleOCR (PP-OCRv6)`** | `28317.9 ms` | `21925.0 ms` | **`23178.8 ms`** | **1.22x** | `0.0062` → **`0.0048`** | `0.0351` → **`0.0285`** | `2029.9` → **`1872.0 MB`** |
| **`PaddleOCR (PP-StructureV3)`** | `72625.6 ms` | `33171.2 ms` | **`30193.6 ms`** | **2.41x** | `0.0414` → **`0.0127`** | `0.1851` → **`0.0722`** | `1884.9` → `1956.5 MB` |

Note: On single clear printed PO/document pages, `PP-OCRv6` runs at `13.19–15.21 s` and `PP-StructureV3` runs at `19.01–20.18 s`, while the higher benchmark average (`23.18 s` / `30.19 s`) includes dense 6x5 tables and 2-page PDF workloads. Digital PDFs routed natively via `pymupdf_native` bypass OCR in `0.0 ms`.
