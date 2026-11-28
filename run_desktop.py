"""
OpenNotebook AI - Unified Desktop Application Launcher.
Starts the FastAPI backend service and opens the desktop interface.
Includes self-healing virtual environment detection.
"""
import sys
import os
import shutil
from pathlib import Path

# Self-healing virtualenv and PyInstaller frozen resolution
IS_FROZEN = getattr(sys, "frozen", False)
if IS_FROZEN:
    ROOT_DIR = Path(getattr(sys, "_MEIPASS", sys.executable)).resolve()
    APP_DIR = Path(sys.executable).resolve().parent
else:
    ROOT_DIR = Path(__file__).resolve().parent
    APP_DIR = ROOT_DIR

    try:
        import pydantic_settings
        import fastapi
    except ImportError:
        # Try finding an active virtual environment in current or parent folders
        candidate_venvs = [
            ROOT_DIR / ".venv" / "Scripts" / "python.exe",
            ROOT_DIR.parent.parent / ".venv" / "Scripts" / "python.exe",
            Path("D:/ocrllm/.venv/Scripts/python.exe"),
        ]
        re_executed = False
        for venv_python in candidate_venvs:
            if venv_python.exists():
                print(f"[OpenNotebook AI] Detected virtual environment: {venv_python}")
                print("[OpenNotebook AI] Re-launching application with configured environment...")
                import subprocess
                res = subprocess.run([str(venv_python), str(__file__)] + sys.argv[1:])
                sys.exit(res.returncode)
                re_executed = True
                break

        if not re_executed:
            print("[ERROR] Required packages (pydantic_settings, fastapi) not found.")
            print("Please activate your virtual environment or run: pip install -r backend/requirements.txt")
            sys.exit(1)

# Configure environment for bundled local runtimes (Ollama, Tesseract, Models)
def configure_bundled_environment():
    # 1. Bundled Ollama
    ollama_candidates = [
        APP_DIR / "runtime" / "ollama",
        ROOT_DIR / "runtime" / "ollama"
    ]
    for o_dir in ollama_candidates:
        if o_dir.exists() and (o_dir / "ollama.exe").exists():
            os.environ["PATH"] = str(o_dir) + os.pathsep + os.environ.get("PATH", "")
            print(f"[OpenNotebook AI] Configured bundled Ollama runtime: {o_dir}")
            break

    # 2. Bundled Models directory for Ollama
    models_candidates = [
        APP_DIR / "models",
        ROOT_DIR / "models",
        Path(os.environ.get("LOCALAPPDATA", "")) / "OpenNotebookAI" / "models"
    ]
    for m_dir in models_candidates:
        if m_dir.exists() and (m_dir / "manifests").exists():
            os.environ["OLLAMA_MODELS"] = str(m_dir)
            print(f"[OpenNotebook AI] Configured local model storage: {m_dir}")
            break

    # 3. Bundled Tesseract OCR
    tess_candidates = [
        APP_DIR / "runtime" / "tesseract",
        ROOT_DIR / "runtime" / "tesseract"
    ]
    for t_dir in tess_candidates:
        if t_dir.exists() and (t_dir / "tesseract.exe").exists():
            os.environ["PATH"] = str(t_dir) + os.pathsep + os.environ.get("PATH", "")
            tessdata = t_dir / "tessdata"
            if tessdata.exists():
                os.environ["TESSDATA_PREFIX"] = str(tessdata)
            print(f"[OpenNotebook AI] Configured bundled Tesseract OCR: {t_dir}")
            break

configure_bundled_environment()

import time
import socket
import threading
import webbrowser
import urllib.request
import uvicorn

BACKEND_DIR = ROOT_DIR / "backend"
if not BACKEND_DIR.exists():
    for candidate in [
        APP_DIR / "backend",
        APP_DIR / "_internal" / "backend",
        ROOT_DIR / "_internal" / "backend"
    ]:
        if candidate.exists():
            BACKEND_DIR = candidate
            break

FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
if not FRONTEND_DIST.exists():
    for candidate in [
        APP_DIR / "frontend" / "dist",
        APP_DIR / "_internal" / "frontend" / "dist",
        ROOT_DIR / "_internal" / "frontend" / "dist"
    ]:
        if candidate.exists():
            FRONTEND_DIST = candidate
            break

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings
from app.main import app

def is_port_in_use(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex((host, port)) == 0

def ensure_ollama_running():
    """Verify local Ollama service is active; start bundled service if needed."""
    try:
        req = urllib.request.Request(f"{settings.OLLAMA_BASE_URL}/api/tags")
        with urllib.request.urlopen(req, timeout=1.5):
            print("[OpenNotebook AI] Local Ollama service is active and responsive.")
            return
    except Exception:
        pass

    ollama_exe = shutil.which("ollama")
    if not ollama_exe:
        for c in [APP_DIR / "runtime" / "ollama" / "ollama.exe", ROOT_DIR / "runtime" / "ollama" / "ollama.exe"]:
            if c.exists():
                ollama_exe = str(c)
                break

    if ollama_exe:
        print(f"[OpenNotebook AI] Starting background Ollama daemon: {ollama_exe} serve")
        import subprocess
        flags = 0
        if sys.platform == "win32":
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        try:
            subprocess.Popen([ollama_exe, "serve"], creationflags=flags)
            time.sleep(2.0)
        except Exception as e:
            print(f"[OpenNotebook AI] Warning: Failed to auto-start Ollama: {e}")

def start_backend():
    print(f"[OpenNotebook AI] Initializing local backend on http://{settings.APP_HOST}:{settings.APP_PORT}...")
    uvicorn.run(
        app,
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        log_level="warning"
    )

def main():
    if "--check" in sys.argv:
        print(f"[SUCCESS] OpenNotebook AI imported successfully. Python executable: {sys.executable}")
        return

    print("=" * 65)
    print("           OPENNOTEBOOK AI — PRIVACY-FIRST DOCUMENT RESEARCH")
    print("=" * 65)
    print(f"Data directory: {settings.DATA_DIR}")
    print(f"Default OCR: {settings.DEFAULT_OCR_ENGINE}")
    print(f"Local AI Endpoint: {settings.OLLAMA_BASE_URL}")

    # Mount compiled frontend static build if it exists
    if FRONTEND_DIST.exists():
        from fastapi.staticfiles import StaticFiles
        from fastapi.responses import FileResponse

        @app.get("/")
        async def serve_index():
            return FileResponse(str(FRONTEND_DIST / "index.html"))

        app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
        print(f"[OpenNotebook AI] Serving production frontend build from {FRONTEND_DIST}")

    # Ensure Ollama service is active
    ensure_ollama_running()

    # Start backend server in daemon thread
    if not is_port_in_use(settings.APP_PORT, settings.APP_HOST):
        server_thread = threading.Thread(target=start_backend, daemon=True)
        server_thread.start()
        time.sleep(1.5)
    else:
        print(f"[OpenNotebook AI] Backend already active on port {settings.APP_PORT}.")

    app_url = f"http://{settings.APP_HOST}:{settings.APP_PORT}"

    # Try opening with webview if installed, otherwise open in default browser
    opened_webview = False
    try:
        import webview
        print("[OpenNotebook AI] Launching native Windows WebView2 desktop shell...")
        webview.create_window(
            title="OpenNotebook AI",
            url=app_url,
            width=1280,
            height=850,
            min_size=(960, 640)
        )
        opened_webview = True
        webview.start()
    except ImportError:
        pass

    if not opened_webview:
        if "--no-browser" not in sys.argv:
            print(f"[OpenNotebook AI] Opening desktop browser interface: {app_url}")
            webbrowser.open(app_url)
        else:
            print(f"[OpenNotebook AI] Running in headless/service mode at: {app_url} (no browser auto-open)")

        print("\nOpenNotebook AI is running. Press Ctrl+C to terminate.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nShutting down OpenNotebook AI.")

if __name__ == "__main__":
    main()
