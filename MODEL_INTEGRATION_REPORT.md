# OPENNOTEBOOK AI — MODEL INTEGRATION & ARCHITECTURE REPORT

**Generated:** November 23, 2026  
**System:** Intel Core i5-13450HX | 24 GB DDR5 RAM | NVIDIA RTX 3050 6GB Laptop GPU  
**Project Workspace:** `D:\ocrllm`  
**Application Architecture:** FastAPI Backend (`run_desktop.py`) + React/Vite/Tailwind Frontend

---

## 1. Architectural Overview

OpenNotebook AI integrates three primary local intelligence subsystems:
1. **Local Generative LLM:** Ollama service running Meta `llama3.2:3b`.
2. **Local Neural Embeddings:** Ollama endpoint running `all-minilm` (384-dimensional dense vectors) combined with SQLite FTS5 for reciprocal rank fusion hybrid search.
3. **Local Optical Character Recognition (OCR):** PyMuPDF image extractor + UB-Mannheim Tesseract OCR 5.4.0 with fallback handling.

All operations execute 100% offline and locally on the user's workstation without requiring external API keys, third-party internet access, or cloud telemetry.

---

## 2. Local LLM Integration (Ollama)

### Architecture
- **Service Endpoint:** `http://127.0.0.1:11434`
- **Client Implementation:** Asynchronous HTTP client via `httpx` with managed timeouts in `backend/app/services/local_llm.py`.
- **Selected Model:** `llama3.2:3b` (Meta Llama 3.2 3B Instruct, quantized Q4_K_M).
- **Prompt Engineering:** Strict RAG prompt template instructing the model to synthesize answers solely from numbered document context blocks (`[1]`, `[2]`), explicitly mandating non-fabrication:
  ```text
  STRICT RULES:
  1. Answer the user's question using ONLY the provided document context below.
  2. If the answer cannot be found in the context, explicitly state:
     'The provided documents do not contain information to answer this question.'
  3. DO NOT fabricate, assume, or invent facts outside the text.
  4. For every claim, cite the source number using bracket format like [1], [2].
  ```

### Non-Fabrication & Offline Fallback
- When Ollama is offline or unreachable, the system **never returns fake AI answers**.
- Instead, it returns an honest structured response presenting the verified document excerpts retrieved directly from hybrid search, alongside clear instructions on starting Ollama.

---

## 3. Embedding Provider Investigation & Selection

### Investigation of Pre-existing HuggingFace BGE Model
An existing BGE model was identified in the local HuggingFace cache:
`C:\Users\Gokulkrishnan\.cache\huggingface\hub\models--BAAI--bge-small-en-v1.5`

**Investigation Results:**
1. The project virtual environment (`D:\ocrllm\.venv`) is a lightweight environment designed for fast desktop distribution without heavy PyTorch dependencies (~2.5 GB download).
2. `fastembed` or `sentence-transformers` would have required downloading `torch`, `torchvision`, and associated C++ runtime libraries.
3. In contrast, Ollama was already installed on the host with native GPU acceleration and provides an ultra-fast REST embedding API at `/api/embed`.
4. Ollama's `all-minilm` generates **384-dimensional** L2-normalized embeddings, exactly matching the vector dimensionality of `bge-small-en-v1.5` and the database schema (`embedding_json` column).
5. Inference benchmark: Ollama `all-minilm` computes embeddings in **< 5 ms per chunk** utilizing RTX 3050 CUDA acceleration.

**Decision:**
Selected **Ollama `all-minilm`** as the unified embedding model. This choice avoided duplicate downloads, preserved exact schema compatibility, and eliminated 2.5 GB of Python dependencies.

---

## 4. Optical Character Recognition (OCR) Integration

### Tesseract OCR Configuration
- **Binary:** UB-Mannheim Tesseract OCR 5.4.0 installed in `%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe`.
- **Dynamic Auto-Discovery:** Implemented in `backend/app/services/ocr_engine.py`:
  ```python
  candidate_tesseract_paths = [
      shutil.which("tesseract"),
      os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
      r"C:\Program Files\Tesseract-OCR\tesseract.exe",
      r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
  ]
  ```
- **Direct Image Extraction Optimization:** Scanned PDF documents (such as smartphone camera captures wrapped in PDF pages) frequently lose clarity when rendered at default A4 raster resolutions. In `backend/app/services/document_processor.py`, the pipeline now extracts the original uncompressed image bytes directly via `pdf_doc.extract_image()`, preserving full resolution (e.g., 900x1600px). This yielded **5,816 characters of recognized text** across 21 pages of handwritten notes in `aiml notes five units .pdf`.

### PaddleOCR Assessment & Windows Recommendation
1. `paddlepaddle` 3.3.1 offers Windows wheels, but `paddleocr` requires over 35 auxiliary dependencies (`paddlex`, `modelscope`, `pyclipper`, `shapely`, etc.) adding ~1.2 GB of disk overhead.
2. PaddleOCR often introduces OpenMP DLL conflicts (`libiomp5md.dll`) on Windows when PyTorch or NumPy is also present.
3. **Recommendation:** Keep **Tesseract OCR as the primary local OCR engine**. PaddleOCR remains an optional upgrade if the user specifically requests deep multi-language or CJK handwriting support in the future.

---

## 5. UI Indicators & Error Handling Improvements

### Resolution of 500 "Internal Server Error" Masking Bug
- **Symptom:** When a document was indexing or an HTTP client error occurred, the UI displayed:
  `⚠️ Failed to get answer: An internal server error occurred. Check backend logs for details.`
- **Root Cause:** In `backend/app/main.py`, a blanket `@app.exception_handler(Exception)` caught all Starlette and FastAPI `HTTPException` instances, replacing their specific status codes and descriptive error details with a generic 500 internal server error payload.
- **Fix:** Registered explicit handlers for `StarletteHTTPException` and `RequestValidationError`:
  ```python
  @app.exception_handler(StarletteHTTPException)
  async def http_exception_handler(request: Request, exc: StarletteHTTPException):
      return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
  ```
- **SQLite Concurrency Refinement:** Fixed `execute_with_retry` in `session.py` to ensure rollback is not invoked during intermediate transient lock attempts, preserving pending ORM objects until retries complete.
- **Defensive Foreign Key Check:** Added safety validation in `chat.py` to ensure `payload.notebook_id` exists before binding, preventing SQLite foreign key constraint failures.

---

## 6. Security, Privacy & Independence

- **Zero Cloud Leakage:** Local OCR and Ollama LLM execution never communicate with external servers.
- **Baidu Independence:** Mode A (Local OCR + Local LLM) operates 100% independently of Baidu credentials. No API keys are required to upload, index, or chat with documents.
- **Data Persistence:** User documents, notebooks, and SQLite databases in `%APPDATA%\OpenNotebookAI` remain intact across server restarts and upgrades.
