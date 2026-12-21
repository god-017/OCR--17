# OpenNotebook AI — Recommended Model Configuration & Hardware Budget

**Target Machine:**
- **CPU:** 13th Gen Intel Core i5-13450HX (10 Cores, 16 Threads)
- **RAM:** 24 GB Total (10.91 GB Available)
- **GPU:** NVIDIA GeForce RTX 3050 Laptop GPU (6 GB VRAM, 4.46 GB Free)
- **OS:** Windows 11 64-bit

---

## 1. Optimal Configuration Architecture

To achieve the best balance of **fast generation**, **high retrieval accuracy**, **low VRAM consumption**, and **zero crashes**, the following configuration is recommended for your hardware:

```
┌────────────────────────────────────────────────────────────────────────┐
│                        OPENNOTEBOOK AI RUNTIME                         │
├────────────────────────────────────────────────────────────────────────┤
│  [Digital PDF Text Extraction]  ───► PyMuPDF 2.1 (Instant, CPU)         │
│  [Scanned Document / Image OCR] ───► Tesseract OCR (C++, CPU, 0 MB VRAM)│
│  [Embedding Generation]        ───► all-minilm (384-d, 90 MB, GPU/CPU) │
│  [Document Retrieval]          ───► SQLite FTS5 (BM25) + Vector RRF    │
│  [Local AI Synthesis / Chat]   ───► Llama 3.2 3B (2.0 GB, ~2.2 GB VRAM)│
└────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Component Recommendations & Rationale

### A. Local LLM: `llama3.2:3b`
* **Download Size:** ~2.0 GB (`ollama pull llama3.2:3b`)
* **VRAM Footprint:** ~2.2 GB (Quantized Q4_K_M)
* **Context Headroom:** Leaves ~2.2 GB free VRAM on your RTX 3050 for 4,096-token KV cache and OS desktop compositing.
* **Inference Speed:** **45–60 tokens/sec** with full GPU acceleration on RTX 3050.
* **Why not 7B/8B?** An 8B model (like Llama 3.1 8B) requires 4.8–5.6 GB VRAM. When context grows beyond 2,000 tokens, it exceeds the 6GB VRAM barrier and triggers CUDA Out-Of-Memory (OOM) or slow CPU offloading, dropping speed from 50 tok/s to under 6 tok/s.
* **Why Llama 3.2 3B?** Purpose-built for low-latency document synthesis, strong instruction-following, and strict citation grounding.

### B. Embedding Model: `all-minilm` (or `bge-small-en-v1.5`)
* **Download Size:** ~90 MB (`ollama pull all-minilm`)
* **Dimensions:** 384 dimensions (exact 1:1 match for OpenNotebook AI's current SQLite database schema and FTS5 hybrid search).
* **Speed:** Generates batch embeddings in <5 ms per chunk.
* **Alternative:** `bge-small-en-v1.5` (already cached in your `~/.cache/huggingface` folder). Can be enabled if `fastembed` is added to Python.

### C. Primary Local OCR: Tesseract Windows Engine
* **Download Size:** ~50 MB (`winget install UB-Mannheim.TesseractOCR`)
* **Execution:** Native multithreaded C++ on your 16-thread Core i5-13450HX CPU.
* **VRAM Cost:** **0 MB VRAM** (leaves all 6 GB VRAM dedicated to the language model).
* **Integration:** OpenNotebook AI already includes `pytesseract` in `.venv`. As soon as `tesseract.exe` is installed, image and scanned PDF OCR activate automatically.

---

## 3. Hardware Resource Budget

When all recommended models are actively running:

| Resource | Available on System | Used by OpenNotebook AI | Remaining Headroom | Safety Evaluation |
|---|---|---|---|---|
| **VRAM (GPU)** | 6.00 GB (4.46 GB Free) | **~2.40 GB** (Llama 3.2 3B + Embeddings) | **~2.06 GB Free** | **Safe** (Zero risk of OOM) |
| **System RAM** | 23.78 GB (10.91 GB Free)| **~1.80 GB** (Backend + SQLite + Tesseract)| **~9.11 GB Free** | **Plentiful** |
| **Disk Space (C:)**| 50.10 GB Free | **~3.40 GB** (Ollama + Models + Tesseract) | **~46.70 GB Free** | **Comfortable** |
| **CPU Utilization**| 10 Cores / 16 Threads | 2–4 threads during OCR / Search | 12+ threads free | **Fast & Responsive** |

---

## 4. Step-by-Step Installation Commands

### Phase 1: Install System Runtimes (PowerShell as Administrator or normal user)
```powershell
# Install Ollama Windows Daemon
winget install Ollama.Ollama --accept-source-agreements --accept-package-agreements

# Install Tesseract OCR Engine
winget install UB-Mannheim.TesseractOCR --accept-source-agreements --accept-package-agreements
```

### Phase 2: Pull the Recommended AI Models
Launch Ollama, then run in any terminal:
```powershell
# 1. Pull Llama 3.2 3B (Local LLM)
ollama pull llama3.2:3b

# 2. Pull all-minilm (384-d Embedding Model)
ollama pull all-minilm
```

### Phase 3: Verify and Enjoy
1. Refresh OpenNotebook AI in your browser at `http://127.0.0.1:8765`.
2. The top bar badge will display **`Ollama: llama3.2:3b`** in emerald green.
3. Upload any digital or scanned PDF, and ask questions with real-time generative answers and page-level source citations.
