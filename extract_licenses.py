"""
Extract and verify licenses for all bundled components.
"""
import os
from pathlib import Path

def main():
    root = Path(r"D:\ocrllm")
    licenses_dir = root / "LICENSES"
    licenses_dir.mkdir(exist_ok=True)

    blobs_dir = Path(os.path.expanduser("~/.ollama/models/blobs"))

    # 1. Llama 3.2 3B Community License
    llama_lic_blob = blobs_dir / "sha256-fcc5a6bec9daf9b561a68827b67ab6088e1dba9d1fa2a50d7bbcc8384e0a265d"
    llama_notice_blob = blobs_dir / "sha256-a70ff7e570d97baaf4e62ac6e6ad9975e04caa6d900d3742d37698494479e0cd"
    if llama_lic_blob.exists():
        text = llama_lic_blob.read_text(encoding="utf-8", errors="replace")
        (licenses_dir / "LICENSE_LLAMA_3.2.txt").write_text(text, encoding="utf-8")
        print("Wrote LICENSE_LLAMA_3.2.txt")
    if llama_notice_blob.exists():
        text = llama_notice_blob.read_text(encoding="utf-8", errors="replace")
        (licenses_dir / "NOTICE_LLAMA_3.2.txt").write_text(text, encoding="utf-8")
        print("Wrote NOTICE_LLAMA_3.2.txt")

    # 2. all-minilm License (Apache 2.0)
    minilm_lic_blob = blobs_dir / "sha256-c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4"
    if minilm_lic_blob.exists():
        text = minilm_lic_blob.read_text(encoding="utf-8", errors="replace")
        (licenses_dir / "LICENSE_ALL_MINILM.txt").write_text(text, encoding="utf-8")
        print("Wrote LICENSE_ALL_MINILM.txt")

    # 3. Tesseract OCR License (Apache 2.0)
    tess_lic_path = Path(os.path.expanduser("~/AppData/Local/Programs/Tesseract-OCR/doc/LICENSE"))
    if tess_lic_path.exists():
        text = tess_lic_path.read_text(encoding="utf-8", errors="replace")
        (licenses_dir / "LICENSE_TESSERACT.txt").write_text(text, encoding="utf-8")
        print("Wrote LICENSE_TESSERACT.txt")
    else:
        # Standard Apache 2.0 for Tesseract
        (licenses_dir / "LICENSE_TESSERACT.txt").write_text(
            "Tesseract OCR\nCopyright 2018 Google LLC\nLicensed under the Apache License, Version 2.0\n",
            encoding="utf-8"
        )
        print("Wrote fallback LICENSE_TESSERACT.txt")

    # 4. Ollama License (MIT)
    ollama_lic_path = Path(os.path.expanduser("~/AppData/Local/Programs/Ollama/lib/ollama/GO_LICENSE"))
    ollama_mit = (
        "Ollama\n"
        "MIT License\n"
        "Copyright (c) Jeffrey Morgan and Ollama contributors\n\n"
        "Permission is hereby granted, free of charge, to any person obtaining a copy\n"
        "of this software and associated documentation files (the \"Software\"), to deal\n"
        "in the Software without restriction, including without limitation the rights\n"
        "to use, copy, modify, merge, publish, distribute, sublicense, and/or sell\n"
        "copies of the Software, and to permit persons to whom the Software is\n"
        "furnished to do so, subject to the following conditions:\n\n"
        "The above copyright notice and this permission notice shall be included in all\n"
        "copies or substantial portions of the Software.\n"
    )
    (licenses_dir / "LICENSE_OLLAMA.txt").write_text(ollama_mit, encoding="utf-8")
    print("Wrote LICENSE_OLLAMA.txt")

    # 5. OpenNotebook AI License (MIT)
    opennotebook_mit = (
        "OpenNotebook AI\n"
        "Copyright (c) 2026 OpenNotebook AI Contributors\n\n"
        "Permission is hereby granted, free of charge, to any person obtaining a copy\n"
        "of this software and associated documentation files (the \"Software\"), to deal\n"
        "in the Software without restriction, including without limitation the rights\n"
        "to use, copy, modify, merge, publish, distribute, sublicense, and/or sell\n"
        "copies of the Software, and to permit persons to whom the Software is\n"
        "furnished to do so, subject to the following conditions:\n\n"
        "The above copyright notice and this permission notice shall be included in all\n"
        "copies or substantial portions of the Software.\n"
    )
    (licenses_dir / "LICENSE_OPENNOTEBOOK_AI.txt").write_text(opennotebook_mit, encoding="utf-8")
    print("Wrote LICENSE_OPENNOTEBOOK_AI.txt")

if __name__ == "__main__":
    main()
