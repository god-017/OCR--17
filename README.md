# OpenNotebook AI 📓⚡

**OpenNotebook AI** is a privacy-focused, production-grade document intelligence platform and Windows desktop application inspired by NotebookLM. It enables users to upload heterogeneous digital and scanned documents, extract content with OCR, organize knowledge into isolated notebooks, and conduct grounded AI research conversations with **accurate page-level citations**.

---

## 🚀 Key Capabilities

1. **Local-First & Privacy-Focused**:
   - Zero telemetry or forced cloud transmission.
   - All documents, SQLite database records, FTS5 indexes, and vector embeddings reside on your own Windows filesystem (`%APPDATA%\OpenNotebookAI\`).

2. **Dual-Mode OCR Engine**:
   - **Mode A (Default) — Local OCR**: High-performance local text extraction using PaddleOCR with Tesseract fallback. Runs 100% offline with complete privacy.
   - **Mode B (Optional) — Baidu Unlimited-OCR 2**: Bring-Your-Own-Key (BYOK) cloud OCR using official Baidu AI Open Platform endpoints.
     - **Windows Credential Manager**: Secrets are encrypted at the OS level using `keyring` and never exposed in logs or plaintext.
     - **2,000 Pages Free Quota Safety**: Tracks monthly usage locally and automatically cuts off cloud requests when the limit is reached, gracefully switching back to Local OCR to prevent unexpected fees.

3. **Page-Preserving Pipeline & Accurate Citations**:
   - Multi-format ingestion: **PDF**, **PNG**, **JPG**, **TIFF**, **DOCX**, **PPTX**, **XLSX**, **TXT**, **Markdown**.
   - Automatic scanned-page detection.
   - **Strict Page-Boundary Chunking**: Text chunks *never* cross page boundaries. Every chunk preserves `document_id`, `page_number`, `chunk_index`, and character offsets.
   - Interactive Citation pills: Clicking `[1] Network_Security.pdf — Page 12` opens an interactive page inspector displaying both the rendered visual page and extracted text.

4. **Hybrid RAG Retrieval**:
   - Combines **SQLite FTS5 BM25** full-text search with **normalized local vector embeddings**.
   - Fused using **Reciprocal Rank Fusion (RRF)** for optimal lexical precision and semantic recall.
   - Strict notebook-level isolation guarantees documents from one notebook never leak into another.

5. **Hardware Optimized for Local AI**:
   - Tuned for laptops equipped with **Intel i5, 24 GB RAM, and NVIDIA RTX 3050 (6 GB VRAM)**.
   - Seamless integration with **Ollama** using lightweight 3B/4B quantized models (e.g. `llama3.2:3b`, `qwen2.5:3b`, `phi3:mini`) that fit comfortably in GPU memory with zero OpenAI API key requirements.
   - Instant offline fallback synthesis when the local LLM runtime is in standby.

---

## 🏗️ Architecture

```
OpenNotebook AI
├── frontend/               # Modern React + Vite + TypeScript + Tailwind CSS UI
│   ├── src-tauri/          # Tauri 2 Desktop Shell configuration & Rust bindings
│   ├── src/components/     # Sidebar, ChatView, SourcesPanel, DocumentUploader,
│   │                       # SettingsModal, PageViewerModal
│   └── src/services/       # Typed REST API client
├── backend/                # FastAPI 3.11+ High-Performance Backend
│   ├── app/database/       # SQLAlchemy models, WAL mode, SQLite FTS5 indices
│   ├── app/services/       # OCR router, Baidu client, Credential Manager,
│   │                       # Document processor, Embeddings, Hybrid retrieval, Local LLM
│   ├── app/routes/         # Notebooks, Documents, OCR, Chat, Models endpoints
│   └── tests/              # 100% Passing Pytest unit and integration test suite
├── package-app.py          # Windows distribution packager
└── run_desktop.py          # Unified desktop launcher
```

---

## 🛠️ Installation & Getting Started

### Prerequisites

- **Windows 10/11 (64-bit)**
- **Python 3.11+**
- **Node.js 18+ and npm**
- *(Optional)* **Ollama** installed on your PC for local neural inference.

### 1. Setup Virtual Environment & Install Dependencies

```powershell
# Clone or navigate to the project directory
cd d:\ocrllm

# Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install backend dependencies
pip install -r backend\requirements.txt

# Install frontend dependencies
cd frontend
npm install
cd ..
```

### 2. Run Automated Test Suite

Verify that all backend services, OCR adapters, quota safety cut-offs, document chunkers, and hybrid retrieval tests pass:

```powershell
.\.venv\Scripts\pytest -v
```

### 3. Launch OpenNotebook AI

To start both the FastAPI backend service and the desktop UI:

```powershell
.\.venv\Scripts\python run_desktop.py
```

The application will initialize the SQLite database with FTS5 virtual tables and launch the desktop workspace on `http://127.0.0.1:8765`.

---

## ⚙️ Configuration & Environment Variables

Copy `.env.example` to `.env` to configure optional server parameters:

```ini
APP_HOST=127.0.0.1
APP_PORT=8765
DEBUG=True

# Default Local OCR Engine
DEFAULT_OCR_ENGINE=local

# Local AI Runtime (Ollama)
OLLAMA_BASE_URL=http://127.0.0.1:11434
DEFAULT_CHAT_MODEL=llama3.2:3b
DEFAULT_EMBEDDING_MODEL=all-minilm
```

---

## 🛡️ Security & Privacy Architecture

- **No Cloud Document Leakage**: Documents processed under `Local OCR` never leave your device.
- **Encrypted Credential Storage**: Baidu API keys are stored via the Windows Data Protection API (DPAPI) and Windows Credential Manager.
- **Safe Quota Cut-off**: Baidu requests are stopped at the 2,000 pages free tier limit (or lower user-defined threshold) to ensure zero unexpected billing.
- **Localhost Binding**: The backend binds exclusively to `127.0.0.1`, disallowing remote network access.
- **Strict Path Validation**: All file uploads are sanitized and verified for format and size restrictions.

---

## 📦 Windows Packaging & Distribution

To create a release bundle for Windows distribution:

```powershell
.\.venv\Scripts\python package-app.py
```

This compiles the Vite frontend, packages application resources, and prepares a standalone distribution directory under `dist_release/OpenNotebookAI_Windows` with a one-click launcher `Launch_OpenNotebook_AI.bat`. When Rust/Cargo is installed, running `npm run tauri build` in `frontend/` generates the native `.msi` / `.exe` installer.


---

## 🐳 Single-Container Production Deployment (Docker)

OpenNotebook AI can also be deployed as a **single unified HTTPS container** (`Dockerfile` + `docker-compose.yml`) bundling Nginx TLS reverse proxy, compiled React SPA, FastAPI + PaddleOCR 3.x (`OCR_CPU_THREADS=6` default for 6-core / 16 GB RAM hosts), and internal Ollama (`llama3.2:3b` + `all-minilm`):

```powershell
Copy-Item .env.example .env
# Set OPENNOTEBOOK_SECRET_KEY, OPENNOTEBOOK_ADMIN_PASSWORD, and CORS_ORIGINS in .env
.\deploy\scripts\install.ps1          # Use -UseGpu if NVIDIA GPU + container toolkit installed
.\deploy\scripts\health-check.ps1
```

See [docs/PRODUCTION_ARCHITECTURE.md](docs/PRODUCTION_ARCHITECTURE.md), [docs/INSTALLATION_GUIDE.md](docs/INSTALLATION_GUIDE.md), and [docs/SECURITY_GUIDE.md](docs/SECURITY_GUIDE.md) for complete server documentation.
