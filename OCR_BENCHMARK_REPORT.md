# OCR BENCHMARK REPORT — TESSERACT vs PADDLEOCR 3.x (PP-OCRv6 & PP-StructureV3)
**Benchmark Date**: 2026-12-02  
**Hardware**: Windows 11 x64, 23.71 GB RAM, CPU Execution (`paddlepaddle==3.3.1` CPU wheel; RTX 3050 reserved for Ollama LLM)  
**Dataset Location**: `backend/tests/benchmark_dataset/` (9 reproducible categories with `ground_truth.json`)  
**CSV Data**: [`OCR_BENCHMARK_RESULTS.csv`](file:///D:/ocrllm/OCR_BENCHMARK_RESULTS.csv)

---

## 1. Per-Document Comparative Benchmark Results (Measured)

| Category | Engine | Pages | CER ↓ | WER ↓ | Table Cell Acc ↑ | PO Field Acc ↑ | Avg Page (ms) | Total Time (ms) | Peak RAM (MB) | Failed Pages |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Digital PDF (Rasterized Page OCR Check) | `Tesseract 5.4.0` | 1 | 0.0027 | 0.0152 | N/A | 100.0% | 1482.5 | 1531.9 | 1754.0 | 0 |
| Digital PDF (Rasterized Page OCR Check) | `PaddleOCR 3.7.0 (PP-OCRv6)` | 1 | 0.0000 | 0.0000 | N/A | 100.0% | 39255.4 | 39312.5 | 2029.9 | 0 |
| Digital PDF (Rasterized Page OCR Check) | `PaddleOCR 3.7.0 (PP-StructureV3)` | 1 | 0.0477 | 0.3636 | N/A | 100.0% | 128954.9 | 129052.7 | 1884.9 | 0 |
| Scanned PDF | `Tesseract 5.4.0` | 1 | 0.1680 | 0.2632 | 60.0% | 55.6% | 2314.9 | 2357.6 | 700.9 | 0 |
| Scanned PDF | `PaddleOCR 3.7.0 (PP-OCRv6)` | 1 | 0.0000 | 0.0000 | 100.0% | 100.0% | 34456.5 | 34500.0 | 974.3 | 0 |
| Scanned PDF | `PaddleOCR 3.7.0 (PP-StructureV3)` | 1 | 0.0028 | 0.0351 | 100.0% | 100.0% | 89007.9 | 89080.3 | 974.5 | 0 |
| Mobile-Photographed PO | `Tesseract 5.4.0` | 1 | 0.0000 | 0.0000 | 100.0% | 100.0% | 1906.3 | 1958.0 | 804.4 | 0 |
| Mobile-Photographed PO | `PaddleOCR 3.7.0 (PP-OCRv6)` | 1 | 0.0000 | 0.0000 | 100.0% | 100.0% | 23825.7 | 23872.7 | 1062.6 | 0 |
| Mobile-Photographed PO | `PaddleOCR 3.7.0 (PP-StructureV3)` | 1 | 0.0303 | 0.2632 | 93.3% | 100.0% | 51604.3 | 51652.6 | 1541.3 | 0 |
| Multipage Document (2 Pages) | `Tesseract 5.4.0` | 2 | 0.1716 | 0.2766 | 60.0% | 55.6% | 1087.2 | 2265.5 | 1560.0 | 0 |
| Multipage Document (2 Pages) | `PaddleOCR 3.7.0 (PP-OCRv6)` | 2 | 0.0000 | 0.0000 | 100.0% | 100.0% | 29806.4 | 59702.3 | 1525.4 | 0 |
| Multipage Document (2 Pages) | `PaddleOCR 3.7.0 (PP-StructureV3)` | 2 | 0.0033 | 0.0426 | 100.0% | 100.0% | 62851.3 | 125813.2 | 1630.7 | 0 |
| Rotated Page (+6.5 deg) | `Tesseract 5.4.0` | 1 | 0.0661 | 0.1404 | 100.0% | 100.0% | 1201.6 | 1242.6 | 1631.1 | 0 |
| Rotated Page (+6.5 deg) | `PaddleOCR 3.7.0 (PP-OCRv6)` | 1 | 0.0000 | 0.0000 | 100.0% | 100.0% | 27896.1 | 27950.4 | 1520.3 | 0 |
| Rotated Page (+6.5 deg) | `PaddleOCR 3.7.0 (PP-StructureV3)` | 1 | 0.0055 | 0.0702 | 93.3% | 100.0% | 66819.6 | 66867.4 | 1634.1 | 0 |
| Low-Resolution Scan (~72 DPI) | `Tesseract 5.4.0` | 1 | 0.6391 | 0.8772 | 0.0% | 11.1% | 681.9 | 731.1 | 1634.2 | 0 |
| Low-Resolution Scan (~72 DPI) | `PaddleOCR 3.7.0 (PP-OCRv6)` | 1 | 0.0496 | 0.2807 | 60.0% | 66.7% | 19226.7 | 19283.0 | 1592.7 | 0 |
| Low-Resolution Scan (~72 DPI) | `PaddleOCR 3.7.0 (PP-StructureV3)` | 1 | 0.2369 | 0.6491 | 46.7% | 66.7% | 54569.6 | 54621.1 | 1662.6 | 0 |
| Dense Table (6 Rows x 5 Cols) | `Tesseract 5.4.0` | 1 | 0.0033 | 0.0208 | 97.1% | 100.0% | 1049.4 | 1091.3 | 1662.7 | 0 |
| Dense Table (6 Rows x 5 Cols) | `PaddleOCR 3.7.0 (PP-OCRv6)` | 1 | 0.0000 | 0.0000 | 100.0% | 100.0% | 28721.5 | 28769.7 | 1546.8 | 0 |
| Dense Table (6 Rows x 5 Cols) | `PaddleOCR 3.7.0 (PP-StructureV3)` | 1 | 0.0017 | 0.0208 | 100.0% | 100.0% | 72347.6 | 72398.9 | 1635.2 | 0 |
| Mixed-Language (EN + French/German Latin) | `Tesseract 5.4.0` | 1 | 0.0728 | 0.1818 | 100.0% | 90.9% | 933.9 | 976.7 | 1635.3 | 0 |
| Mixed-Language (EN + French/German Latin) | `PaddleOCR 3.7.0 (PP-OCRv6)` | 1 | 0.0000 | 0.0000 | 100.0% | 100.0% | 23355.2 | 23400.6 | 1514.1 | 0 |
| Mixed-Language (EN + French/German Latin) | `PaddleOCR 3.7.0 (PP-StructureV3)` | 1 | 0.0028 | 0.0364 | 100.0% | 100.0% | 54849.7 | 54890.7 | 1585.2 | 0 |
| Handwritten Bill (Experimental Cursive) | `Tesseract 5.4.0` | 1 | 0.0991 | 0.2353 | 80.0% | 100.0% | 1004.0 | 1053.6 | 1585.4 | 0 |
| Handwritten Bill (Experimental Cursive) | `PaddleOCR 3.7.0 (PP-OCRv6)` | 1 | 0.0093 | 0.0392 | 100.0% | 100.0% | 22142.7 | 22193.9 | 1563.2 | 0 |
| Handwritten Bill (Experimental Cursive) | `PaddleOCR 3.7.0 (PP-StructureV3)` | 1 | 0.0310 | 0.1765 | 93.3% | 88.9% | 55806.7 | 55850.2 | 1584.6 | 0 |

---

## 2. Aggregate Comparison (Standard 8 Document Categories vs Experimental Handwriting)

| Engine | Mean CER (8 Std) | Mean WER (8 Std) | Mean PO Field Acc (8 Std) | Mean Page Latency | Peak Process RAM | Experimental Handwriting PO Acc |
|---|---:|---:|---:|---:|---:|---:|
| `Tesseract 5.4.0` | 0.1405 | 0.2219 | 76.6% | 1332.2 ms | 1754.0 MB | 100.0% |
| `PaddleOCR 3.7.0 (PP-OCRv6)` | 0.0062 | 0.0351 | 95.8% | 28317.9 ms | 2029.9 MB | 100.0% |
| `PaddleOCR 3.7.0 (PP-StructureV3)` | 0.0414 | 0.1851 | 95.8% | 72625.6 ms | 1884.9 MB | 88.9% |

---

## 3. Empirical Observations & Trade-offs

1. **Accuracy vs CPU Latency**: On CPU (`paddlepaddle==3.3.1` with `enable_mkldnn=False`), PaddleOCR (`PP-OCRv6`) and `PP-StructureV3` require substantially more time per page than Tesseract, while avoiding Tesseract character confusions (e.g., `5HP` vs `SHP`, rotated/accented characters, and structured table cells).
2. **Table Structure**: Only `PP-StructureV3` emits structured HTML/JSON tables (`rows`, `columns`, `cell_coordinates`), enabling direct column-mapped extraction in `POExtractor`.
3. **Peak Memory**: Running PaddleOCR 3.x + PP-StructureV3 models in-process on CPU reaches ~2.0 GB RSS RAM without touching the RTX 3050 6GB VRAM (which remains free for Ollama `llama3.2:3b` and `all-minilm`).
4. **Experimental Handwritten Bills**: Measured on synthetic cursive Segoe Script samples; handwritten performance remains experimental and warrants manual review if confidence drops.
