# OPEN-SOURCE ATTRIBUTION & PROJECT GENEALOGY
**OpenNotebook AI — Transparency & Third-Party Attribution**  
**Date**: November 24, 2026  
**Project Origin**: Independently Engineered Local AI Application

---

## 1. Project Origin Statement

OpenNotebook AI was independently conceptualized and engineered from the ground up as a **privacy-first, local-only document intelligence and Purchase Order comparison application**.

It is **NOT a fork** of any single open-source monolithic repository. Rather, it synthesizes modern local AI paradigms (inspired by Google NotebookLM's research UI experience) with open-source runtimes, local neural model weights, and computer vision libraries.

---

## 2. Bundled Core Runtimes & Machine Learning Models

| Component | Upstream Repository / Publisher | License | Reused Components & Scope | Modifications Made |
|---|---|---|---|---|
| **Ollama Runtime** | [ollama/ollama](https://github.com/ollama/ollama) | MIT License | Windows x64 binary execution daemon (`ollama.exe`) | Integrated via HTTP IPC at `127.0.0.1:11434`; configured with custom models directory. |
| **Meta Llama 3.2 3B** | [meta-llama/llama-models](https://github.com/meta-llama/llama-models) | Llama 3.2 Community License | Quantized GGUF/Ollama model weights (`llama3.2:3b`) | Loaded strictly on-device; prompted with strict non-hallucinating document grounding rules. |
| **All-MiniLM-L6-v2** | [sentence-transformers/all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | Apache 2.0 | Quantized 384-dimensional embedding model | Utilized for local dense semantic embeddings and reciprocal rank fusion. |
| **Tesseract OCR** | [tesseract-ocr/tesseract](https://github.com/tesseract-ocr/tesseract) | Apache 2.0 | Tesseract 5.4.0 binary (`tesseract.exe`) + `eng.traineddata` | Bundled with custom projection-profile deskewing and contrast optimization preprocessing. |

---

## 3. Core Software Frameworks & Libraries

### A. Python Backend Stack
- **FastAPI** ([tiangolo/fastapi](https://github.com/tiangolo/fastapi)): MIT License. High-performance asynchronous API framework powering local HTTP endpoints.
- **Starlette** ([encode/starlette](https://github.com/encode/starlette)): BSD-3-Clause. Underlying ASGI toolkit for routing, CORS, and static asset streaming.
- **Uvicorn** ([encode/uvicorn](https://github.com/encode/uvicorn)): BSD-3-Clause. Lightweight ASGI web server for desktop execution.
- **PyMuPDF (fitz)** ([pymupdf/PyMuPDF](https://github.com/pymupdf/PyMuPDF)): GNU AGPL v3 / Commercial. High-fidelity PDF rendering, text coordinate extraction, and report generation.
- **SQLAlchemy** ([sqlalchemy/sqlalchemy](https://github.com/sqlalchemy/sqlalchemy)): MIT License. Relational data modeling for SQLite persistence.
- **SQLite3 & FTS5** ([sqlite/sqlite](https://sqlite.org)): Public Domain / Dedicated. WAL-mode relational database with BM25 full-text search.
- **Pillow (PIL)** ([python-pillow/Pillow](https://github.com/python-pillow/Pillow)): HPND License. Image loading, deskewing, rotation, and contrast normalization.
- **Pytesseract** ([madmaze/pytesseract](https://github.com/madmaze/pytesseract)): Apache 2.0. Python wrapper for Google's Tesseract-OCR Engine.
- **python-docx** ([python-openxml/python-docx](https://github.com/python-openxml/python-docx)): MIT License. Parsing Microsoft Word `.docx` documents.
- **HTTPX** ([encode/httpx](https://github.com/encode/httpx)): BSD-3-Clause. Async HTTP client for communicating with the local Ollama service.

### B. Frontend Web UI Stack
- **React 18** ([facebook/react](https://github.com/facebook/react)): MIT License. UI component library.
- **Vite** ([vitejs/vite](https://github.com/vitejs/vite)): MIT License. Frontend build system and asset bundler.
- **Tailwind CSS** ([tailwindlabs/tailwindcss](https://github.com/tailwindlabs/tailwindcss)): MIT License. Utility-first CSS styling.
- **Lucide React** ([lucide-icons/lucide](https://github.com/lucide-icons/lucide)): ISC License. Clean, accessible icon system.

---

## 4. Attribution Compliance Summary

- All upstream license texts are preserved in the `LICENSES/` directory and bundled with the installer.
- Meta Llama 3.2 attribution and community notices are strictly displayed.
- Tesseract OCR attribution notice is retained.
- The project is fully compliant with all third-party license requirements.
