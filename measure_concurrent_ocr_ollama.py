"""
Objective 4 — Measure Concurrent OCR + Ollama Performance & Resource Isolation.
Measures:
1. Standalone Ollama llama3.2:3b + all-minilm latency, CPU %, RAM, and GPU VRAM.
2. Concurrent PaddleOCR (PP-OCRv6) + Ollama inference.
3. Concurrent PP-StructureV3 + Ollama inference.
"""
import concurrent.futures
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import httpx
import psutil

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))
os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
os.environ.setdefault("PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT", "False")

from app.services.ocr.registry import get_ocr_registry  # noqa: E402


def get_vram_mb() -> float:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2,
        )
        vals = [float(x.strip()) for x in out.splitlines() if x.strip()]
        return max(vals) if vals else 0.0
    except Exception:
        return 0.0


def run_ollama_query(prompt: str = "Summarize: Industrial Pump 5HP, Qty 25, Rate 45000.") -> dict:
    t0 = time.perf_counter()
    r = httpx.post(
        "http://127.0.0.1:11434/api/generate",
        json={"model": "llama3.2:3b", "prompt": prompt, "stream": False, "options": {"temperature": 0.1}},
        timeout=60.0,
    )
    t_gen = (time.perf_counter() - t0) * 1000.0
    t1 = time.perf_counter()
    re = httpx.post(
        "http://127.0.0.1:11434/api/embed",
        json={"model": "all-minilm:latest", "input": prompt},
        timeout=30.0,
    )
    t_emb = (time.perf_counter() - t1) * 1000.0
    return {
        "llm_status": r.status_code,
        "llm_ms": round(t_gen, 1),
        "embed_status": re.status_code,
        "embed_ms": round(t_emb, 1),
    }


def main():
    proc = psutil.Process(os.getpid())
    reg = get_ocr_registry()
    reg.initialize_startup_pipelines(preload_structure=True)

    img_bytes = Path("backend/tests/benchmark_dataset/02_scanned_po.pdf").read_bytes()
    import fitz
    doc = fitz.open(stream=img_bytes, filetype="pdf")
    page_png = doc[0].get_pixmap(dpi=200).tobytes("png")
    doc.close()

    # Warm up OCR & Ollama once
    _ = run_ollama_query("Warmup reply OK.")
    _ = reg.run_local_ocr(page_png, preferred_engine="paddleocr")
    _ = reg.run_local_ocr(page_png, preferred_engine="pp_structurev3")

    # 1. Standalone Ollama baseline
    psutil.cpu_percent(interval=None)
    t0 = time.perf_counter()
    solo_ollama = run_ollama_query("List the key procurement fields: Item, Quantity, Rate, Delivery Date.")
    solo_cpu = psutil.cpu_percent(interval=None)
    solo_ram = round(proc.memory_info().rss / (1024 ** 2), 1)
    solo_vram = get_vram_mb()

    results = {
        "standalone_ollama": {
            **solo_ollama,
            "system_cpu_pct": solo_cpu,
            "process_ram_mb": solo_ram,
            "gpu_vram_mb": solo_vram,
        }
    }

    # 2 & 3: Concurrent OCR + Ollama
    for eng in ("paddleocr", "pp_structurev3"):
        psutil.cpu_percent(interval=None)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            f_ocr = pool.submit(
                reg.run_local_ocr,
                page_png,
                eng,
                "concurrent_test",
                1,
                True,
            )
            # Launch Ollama slightly after OCR begins heavy CPU inference
            time.sleep(0.5)
            f_llm = pool.submit(
                run_ollama_query,
                "Verify procurement item: Industrial Centrifugal Pump Qty 25 Rate 45000.",
            )
            llm_res = f_llm.result()
            ocr_res = f_ocr.result()

        conc_cpu = psutil.cpu_percent(interval=None)
        conc_ram = round(proc.memory_info().rss / (1024 ** 2), 1)
        conc_vram = get_vram_mb()

        results[f"concurrent_{eng}_plus_ollama"] = {
            **llm_res,
            "ocr_engine": ocr_res.engine,
            "ocr_status": ocr_res.extraction_status,
            "ocr_ms": ocr_res.processing_time_ms,
            "system_cpu_pct": conc_cpu,
            "process_ram_mb": conc_ram,
            "gpu_vram_mb": conc_vram,
        }

    out_path = Path("concurrent_resource_metrics.json")
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
