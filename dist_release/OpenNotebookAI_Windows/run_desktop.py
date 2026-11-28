"""
OpenNotebook AI - Unified Desktop Application Launcher.
Starts the FastAPI backend service and opens the desktop interface.
Includes self-healing virtual environment detection.
"""
import sys
import os
from pathlib import Path

# Self-healing virtualenv resolution
ROOT_DIR = Path(__file__).resolve().parent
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

import time
import socket
import threading
import webbrowser
import uvicorn

BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"

sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings
from app.main import app

def is_port_in_use(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex((host, port)) == 0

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

    if not opened_webview and "--no-browser" not in sys.argv:
        print(f"[OpenNotebook AI] Opening desktop browser interface: {app_url}")
        webbrowser.open(app_url)
    elif "--no-browser" in sys.argv:
        print(f"[OpenNotebook AI] Running in headless/service mode at: {app_url} (no browser auto-open)")
        print("\nApplication running. Press Ctrl+C to terminate.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nShutting down OpenNotebook AI.")

if __name__ == "__main__":
    main()
