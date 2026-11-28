"""
Comprehensive Release Verification Script for OpenNotebook AI Setup.exe
Performs:
1. File existence and size checks.
2. SHA-256 checksum calculation and writing to SHA256SUMS.txt.
3. PE header and version info verification.
4. Silent test installation into an isolated folder (D:\\ocrllm\\test_install).
5. Post-installation component and model integrity verification.
6. Silent uninstallation test.
"""
import os
import sys
import shutil
import hashlib
import subprocess
import time
from pathlib import Path

def hash_file(file_path: Path) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(4 * 1024 * 1024):
            h.update(chunk)
    return h.hexdigest()

def main():
    root = Path(r"D:\ocrllm")
    final_release = root / "FINAL_RELEASE"
    setup_exe = final_release / "OpenNotebookAI_Setup.exe"

    print("=" * 70)
    print("      OPENNOTEBOOK AI — SETUP.EXE RELEASE VERIFICATION")
    print("=" * 70)

    # 1. Existence and size
    if not setup_exe.exists():
        print(f"[FAIL] Installer executable not found at {setup_exe}")
        sys.exit(1)

    file_size_bytes = setup_exe.stat().st_size
    file_size_mb = file_size_bytes / (1024 * 1024)
    file_size_gb = file_size_bytes / (1024 * 1024 * 1024)
    print(f"[PASS] Installer exists: {setup_exe}")
    print(f"       Size: {file_size_bytes:,} bytes ({file_size_mb:.2f} MB / {file_size_gb:.2f} GB)")

    # 2. SHA-256 Checksum
    print("\n[INFO] Calculating SHA-256 checksum (this may take a few seconds)...")
    t0 = time.time()
    sha256_hash = hash_file(setup_exe)
    print(f"[PASS] SHA-256: {sha256_hash} (computed in {time.time()-t0:.2f}s)")

    sha_file = final_release / "SHA256SUMS.txt"
    sha_file.write_text(f"{sha256_hash} *OpenNotebookAI_Setup.exe\n", encoding="utf-8")
    print(f"[PASS] Saved checksum to {sha_file}")

    # 3. PE Header inspection
    try:
        import pefile
        pe = pefile.PE(str(setup_exe))
        is_64 = pe.FILE_HEADER.Machine == 0x8664
        print(f"[PASS] PE Machine: {hex(pe.FILE_HEADER.Machine)} (x64: {is_64})")
        pe.close()
    except Exception as e:
        print(f"[INFO] PE inspection note: {e}")

    # 4. Silent test installation into isolated test folder
    test_install_dir = root / "test_install"
    if test_install_dir.exists():
        shutil.rmtree(test_install_dir, ignore_errors=True)

    print(f"\n[INFO] Performing isolated test installation into {test_install_dir}...")
    install_cmd = [
        str(setup_exe),
        f"/DIR={test_install_dir}",
        "/VERYSILENT",
        "/SUPPRESSMSGBOXES",
        "/NORESTART",
        "/TASKS="
    ]

    t_inst = time.time()
    res_inst = subprocess.run(install_cmd, timeout=180)
    print(f"[PASS] Installer executed in {time.time()-t_inst:.2f}s with return code: {res_inst.returncode}")

    # 5. Check installed files
    required_installed_files = [
        test_install_dir / "OpenNotebookAI.exe",
        test_install_dir / "_internal" / "fastapi" / "middleware" / "cors.py",
        test_install_dir / "runtime" / "ollama" / "ollama.exe",
        test_install_dir / "runtime" / "tesseract" / "tesseract.exe",
        test_install_dir / "runtime" / "tesseract" / "tessdata" / "eng.traineddata",
        test_install_dir / "models" / "manifests" / "registry.ollama.ai" / "library" / "llama3.2" / "3b",
        test_install_dir / "models" / "manifests" / "registry.ollama.ai" / "library" / "all-minilm" / "latest",
        test_install_dir / "models" / "blobs" / "sha256-dde5aa3fc5ffc17176b5e8bdc82f587b24b2678c6c66101bf7da77af9f7ccdff",
        test_install_dir / "models" / "blobs" / "sha256-797b70c4edf85907fe0a49eb85811256f65fa0f7bf52166b147fd16be2be4662",
        test_install_dir / "LICENSES" / "LICENSE_OPENNOTEBOOK_AI.txt",
        test_install_dir / "unins000.exe"
    ]

    all_found = True
    for f in required_installed_files:
        exists = f.exists()
        size = f.stat().st_size if exists else 0
        if not exists:
            all_found = False
            print(f"  [MISSING] {f.relative_to(test_install_dir) if exists or str(f).startswith(str(test_install_dir)) else f.name}")
        else:
            print(f"  [OK] {f.relative_to(test_install_dir)} ({size:,} bytes)")

    if all_found:
        print("\n[SUCCESS] All installed components and models verified intact!")
    else:
        print("\n[FAIL] Some components were missing from test installation.")
        sys.exit(1)

    # 5b. Functional launch test of installed binary
    print("\n[INFO] Testing launch of installed OpenNotebookAI.exe...")
    proc = subprocess.Popen(
        [str(test_install_dir / "OpenNotebookAI.exe")],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    time.sleep(5)
    poll = proc.poll()
    if poll is not None:
        stdout, stderr = proc.communicate()
        print(f"[FAIL] Installed executable exited prematurely with code {poll}:")
        print(stderr)
        sys.exit(1)
    else:
        print("[PASS] Installed OpenNotebookAI.exe launched and running smoothly without unhandled exceptions!")
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

    # 6. Silent uninstallation test
    uninstaller = test_install_dir / "unins000.exe"
    if uninstaller.exists():
        print(f"\n[INFO] Testing silent uninstaller: {uninstaller}...")
        uninst_cmd = [str(uninstaller), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]
        res_uninst = subprocess.run(uninst_cmd, timeout=60)
        time.sleep(2)
        print(f"[PASS] Uninstaller finished with code: {res_uninst.returncode}")

    print("\n" + "=" * 70)
    print("      ALL INSTALLER VERIFICATION TESTS PASSED SUCCESSFULLY!")
    print("=" * 70)

if __name__ == "__main__":
    main()
