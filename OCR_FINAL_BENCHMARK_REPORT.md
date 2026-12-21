# OCR FINAL BENCHMARK REPORT (POST-OPTIMIZATION)
**Benchmark Date**: 2026-12-03  
**Hardware**: Windows 11 x64, Intel i5-13450HX (10C/16T), 23.71 GB RAM, RTX 3050 6GB (reserved for Ollama)  
**Dataset**: `backend/tests/benchmark_dataset/` (identical 9 categories + `ground_truth.json`)  
**CSV Data**: [`OCR_FINAL_BENCHMARK_RESULTS.csv`](file:///D:/ocrllm/OCR_FINAL_BENCHMARK_RESULTS.csv)

---

## 1. Per-Document Measured Results (Post-Optimization)

| Category | Engine | Pages | CER ↓ | WER ↓ | Table Cell Acc ↑ | PO Field Acc ↑ | Cold (ms) | Warm Page (ms) | Total (ms) | CPU % | Peak RAM (MB) | VRAM (MB) | Failed |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Digital PDF (Rasterized Page OCR Check) | `Tesseract 5.4.0` | 1 | 0.0027 | 0.0152 | N/A | 100.0% | 2088.7 | 1568.7 | 1615.5 | 17.2% | 1799.9 | 2677.0 | 0 |
| Digital PDF (Rasterized Page OCR Check) | `PaddleOCR 3.7.0 (PP-OCRv6)` | 1 | 0.0000 | 0.0000 | N/A | 100.0% | 21925.0 | 15211.4 | 15263.0 | 72.0% | 1743.2 | 2677.0 | 0 |
| Digital PDF (Rasterized Page OCR Check) | `PaddleOCR 3.7.0 (PP-StructureV3)` | 1 | 0.0106 | 0.1212 | N/A | 100.0% | 33171.2 | 20176.7 | 20230.5 | 63.8% | 1743.4 | 2677.0 | 0 |
| Scanned PDF | `Tesseract 5.4.0` | 1 | 0.1680 | 0.2632 | 60.0% | 55.6% | 2088.7 | 1026.2 | 1073.0 | 15.5% | 1735.1 | 2677.0 | 0 |
| Scanned PDF | `PaddleOCR 3.7.0 (PP-OCRv6)` | 1 | 0.0000 | 0.0000 | 100.0% | 100.0% | 21925.0 | 21755.4 | 21810.2 | 72.5% | 1737.2 | 2677.0 | 0 |
| Scanned PDF | `PaddleOCR 3.7.0 (PP-StructureV3)` | 1 | 0.0000 | 0.0000 | 100.0% | 100.0% | 33171.2 | 29641.1 | 29695.4 | 62.9% | 1818.4 | 2677.0 | 0 |
| Mobile-Photographed PO | `Tesseract 5.4.0` | 1 | 0.0000 | 0.0000 | 100.0% | 100.0% | 2088.7 | 1093.9 | 1152.3 | 24.6% | 1818.5 | 2677.0 | 0 |
| Mobile-Photographed PO | `PaddleOCR 3.7.0 (PP-OCRv6)` | 1 | 0.0000 | 0.0000 | 100.0% | 100.0% | 21925.0 | 22542.2 | 22590.3 | 73.3% | 1755.9 | 2677.0 | 0 |
| Mobile-Photographed PO | `PaddleOCR 3.7.0 (PP-StructureV3)` | 1 | 0.0000 | 0.0000 | 100.0% | 100.0% | 33171.2 | 29836.2 | 29890.7 | 63.8% | 1803.5 | 2677.0 | 0 |
| Multipage Document (2 Pages) | `Tesseract 5.4.0` | 2 | 0.1716 | 0.2766 | 60.0% | 55.6% | 2088.7 | 1055.4 | 2210.0 | 16.6% | 1825.2 | 2677.0 | 0 |
| Multipage Document (2 Pages) | `PaddleOCR 3.7.0 (PP-OCRv6)` | 2 | 0.0000 | 0.0000 | 100.0% | 100.0% | 21925.0 | 26024.6 | 52153.9 | 70.7% | 1848.3 | 2677.0 | 0 |
| Multipage Document (2 Pages) | `PaddleOCR 3.7.0 (PP-StructureV3)` | 2 | 0.0000 | 0.0000 | 100.0% | 100.0% | 33171.2 | 32693.6 | 65502.5 | 64.1% | 1940.4 | 2.0 | 0 |
| Rotated Page (+6.5 deg) | `Tesseract 5.4.0` | 1 | 0.0661 | 0.1404 | 100.0% | 100.0% | 2088.7 | 1156.6 | 1210.0 | 17.0% | 1940.8 | 2.0 | 0 |
| Rotated Page (+6.5 deg) | `PaddleOCR 3.7.0 (PP-OCRv6)` | 1 | 0.0028 | 0.0175 | 100.0% | 100.0% | 21925.0 | 22721.4 | 22780.4 | 71.1% | 1872.0 | 2.0 | 0 |
| Rotated Page (+6.5 deg) | `PaddleOCR 3.7.0 (PP-StructureV3)` | 1 | 0.0000 | 0.0000 | 100.0% | 100.0% | 33171.2 | 30304.3 | 30359.9 | 61.3% | 1956.5 | 2.0 | 0 |
| Low-Resolution Scan (~72 DPI) | `Tesseract 5.4.0` | 1 | 0.6391 | 0.8772 | 0.0% | 11.1% | 2088.7 | 711.6 | 760.5 | 20.3% | 1956.6 | 2.0 | 0 |
| Low-Resolution Scan (~72 DPI) | `PaddleOCR 3.7.0 (PP-OCRv6)` | 1 | 0.0358 | 0.2105 | 66.7% | 77.8% | 21925.0 | 20358.5 | 20412.4 | 71.1% | 1844.6 | 2.0 | 0 |
| Low-Resolution Scan (~72 DPI) | `PaddleOCR 3.7.0 (PP-StructureV3)` | 1 | 0.0909 | 0.4561 | 46.7% | 66.7% | 33171.2 | 33166.2 | 33218.1 | 64.6% | 1877.1 | 2.0 | 0 |
| Dense Table (6 Rows x 5 Cols) | `Tesseract 5.4.0` | 1 | 0.0033 | 0.0208 | 97.1% | 100.0% | 2088.7 | 1077.2 | 1136.0 | 16.2% | 1877.2 | 2.0 | 0 |
| Dense Table (6 Rows x 5 Cols) | `PaddleOCR 3.7.0 (PP-OCRv6)` | 1 | 0.0000 | 0.0000 | 100.0% | 100.0% | 21925.0 | 32319.9 | 32372.7 | 72.7% | 1838.7 | 2.0 | 0 |
| Dense Table (6 Rows x 5 Cols) | `PaddleOCR 3.7.0 (PP-StructureV3)` | 1 | 0.0000 | 0.0000 | 100.0% | 100.0% | 33171.2 | 35367.3 | 35417.2 | 62.6% | 1923.3 | 2.0 | 0 |
| Mixed-Language (EN + French/German Latin) | `Tesseract 5.4.0` | 1 | 0.0728 | 0.1818 | 100.0% | 90.9% | 2088.7 | 998.2 | 1050.4 | 18.6% | 1923.5 | 2.0 | 0 |
| Mixed-Language (EN + French/German Latin) | `PaddleOCR 3.7.0 (PP-OCRv6)` | 1 | 0.0000 | 0.0000 | 100.0% | 100.0% | 21925.0 | 24497.2 | 24545.8 | 71.7% | 1833.9 | 2.0 | 0 |
| Mixed-Language (EN + French/German Latin) | `PaddleOCR 3.7.0 (PP-StructureV3)` | 1 | 0.0000 | 0.0000 | 100.0% | 100.0% | 33171.2 | 30363.3 | 30421.0 | 61.9% | 1935.3 | 2.0 | 0 |
| Handwritten Bill (Experimental Cursive) | `Tesseract 5.4.0` | 1 | 0.0991 | 0.2353 | 80.0% | 100.0% | 2088.7 | 947.8 | 995.3 | 20.3% | 1935.4 | 2.0 | 0 |
| Handwritten Bill (Experimental Cursive) | `PaddleOCR 3.7.0 (PP-OCRv6)` | 1 | 0.0062 | 0.0392 | 100.0% | 88.9% | 21925.0 | 23553.4 | 23609.5 | 71.6% | 1844.8 | 2.0 | 0 |
| Handwritten Bill (Experimental Cursive) | `PaddleOCR 3.7.0 (PP-StructureV3)` | 1 | 0.0031 | 0.0196 | 100.0% | 100.0% | 33171.2 | 29855.5 | 29905.5 | 60.7% | 1879.5 | 2.0 | 0 |

---

## 2. Aggregate Before vs. After Optimization Comparison (8 Standard Categories)

| Engine | Baseline Page Latency | Optimized Cold Latency | Optimized Warm Page Latency | Speedup | Mean CER | Mean WER | Mean PO Field Acc | Mean Table Acc (Table Cases) | Peak RAM (MB) | Experimental Handwriting PO Acc |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `Tesseract 5.4.0` | 1332.2 ms | 2088.7 ms | **1086.0 ms** | **1.23x** | 0.1405 | 0.2219 | 76.6% | 73.9% | 1956.6 | 100.0% |
| `PaddleOCR 3.7.0 (PP-OCRv6)` | 28317.9 ms | 21925.0 ms | **23178.8 ms** | **1.22x** | 0.0048 | 0.0285 | 97.2% | 95.2% | 1872.0 | 88.9% |
| `PaddleOCR 3.7.0 (PP-StructureV3)` | 72625.6 ms | 33171.2 ms | **30193.6 ms** | **2.41x** | 0.0127 | 0.0722 | 95.8% | 92.4% | 1956.5 | 100.0% |

---

## 3. Concurrent Ollama + OCR Latency Summary

| Scenario | Ollama LLM Latency (ms) | Ollama Embed Latency (ms) | System CPU % | Process RAM (MB) | GPU VRAM (MB) |
|---|---:|---:|---:|---:|---:|
| `standalone_ollama` | 3421.7 | 342.6 | 19.6% | 1651.6 | 2677.0 |
| `concurrent_paddleocr_plus_ollama` | 13739.5 | 262.1 | 71.9% | 1652.1 | 2677.0 |
| `concurrent_pp_structurev3_plus_ollama` | 22935.8 | 4016.3 | 63.7% | 1798.2 | 2677.0 |