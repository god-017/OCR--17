"""
Windows Application Packaging Script for OpenNotebook AI.
Builds frontend Vite assets, sets up distribution artifacts,
and packages the desktop application with Tauri or PyInstaller.
"""
import subprocess
import sys
import shutil
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = ROOT_DIR / "frontend"
DIST_DIR = ROOT_DIR / "dist_release"

def run_command(cmd, cwd=None):
    print(f"\n>> Running: {cmd}")
    res = subprocess.run(cmd, shell=True, cwd=cwd)
    if res.returncode != 0:
        print(f"Command failed with exit code {res.returncode}")
        return False
    return True

def package_application():
    print("=" * 60)
    print("Packaging OpenNotebook AI for Windows Distribution")
    print("=" * 60)

    # 1. Build Frontend
    print("\n[Step 1/3] Compiling React Vite Frontend...")
    if not run_command("npm run build", cwd=FRONTEND_DIR):
        print("Frontend compilation failed.")
        return False

    # 2. Check Tauri Build capability
    print("\n[Step 2/3] Checking Tauri 2 build toolchain...")
    cargo_exists = shutil.which("cargo") is not None
    if cargo_exists:
        print("Rust Cargo detected. Building Tauri 2 installer (MSI/NSIS)...")
        run_command("npm run tauri build", cwd=FRONTEND_DIR)
    else:
        print("Note: Cargo is not installed in the current environment.")
        print("Creating standalone Windows distribution package with bundled frontend & Python runtime.")

    # 3. Create Distribution Bundle
    print("\n[Step 3/3] Creating Windows distribution package...")
    DIST_DIR.mkdir(exist_ok=True)
    bundle_target = DIST_DIR / "OpenNotebookAI_Windows"
    bundle_target.mkdir(exist_ok=True)

    # Copy frontend dist
    shutil.copytree(FRONTEND_DIR / "dist", bundle_target / "frontend" / "dist", dirs_exist_ok=True)
    # Copy backend
    shutil.copytree(ROOT_DIR / "backend", bundle_target / "backend", dirs_exist_ok=True)
    # Copy launcher & config
    shutil.copy2(ROOT_DIR / "run_desktop.py", bundle_target / "run_desktop.py")
    shutil.copy2(ROOT_DIR / ".env.example", bundle_target / ".env.example")
    shutil.copy2(ROOT_DIR / "README.md", bundle_target / "README.md")

    # Create robust Windows batch launcher with auto-environment resolution
    launcher_bat = bundle_target / "Launch_OpenNotebook_AI.bat"
    batch_script = (
        "@echo off\r\n"
        "setlocal enabledelayedexpansion\r\n"
        "title OpenNotebook AI\r\n"
        "cd /d \"%~dp0\"\r\n\r\n"
        "echo =========================================================\r\n"
        "echo              OPENNOTEBOOK AI WINDOWS LAUNCHER\r\n"
        "echo =========================================================\r\n\r\n"
        ":: 1. Check local .venv\r\n"
        "if exist \"%~dp0.venv\\Scripts\\python.exe\" (\r\n"
        "    set \"PY_EXE=%~dp0.venv\\Scripts\\python.exe\"\r\n"
        "    goto launch\r\n"
        ")\r\n\r\n"
        ":: 2. Check parent workspace .venv\r\n"
        "if exist \"%~dp0..\\..\\.venv\\Scripts\\python.exe\" (\r\n"
        "    set \"PY_EXE=%~dp0..\\..\\.venv\\Scripts\\python.exe\"\r\n"
        "    goto launch\r\n"
        ")\r\n\r\n"
        ":: 3. Check D:\\ocrllm\\.venv\r\n"
        "if exist \"D:\\ocrllm\\.venv\\Scripts\\python.exe\" (\r\n"
        "    set \"PY_EXE=D:\\ocrllm\\.venv\\Scripts\\python.exe\"\r\n"
        "    goto launch\r\n"
        ")\r\n\r\n"
        ":: 4. Check system python for dependencies\r\n"
        "where python >nul 2>&1\r\n"
        "if %ERRORLEVEL% equ 0 (\r\n"
        "    python -c \"import pydantic_settings, fastapi\" >nul 2>&1\r\n"
        "    if !ERRORLEVEL! equ 0 (\r\n"
        "        set \"PY_EXE=python\"\r\n"
        "        goto launch\r\n"
        "    )\r\n"
        "    echo Setting up dedicated virtual environment in %~dp0.venv...\r\n"
        "    python -m venv \"%~dp0.venv\"\r\n"
        "    if exist \"%~dp0.venv\\Scripts\\pip.exe\" (\r\n"
        "        echo Installing dependencies from backend\\requirements.txt...\r\n"
        "        \"%~dp0.venv\\Scripts\\pip.exe\" install -r \"%~dp0backend\\requirements.txt\"\r\n"
        "        set \"PY_EXE=%~dp0.venv\\Scripts\\python.exe\"\r\n"
        "        goto launch\r\n"
        "    )\r\n"
        ")\r\n\r\n"
        "echo [ERROR] No working Python virtual environment detected.\r\n"
        "echo Please install dependencies via: pip install -r backend\\requirements.txt\r\n"
        "pause\r\n"
        "exit /b 1\r\n\r\n"
        ":launch\r\n"
        "echo Starting OpenNotebook AI with: !PY_EXE!\r\n"
        "\"!PY_EXE!\" \"%~dp0run_desktop.py\"\r\n"
        "pause\r\n"
    )
    launcher_bat.write_text(batch_script, encoding="utf-8")

    print(f"\n[SUCCESS] Windows distribution ready at: {bundle_target}")
    return True

if __name__ == "__main__":
    package_application()
