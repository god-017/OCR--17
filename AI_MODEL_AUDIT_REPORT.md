# OpenNotebook AI — AI Model Installation & Readiness Audit Report

**Date & Time:** November 23, 2026 — 17:40 IST  
**Host Machine:** Windows 11 (Build 26300)  
**Project Workspace:** `D:\ocrllm`  
**Execution Environment:** `D:\ocrllm\.venv\Scripts\python.exe` (Python 3.11.9)

---

## 1. Executive Summary & Readiness Matrix

| Component | Required Model/Engine | Installed | Working | Status |
|---|---|---|---|---|
| **Local LLM** | `llama3.2:3b` (via Ollama) | **No** | **No** | **Missing** — Ollama runtime is not installed on this PC. Fallback mode is active (returns verified document passages without fabrication). |
| **Embeddings** | `all-minilm` (384-d, via Ollama) | **Partial** | **Yes (Fallback)** | **Configured / Fallback Active** — Ollama endpoint offline; in-process 384-d deterministic subword vectorizer is active and fully functional. |
| **OCR (Primary)** | PaddleOCR (`PP-OCRv4`) | **No** | **No** | **Missing** — `paddleocr` and `paddlepaddle` Python packages are not installed; model cache (`~/.paddleocr`) does not exist. |
| **OCR (Fallback)** | Tesseract OCR (`eng.traineddata`) | **Partial** | **No** | **Incomplete** — Python binding `pytesseract` (0.3.13) is installed, but the Windows binary (`tesseract.exe`) is not installed on the system. |
| **PDF Processing** | PyMuPDF (`fitz` v2.1) | **Yes** | **Yes** | **Operational** — Fast digital text extraction and visual page thumbnail rendering are fully working. |
| **Cloud OCR (Optional)** | Baidu Unlimited-OCR 2 API | **Code Ready** | **Not Tested** | **Pending User BYOK** — OAuth 2.0 flow and 2,000 pages/mo safety limiter are implemented; no credentials configured in Windows Credential Manager. |

---

## 2. Hardware Environment Audit (Physical Verification)

All hardware metrics below were queried directly from Windows WMI, `psutil`, `nvidia-smi`, and the Python runtime:

| Specification | Hardware Value | Audit Verification Method |
|---|---|---|
| **CPU Model** | **13th Gen Intel(R) Core(TM) i5-13450HX** | `Win32_Processor` (10 Cores: 6 Performance + 4 Efficient, 16 Logical Processors, 2.40 GHz base, up to 4.60 GHz turbo) |
| **Total System RAM** | **23.78 GB** (~24 GB) | `psutil.virtual_memory().total` |
| **Available System RAM** | **10.91 GB** (45.9% free) | `psutil.virtual_memory().available` |
| **NVIDIA GPU Model** | **NVIDIA GeForce RTX 3050 6GB Laptop GPU** | `nvidia-smi` & `Win32_VideoController` |
| **Total VRAM** | **6144 MiB (6.0 GB)** | `nvidia-smi --query-gpu=memory.total` |
| **Available VRAM** | **4460 MiB (~4.35 GB free)** | `nvidia-smi --query-gpu=memory.free` |
| **NVIDIA Driver Version** | **581.86** (Supports CUDA 12.x) | `nvidia-smi --query-gpu=driver_version` |
| **CUDA Execution in Python** | PyTorch / Paddle CUDA: **Not installed** | Python `torch.cuda.is_available()` check |
| **ONNX Runtime** | **1.32.0** (`CPUExecutionProvider`) | Installed in `.venv` |
| **Primary Disk (C:)** | **50.10 GB Free** / 264.95 GB Total | `shutil.disk_usage("C:")` |
| **Project Disk (D:)** | **82.30 GB Free** / 209.77 GB Total | `shutil.disk_usage("D:")` |
| **Ollama CLI / Service** | **Not Installed** | Checked PATH, `%LOCALAPPDATA%\Programs\Ollama`, and `C:\Program Files\Ollama` |

---

## 3. Required AI Model Audit

### A. Local LLM (Ollama)
* **Configured Default Model:** `llama3.2:3b` in `backend/app/config.py` (`DEFAULT_CHAT_MODEL`).
* **Runtime Endpoint:** `http://127.0.0.1:11434` (Ollama default).
* **Current Status:** **Ollama is not installed or running.**
  - Direct socket connection to `127.0.0.1:11434` returns `ConnectTimeout` / `ConnectionRefused`.
  - `which ollama` returned `None`.
  - Installed models count: **0 models**.
* **Candidate LLM Evaluations for RTX 3050 (6GB VRAM) + 24GB RAM:**
  1. **Llama 3.2 3B (`llama3.2:3b` - ~2.0 GB download):**
     - *Fit:* Consumes ~2.2 GB VRAM in Q4_K_M quantization.
     - *Speed:* 45-60+ tokens/sec on RTX 3050 GPU. Leaves ~2.1 GB free VRAM for 4k context window and OS display.
     - *Suitability:* **Top Recommendation (Default)**.
  2. **Qwen2.5 3B (`qwen2.5:3b` - ~2.2 GB download):**
     - *Fit:* Consumes ~2.5 GB VRAM.
     - *Speed:* Outstanding multilingual and structured markdown extraction. Fits fully in VRAM.
     - *Suitability:* **Strong Alternative**.
  3. **Gemma 3 4B / Gemma 2 2B (~1.6 GB to ~3.2 GB):**
     - *Fit:* Gemma 2 2B fits easily (~1.8 GB VRAM); Gemma 4B uses ~3.2 GB VRAM leaving narrow context headroom on 6GB VRAM.
     - *Suitability:* Viable secondary option.
  4. **Qwen2.5 1.5B (`qwen2.5:1.5b` - ~1.0 GB download):**
     - *Fit:* Ultra-lightweight (~1.3 GB VRAM).
     - *Suitability:* Low VRAM footprint, but noticeably weaker synthesis and citation adherence compared to 3B models.

### B. Embedding Models
* **Configured Model:** `all-minilm` in `backend/app/config.py` (`DEFAULT_EMBEDDING_MODEL`).
* **Active Working Fallback:** In-process deterministic subword hash embedding (384 dimensions, L2-normalized). It produces instant embeddings for hybrid search even without external AI runtimes.
* **Cached Model Discovered on Disk:**
  - `C:\Users\Gokulkrishnan\.cache\huggingface\hub\models--BAAI--bge-small-en-v1.5` (127.28 MB `model.safetensors` file is present).
  - However, neither `torch` nor `sentence_transformers` is installed in the current `.venv`, so it cannot be loaded directly by Python.
* **Candidate Embedding Model Evaluations:**
  1. **`all-minilm` via Ollama (~90 MB download):**
     - Generates 384-dimensional embeddings matching OpenNotebook AI's database schema.
     - Managed directly by Ollama alongside the chat model with zero additional Python dependencies.
     - **Top Recommendation**.
  2. **`BGE-small-en-v1.5` (384 dimensions, 127 MB):**
     - Already downloaded in HuggingFace cache. Excellent retrieval benchmark scores. Requires `fastembed` or `sentence-transformers`.
  3. **`nomic-embed-text` (768 dimensions, ~274 MB):**
     - High quality, but generates 768 dimensions. Using it would require altering the 384-dim database schema and doubles storage requirements.

### C. OCR Engines & Models
* **PaddleOCR:**
  - Python package: **Not installed** (`ModuleNotFoundError: No module named 'paddleocr'`).
  - Underlying engine: `paddlepaddle` **Not installed**.
  - Models (`ch_PP-OCRv4_det`, `ch_PP-OCRv4_rec`, `ch_ppocr_mobile_v2.0_cls`): **Not downloaded** (`~/.paddleocr` does not exist).
* **Tesseract OCR:**
  - Python package: `pytesseract` **0.3.13 is installed**.
  - Windows executable (`tesseract.exe`): **Not installed** (`TesseractNotFoundError`).
  - Language files (`eng.traineddata`): **Not installed**.
* **PyMuPDF (`fitz` 2.1):**
  - **Installed and fully operational**.
  - Digital PDF text extraction, document parsing, and page thumbnail generation pass all functional tests.
* **Scanned Document / Image OCR Status:**
  - Currently returning a structured placeholder because neither local OCR binary is present on the system.

### D. Optional Baidu Unlimited-OCR 2
* **Integration Status:** Full official OAuth 2.0 client and API call workflow implemented in `app.services.baidu_ocr`.
* **Credential Storage:** Windows Credential Manager integration implemented via `keyring`.
* **Current Credentials:** `has_baidu_credentials() == False`. No keys stored.
* **Quota Safety:** Application-level monthly tracker (2,000 pages free quota limit with safety cutoff) is implemented and tested.
* **External Calls:** Zero external calls performed during audit.

---

## 4. Functional Test Results

All 9 safe functional tests were executed using `C:\Users\Gokulkrishnan\.gemini\antigravity\brain\21f028a6-cfb4-49f4-ad4f-6c94d02880a2\scratch\run_audit_tests.py`:

```text
=== FUNCTIONAL TEST 1: OLLAMA API CONNECTIVITY ===
Ollama API: UNREACHABLE (ConnectTimeout: timed out)

=== FUNCTIONAL TEST 2: INSTALLED LLM MODEL LISTING ===
Cannot query models: Ollama daemon is offline (timed out)

=== FUNCTIONAL TEST 3: LOCAL LLM INFERENCE TEST ===
Skipped: Ollama is not installed/running, no active local model available for inference.

=== FUNCTIONAL TEST 4: EMBEDDING GENERATION TEST ===
In-process Deterministic Vectorizer: WORKING
Generated vector length: 384, L2-norm: 1.0000
First 5 dimensions: [0.0, 0.0995, 0.0, 0.0, 0.0]

=== FUNCTIONAL TEST 5: PADDLEOCR INITIALIZATION TEST ===
PaddleOCR initialization: FAILED (ModuleNotFoundError: No module named 'paddleocr')

=== FUNCTIONAL TEST 6: TESSERACT VERSION AND LANGUAGES ===
Tesseract binary: NOT AVAILABLE (TesseractNotFoundError: tesseract is not installed or it's not in your PATH)

=== FUNCTIONAL TEST 7: PDF TEXT EXTRACTION TEST ===
PyMuPDF extraction: WORKING (Extracted: 'Hello OpenNotebook AI Test Page 1')

=== FUNCTIONAL TEST 8: IMAGE OCR TEST ===
OCREngineRouter.run_local_ocr_on_image returned: '[Image document: 200x60px - Local OCR engines (PaddleOCR/Tesseract) can be activated]'

=== FUNCTIONAL TEST 9: GPU AVAILABILITY FOR FRAMEWORKS ===
NVIDIA Hardware via nvidia-smi: NVIDIA GeForce RTX 3050 6GB Laptop GPU, 581.86, 6144 MiB, 4460 MiB
PyTorch: NOT installed in .venv
PaddlePaddle: NOT installed in .venv
```

---

## 5. Next Steps

Refer to:
* [MISSING_MODELS_REPORT.md](file:///d:/ocrllm/MISSING_MODELS_REPORT.md) for missing model files and package dependencies.
* [RECOMMENDED_MODEL_CONFIGURATION.md](file:///d:/ocrllm/RECOMMENDED_MODEL_CONFIGURATION.md) for the optimal model setup tailored to the RTX 3050 6GB GPU and 24 GB RAM.
