# OpenNotebook AI — Missing Models & Dependencies Report

**Workspace:** `D:\ocrllm`  
**Host:** Windows 11 (AMD64) | 24 GB RAM | RTX 3050 6GB VRAM  
**Status:** Audit Completed (No changes applied)

---

## 1. Summary of Missing Components

| Category | Missing Component | Description | Impact on OpenNotebook AI |
|---|---|---|---|
| **System Runtime** | **Ollama for Windows** (`ollama.exe`) | Local AI inference daemon | Without Ollama, the app cannot run local LLMs or generative document summarization. App currently falls back to returning raw document passages. |
| **Language Model** | **`llama3.2:3b`** (Meta Llama 3.2 3B Q4) | Default local LLM (~2.0 GB) | Required for local question answering, synthesis, and conversational citations. |
| **Embedding Model** | **`all-minilm`** (384-dimensional) | Default embedding model (~90 MB) | Required for high-accuracy neural semantic vector search. App currently falls back to in-process deterministic subword hash vectorizer. |
| **OCR Binary** | **Tesseract OCR Windows Engine** (`tesseract.exe`) | C++ OCR engine (~50 MB) | Required for scanned PDF and image text extraction fallback. Python binding `pytesseract` is already installed. |
| **OCR Engine (Optional)**| **PaddleOCR + PaddlePaddle** | Deep learning OCR framework (~600 MB - 1.2 GB) | Primary local OCR engine. Currently missing from Python environment. |
| **Cloud Credentials** | **Baidu API Credentials** | BYOK API Key & Secret Key | Optional. Only needed if the user chooses Mode B (Cloud OCR). |

---

## 2. Models Downloaded But Not Working

* **`BAAI/bge-small-en-v1.5`:**
  - **Location:** `C:\Users\Gokulkrishnan\.cache\huggingface\hub\models--BAAI--bge-small-en-v1.5`
  - **Size on Disk:** 127.28 MB (`model.safetensors`, tokenizer, configs).
  - **Status:** The model weights are physically present on your disk, but **cannot be loaded by OpenNotebook AI** because neither `sentence_transformers`, `fastembed`, nor `torch` is installed in `D:\ocrllm\.venv`.
  - **Remedy:** Can be activated if `fastembed` (lightweight ONNX-based, ~50 MB) is added to `.venv`, or you can use `all-minilm` via Ollama which requires no extra Python packages.

* **`pytesseract` Python Binding:**
  - **Location:** `D:\ocrllm\.venv\Lib\site-packages\pytesseract` (v0.3.13 installed).
  - **Status:** Installed in Python, but non-functional because the underlying Windows system binary `tesseract.exe` is absent from `PATH` and `Program Files`.
  - **Remedy:** Install the Windows binary via `winget install UB-Mannheim.TesseractOCR`.

---

## 3. Verified Download Sizes & Disk Space Requirements

| Component | Target Location | Verified Download Size | Extracted / Disk Footprint | Sufficient Disk Space? |
|---|---|---|---|---|
| **Ollama for Windows** | `C:\Users\Gokulkrishnan\AppData\Local\Programs\Ollama` | ~450 MB installer | ~1.2 GB | **Yes** (50.10 GB free on C:) |
| **Llama 3.2 3B Model** | `C:\Users\Gokulkrishnan\.ollama\models` | **2.0 GB** | 2.0 GB | **Yes** (50.10 GB free on C:) |
| **all-minilm Model** | `C:\Users\Gokulkrishnan\.ollama\models` | **90 MB** | 90 MB | **Yes** (50.10 GB free on C:) |
| **Tesseract OCR Binary**| `C:\Program Files\Tesseract-OCR` | **~50 MB** | ~120 MB | **Yes** (50.10 GB free on C:) |
| **Total Recommended** | — | **~2.6 GB** | **~3.4 GB** | **Fully within available 50.1 GB** |

---

## 4. Exact Commands to Install Missing Components

*(Note: Do not run these commands until you have provided explicit approval.)*

### Step 1: Install Ollama Windows Daemon
```powershell
winget install Ollama.Ollama --accept-source-agreements --accept-package-agreements
```
*(Or download installer directly from: https://ollama.com/download/windows)*

### Step 2: Download Recommended AI Models in Ollama
Once Ollama is installed and running in the background:
```powershell
# 1. Download recommended 3B Chat Model (fits in 6GB VRAM, fast inference)
ollama pull llama3.2:3b

# 2. Download recommended 384-dimensional Embedding Model
ollama pull all-minilm
```

### Step 3: Install Lightweight Local OCR Engine (Tesseract)
```powershell
winget install UB-Mannheim.TesseractOCR --accept-source-agreements --accept-package-agreements
```
*(Adds `tesseract.exe` and `eng.traineddata` so `pytesseract` in OpenNotebook AI can process scanned documents immediately.)*

### Step 4 (Optional): Install Full PaddleOCR in Virtual Environment
```powershell
D:\ocrllm\.venv\Scripts\pip install paddleocr paddlepaddle
```
*(Provides multi-angle layout detection and Chinese/multilingual character recognition.)*
