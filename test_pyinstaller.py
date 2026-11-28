"""
Build PyInstaller standalone bundle for OpenNotebook AI with complete package collection.
"""
import subprocess
import sys
from pathlib import Path

root = Path(r"D:\ocrllm")
run_desktop = root / "run_desktop.py"
frontend_dist = root / "frontend" / "dist"
backend_dir = root / "backend"

# Find all internal modules in backend/app
hidden_backend_modules = []
for p in (backend_dir / "app").rglob("*.py"):
    rel = p.relative_to(backend_dir).with_suffix("")
    mod_name = ".".join(rel.parts)
    hidden_backend_modules.append(f"--hidden-import={mod_name}")

cmd = [
    str(root / ".venv" / "Scripts" / "pyinstaller.exe"),
    "--noconfirm",
    "--onedir",
    "--windowed",
    "--name", "OpenNotebookAI",
    f"--paths={backend_dir}",
    f"--add-data={frontend_dist};frontend/dist",
    f"--add-data={backend_dir};backend",
    f"--icon={root / 'app_icon.ico'}",
    # Full collection of all dependencies
    "--collect-all=fastapi",
    "--collect-all=starlette",
    "--collect-all=uvicorn",
    "--collect-all=pydantic",
    "--collect-all=pydantic_settings",
    "--collect-all=pydantic_core",
    "--collect-all=sqlalchemy",
    "--collect-all=httpx",
    "--collect-all=httpcore",
    "--collect-all=anyio",
    "--collect-all=sniffio",
    "--collect-all=fitz",
    "--collect-all=pymupdf",
    "--collect-all=docx",
    "--collect-all=pytesseract",
    "--collect-all=PIL",
    "--collect-all=keyring",
    "--collect-all=openpyxl",
    "--collect-all=pptx",
    "--collect-all=multipart",
    "--collect-all=websockets",
    "--hidden-import=sqlite3",
    "--hidden-import=fastapi.middleware.cors",
    "--hidden-import=fastapi.staticfiles",
    "--hidden-import=fastapi.responses",
    "--hidden-import=starlette.middleware.cors",
    "--hidden-import=starlette.staticfiles",
    "--hidden-import=starlette.responses",
] + hidden_backend_modules + [str(run_desktop)]

print(f"Running PyInstaller with {len(hidden_backend_modules)} backend submodules...")
res = subprocess.run(cmd, cwd=str(root))
print("PyInstaller exit code:", res.returncode)
if res.returncode != 0:
    sys.exit(res.returncode)
