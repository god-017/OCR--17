"""
Asset staging script for OpenNotebook AI Setup.exe
Stages:
- Application executable and dependencies (app/)
- Bundled Ollama Windows runtime (runtime/ollama/)
- Bundled Tesseract OCR (runtime/tesseract/)
- Bundled Ollama models: llama3.2:3b and all-minilm:latest (models/)
- Licenses and documentation (LICENSES/)
"""
import os
import shutil
import hashlib
from pathlib import Path

def copy_file(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists() or dst.stat().st_size != src.stat().st_size:
        print(f"  Copying: {src.name} -> {dst}")
        shutil.copy2(src, dst)

def main():
    root = Path(r"D:\ocrllm")
    user_home = Path(os.path.expanduser("~"))
    staging = root / "installer_staging"
    staging.mkdir(parents=True, exist_ok=True)

    print("=" * 70)
    print("      STAGING ASSETS FOR OPENNOTEBOOK AI SETUP.EXE")
    print("=" * 70)

    # 1. Stage Application (app/)
    print("\n[1/5] Staging Application Files...")
    app_staging = staging / "app"
    if app_staging.exists():
        shutil.rmtree(app_staging, ignore_errors=True)
    app_staging.mkdir(parents=True, exist_ok=True)

    dist_app = root / "dist" / "OpenNotebookAI"
    if dist_app.exists():
        for item in dist_app.glob("*"):
            if item.is_file():
                copy_file(item, app_staging / item.name)
            elif item.is_dir():
                dst_sub = app_staging / item.name
                shutil.copytree(item, dst_sub, dirs_exist_ok=True)
        print(f"  Copied PyInstaller distribution from {dist_app}")

    # Copy icons
    copy_file(root / "app_icon.ico", app_staging / "app_icon.ico")
    copy_file(root / "README.md", app_staging / "README.md")

    # 2. Stage Ollama Runtime (runtime/ollama/)
    print("\n[2/5] Staging Ollama Windows Runtime...")
    ollama_src = user_home / "AppData" / "Local" / "Programs" / "Ollama"
    ollama_dest = staging / "runtime" / "ollama"
    ollama_dest.mkdir(parents=True, exist_ok=True)

    if ollama_src.exists():
        for item in ollama_src.glob("*"):
            if "unins" in item.name.lower():
                continue
            if item.is_file():
                copy_file(item, ollama_dest / item.name)
            elif item.is_dir():
                shutil.copytree(item, ollama_dest / item.name, dirs_exist_ok=True, ignore=shutil.ignore_patterns("unins*"))
        print(f"  Staged Ollama runtime to {ollama_dest}")

    # 3. Stage Tesseract OCR (runtime/tesseract/)
    print("\n[3/5] Staging Tesseract OCR...")
    tess_src = user_home / "AppData" / "Local" / "Programs" / "Tesseract-OCR"
    tess_dest = staging / "runtime" / "tesseract"
    tess_dest.mkdir(parents=True, exist_ok=True)

    if tess_src.exists():
        for item in tess_src.glob("*"):
            if "unins" in item.name.lower():
                continue
            if item.is_file():
                copy_file(item, tess_dest / item.name)
            elif item.is_dir():
                shutil.copytree(item, tess_dest / item.name, dirs_exist_ok=True, ignore=shutil.ignore_patterns("unins*"))
        print(f"  Staged Tesseract OCR to {tess_dest}")

    # 4. Stage AI Models (models/)
    print("\n[4/5] Staging AI Models (llama3.2:3b and all-minilm:latest)...")
    models_src = user_home / ".ollama" / "models"
    models_dest = staging / "models"
    models_dest.mkdir(parents=True, exist_ok=True)

    # Manifests
    llama_man = models_src / "manifests" / "registry.ollama.ai" / "library" / "llama3.2" / "3b"
    minilm_man = models_src / "manifests" / "registry.ollama.ai" / "library" / "all-minilm" / "latest"
    copy_file(llama_man, models_dest / "manifests" / "registry.ollama.ai" / "library" / "llama3.2" / "3b")
    copy_file(minilm_man, models_dest / "manifests" / "registry.ollama.ai" / "library" / "all-minilm" / "latest")

    # Blobs
    required_blobs = [
        # Llama 3.2 3B
        "sha256-34bb5ab01051a11372a91f95f3fbbc51173eed8e7f13ec395b9ae9b8bd0e242b",
        "sha256-dde5aa3fc5ffc17176b5e8bdc82f587b24b2678c6c66101bf7da77af9f7ccdff",
        "sha256-966de95ca8a62200913e3f8bfbf84c8494536f1b94b49166851e76644e966396",
        "sha256-fcc5a6bec9daf9b561a68827b67ab6088e1dba9d1fa2a50d7bbcc8384e0a265d",
        "sha256-a70ff7e570d97baaf4e62ac6e6ad9975e04caa6d900d3742d37698494479e0cd",
        "sha256-56bb8bd477a519ffa694fc449c2413c6f0e1d3b1c88fa7e3c9d88d3ae49d4dcb",
        "sha256-a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72",
        # all-minilm
        "sha256-548455b7265836afeea130cfc8919fa3311af2a55b9fec3cbd04e811bb600ee8",
        "sha256-797b70c4edf85907fe0a49eb85811256f65fa0f7bf52166b147fd16be2be4662",
        "sha256-c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4",
        "sha256-85011998c600549934d2b696d7f0cb5078192b56f6c954f6987bf9228870017e",
        "sha256-1b226e2802dbb772b5fc32a58f103ca1804ef7501331012de126ab22f67475ef"
    ]

    blobs_src = models_src / "blobs"
    blobs_dest = models_dest / "blobs"
    blobs_dest.mkdir(parents=True, exist_ok=True)
    total_model_bytes = 0
    for b in set(required_blobs):
        src_blob = blobs_src / b
        if src_blob.exists():
            copy_file(src_blob, blobs_dest / b)
            total_model_bytes += src_blob.stat().st_size
        else:
            print(f"  WARNING: Missing blob {b}")

    print(f"  Total staged models size: {total_model_bytes / (1024*1024*1024):.2f} GB")

    # 5. Stage Licenses (LICENSES/)
    print("\n[5/5] Staging Licenses...")
    lic_src = root / "LICENSES"
    lic_dest = staging / "LICENSES"
    lic_dest.mkdir(parents=True, exist_ok=True)
    if lic_src.exists():
        for item in lic_src.glob("*.txt"):
            copy_file(item, lic_dest / item.name)

    print("\n" + "=" * 70)
    print("         ALL ASSETS STAGED SUCCESSFULLY IN:")
    print(f"         {staging}")
    print("=" * 70)

if __name__ == "__main__":
    main()
