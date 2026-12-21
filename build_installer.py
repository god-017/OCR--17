"""
Compile OpenNotebook AI Setup Installer using Inno Setup 6 (ISCC.exe).
"""
import os
import sys
import shutil
import subprocess
import time
from pathlib import Path

def main():
    root = Path(r"D:\ocrllm")
    final_release = root / "FINAL_RELEASE"
    final_release.mkdir(parents=True, exist_ok=True)

    # Copy licenses to FINAL_RELEASE as well
    shutil.copytree(root / "LICENSES", final_release / "LICENSES", dirs_exist_ok=True)

    # Locate ISCC
    candidates = [
        shutil.which("iscc"),
        shutil.which("iscc.exe"),
        r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        r"C:\Program Files\Inno Setup 6\ISCC.exe",
        os.path.expanduser(r"~\AppData\Local\Programs\Inno Setup 6\ISCC.exe")
    ]
    iscc_path = None
    for c in candidates:
        if c and os.path.exists(c):
            iscc_path = c
            break

    if not iscc_path:
        print("[ERROR] Inno Setup compiler ISCC.exe not found.")
        sys.exit(1)

    print(f"[OpenNotebook AI] Using Inno Setup Compiler: {iscc_path}")
    iss_file = root / "opennotebook_setup.iss"
    print(f"[OpenNotebook AI] Compiling setup script: {iss_file}")

    t0 = time.time()
    res = subprocess.run([iscc_path, str(iss_file)], text=True)
    duration = time.time() - t0
    print(f"\n[OpenNotebook AI] Compilation finished in {duration:.1f}s with exit code {res.returncode}")

    if res.returncode == 0:
        setup_exe = final_release / "OpenNotebookAI_Setup.exe"
        if setup_exe.exists():
            size_mb = setup_exe.stat().st_size / (1024 * 1024)
            print(f"[SUCCESS] Installer created at: {setup_exe}")
            print(f"[SUCCESS] Installer size: {size_mb:.2f} MB ({setup_exe.stat().st_size:,} bytes)")
        else:
            print("[ERROR] Installer file was not generated at expected location.")
            sys.exit(1)
    else:
        print("[ERROR] ISCC compilation failed.")
        sys.exit(res.returncode)

if __name__ == "__main__":
    main()
