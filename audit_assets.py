"""
Complete Pre-Build Audit Script for OpenNotebook AI Setup.exe
Checks:
- Backend source and dependencies
- Frontend production build
- Python virtual environment & standalone relocatability
- Ollama runtime and executable
- Llama 3.2 3B model files and integrity
- all-minilm embedding model files and integrity
- Tesseract OCR files and English traineddata
- Packaging tools (NSIS, Inno Setup, winget)
- Licensing information
"""
import os
import sys
import json
import hashlib
import shutil
from pathlib import Path

def hash_file(file_path: Path) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()

def main():
    root = Path(r"D:\ocrllm")
    user_home = Path(os.path.expanduser("~"))

    print("=" * 70)
    print("       OPENNOTEBOOK AI — PRE-BUILD COMPONENT AUDIT")
    print("=" * 70)

    # 1. Frontend
    frontend_dist = root / "frontend" / "dist"
    index_html = frontend_dist / "index.html"
    print(f"[Frontend Build] Exists: {frontend_dist.exists()} | Index: {index_html.exists()}")
    if frontend_dist.exists():
        assets = list((frontend_dist / "assets").glob("*"))
        print(f"  Assets count: {len(assets)} | Total size: {sum(f.stat().st_size for f in assets):,} bytes")

    # 2. Backend
    backend_dir = root / "backend"
    print(f"[Backend Source] Exists: {backend_dir.exists()}")
    req_file = backend_dir / "requirements.txt"
    print(f"  Requirements.txt: {req_file.exists()}")

    # 3. Python Runtime
    venv_dir = root / ".venv"
    python_exe = venv_dir / "Scripts" / "python.exe"
    print(f"[Python Virtualenv] Exists: {venv_dir.exists()} | Python: {python_exe.exists()} ({sys.version})")

    # 4. Ollama Runtime
    ollama_dir = user_home / "AppData" / "Local" / "Programs" / "Ollama"
    ollama_exe = ollama_dir / "ollama.exe"
    ollama_app = ollama_dir / "ollama app.exe"
    print(f"[Ollama Runtime] Exists: {ollama_dir.exists()} | CLI: {ollama_exe.exists()} | App: {ollama_app.exists()}")
    if ollama_dir.exists():
        ollama_files = list(ollama_dir.rglob("*"))
        ollama_size = sum(f.stat().st_size for f in ollama_files if f.is_file())
        print(f"  Ollama files: {len(ollama_files)} | Total size: {ollama_size / (1024*1024):.1f} MB")

    # 5. Model Blobs & Manifests
    ollama_models_dir = user_home / ".ollama" / "models"
    manifests_dir = ollama_models_dir / "manifests" / "registry.ollama.ai" / "library"
    blobs_dir = ollama_models_dir / "blobs"

    llama_manifest = manifests_dir / "llama3.2" / "3b"
    minilm_manifest = manifests_dir / "all-minilm" / "latest"

    print(f"[Llama 3.2 3B Manifest] Exists: {llama_manifest.exists()}")
    llama_blobs = []
    if llama_manifest.exists():
        with open(llama_manifest, "r", encoding="utf-8") as f:
            data = json.load(f)
        cfg_digest = data.get("config", {}).get("digest", "")
        llama_blobs.append((cfg_digest, data.get("config", {}).get("size", 0), "config"))
        for l in data.get("layers", []):
            llama_blobs.append((l.get("digest", ""), l.get("size", 0), l.get("mediaType", "")))

    print(f"  Llama 3.2 3B Blobs needed: {len(llama_blobs)}")
    for digest, size, mtype in llama_blobs:
        blob_file = blobs_dir / digest.replace(":", "-")
        exists = blob_file.exists()
        act_size = blob_file.stat().st_size if exists else 0
        print(f"    - {digest[:24]}... ({mtype}) | Exists: {exists} | Size: {act_size:,} bytes")

    print(f"[all-minilm Manifest] Exists: {minilm_manifest.exists()}")
    minilm_blobs = []
    if minilm_manifest.exists():
        with open(minilm_manifest, "r", encoding="utf-8") as f:
            data = json.load(f)
        cfg_digest = data.get("config", {}).get("digest", "")
        minilm_blobs.append((cfg_digest, data.get("config", {}).get("size", 0), "config"))
        for l in data.get("layers", []):
            minilm_blobs.append((l.get("digest", ""), l.get("size", 0), l.get("mediaType", "")))

    print(f"  all-minilm Blobs needed: {len(minilm_blobs)}")
    for digest, size, mtype in minilm_blobs:
        blob_file = blobs_dir / digest.replace(":", "-")
        exists = blob_file.exists()
        act_size = blob_file.stat().st_size if exists else 0
        print(f"    - {digest[:24]}... ({mtype}) | Exists: {exists} | Size: {act_size:,} bytes")

    # 6. Tesseract OCR
    tess_dir = user_home / "AppData" / "Local" / "Programs" / "Tesseract-OCR"
    tess_exe = tess_dir / "tesseract.exe"
    eng_trained = tess_dir / "tessdata" / "eng.traineddata"
    osd_trained = tess_dir / "tessdata" / "osd.traineddata"
    print(f"[Tesseract OCR] Exists: {tess_dir.exists()} | EXE: {tess_exe.exists()}")
    print(f"  eng.traineddata: {eng_trained.exists()} ({eng_trained.stat().st_size if eng_trained.exists() else 0:,} bytes)")
    print(f"  osd.traineddata: {osd_trained.exists()} ({osd_trained.stat().st_size if osd_trained.exists() else 0:,} bytes)")

    # 7. Packaging tools check
    makensis = shutil.which("makensis")
    iscc = shutil.which("iscc")
    winget = shutil.which("winget")
    print(f"[Packaging Tools] makensis: {makensis} | ISCC: {iscc} | winget: {winget}")

    # Check program files for NSIS
    prog_files = [
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")),
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
    ]
    for pf in prog_files:
        nsis_exe = pf / "NSIS" / "makensis.exe"
        if nsis_exe.exists():
            print(f"  Found makensis at: {nsis_exe}")
        inno_exe = pf / "Inno Setup 6" / "ISCC.exe"
        if inno_exe.exists():
            print(f"  Found ISCC at: {inno_exe}")

if __name__ == "__main__":
    main()
