@echo off
setlocal enabledelayedexpansion
title OpenNotebook AI
cd /d "%~dp0"

echo =========================================================
echo              OPENNOTEBOOK AI WINDOWS LAUNCHER
echo =========================================================

:: 1. Check local .venv
if exist "%~dp0.venv\Scripts\python.exe" (
    set "PY_EXE=%~dp0.venv\Scripts\python.exe"
    goto launch
)

:: 2. Check parent workspace .venv
if exist "%~dp0..\..\.venv\Scripts\python.exe" (
    set "PY_EXE=%~dp0..\..\.venv\Scripts\python.exe"
    goto launch
)

:: 3. Check D:\ocrllm\.venv
if exist "D:\ocrllm\.venv\Scripts\python.exe" (
    set "PY_EXE=D:\ocrllm\.venv\Scripts\python.exe"
    goto launch
)

:: 4. Check system python for dependencies
where python >nul 2>&1
if %ERRORLEVEL% equ 0 (
    python -c "import pydantic_settings, fastapi" >nul 2>&1
    if !ERRORLEVEL! equ 0 (
        set "PY_EXE=python"
        goto launch
    )
    echo Setting up dedicated virtual environment in %~dp0.venv...
    python -m venv "%~dp0.venv"
    if exist "%~dp0.venv\Scripts\pip.exe" (
        echo Installing dependencies from backend\requirements.txt...
        "%~dp0.venv\Scripts\pip.exe" install -r "%~dp0backend\requirements.txt"
        set "PY_EXE=%~dp0.venv\Scripts\python.exe"
        goto launch
    )
)

echo [ERROR] No working Python virtual environment detected.
echo Please install dependencies via: pip install -r backend\requirements.txt
pause
exit /b 1

:launch
echo Starting OpenNotebook AI with: !PY_EXE!
"!PY_EXE!" "%~dp0run_desktop.py"
pause
