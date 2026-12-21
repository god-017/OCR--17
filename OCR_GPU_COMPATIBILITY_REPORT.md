# OCR GPU Compatibility Audit Report

**Audit Date**: 2026-12-03  
**Workspace**: `D:\ocrllm`  
**Target Platform**: Windows 11 x64 Desktop Application (Tauri 2 + FastAPI + Ollama)

---

## 1. Audited Hardware & Software Environment

Verified directly from system queries (`nvidia-smi`, PowerShell CIM/WMI, `wsl`, `pip`) in `D:\ocrllm`:

| Component | Detected Value |
|---|---|
| Operating System | Microsoft Windows 11 x64 |
| CPU | 13th Gen Intel Core i5-13450HX (10 physical cores / 16 logical threads) |
| System RAM | 23.71 GB |
| Discrete GPU | NVIDIA GeForce RTX 3050 6GB Laptop GPU (`6144 MiB` total VRAM) |
| Integrated GPU | Intel UHD Graphics |
| NVIDIA Driver Version | `581.86` |
| CUDA Driver API (reported by `nvidia-smi`) | `13.0` |
| Local Windows CUDA Toolkit (`nvcc`) | Not installed (`C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA` absent) |
| WSL2 Distributions (`wsl -l -v`) | `Ubuntu` (WSL v2, Stopped), `docker-desktop` (WSL v2, Stopped) |
| Installed Paddle Packages | `paddleocr==3.7.0`, `paddlepaddle==3.3.1` (CPU build) |
| Ollama Local Models | `llama3.2:3b`, `all-minilm:latest` |

---

## 2. Ollama GPU VRAM Baseline Verification

Measured via `nvidia-smi --query-gpu=memory.used` during live Ollama model execution:

| GPU State | Observed VRAM Usage (`nvidia-smi`) | % of 6144 MiB VRAM |
|---|---:|---:|
| Idle (no Ollama models loaded) | `0 MiB` (`2.0 MiB` quiescent baseline) | ~0% |
| `llama3.2:3b` loaded (2.54s response) | `2541 MiB` | 41.4% |
| `llama3.2:3b` + `all-minilm:latest` loaded | `2672 MiB` – `2677 MiB` | 43.5% – 43.6% |

With both required local AI models (`llama3.2:3b` + `all-minilm:latest`) loaded and active KV cache overhead during chat/extraction, Ollama consumes roughly **2.67 GB** (and scales higher under longer prompts/contexts) of the **6 GB** RTX 3050 VRAM budget.

---

## 3. Windows `paddlepaddle-gpu` Wheel & Runtime Audit

1. **Package Availability**:
   - Official PaddlePaddle PyPI/CDN indexes expose `paddlepaddle-gpu==3.3.1` Windows x64 `cp311` wheels (`paddlepaddle_gpu-3.3.1-cp311-cp311-win_amd64.whl`, `579.4 MB`) under CUDA 12.6 (`cu126`) and CUDA 11.8 (`cu118`) indices (`https://www.paddlepaddle.org.cn/packages/stable/cu126/` and `cu118/`).
   - No incompatible CUDA or cuDNN runtime was force-installed into the workspace or host.
   - `pip --dry-run` download probe from `paddle-whl.cdn.bcebos.com` timed out at `238.6 / 579.4 MB`, highlighting significant offline/network fragility for an extra ~580 MB GPU wheel plus multi-gigabyte CUDA/cuDNN redistributables in a standalone Windows installer.

2. **6 GB VRAM Contention Risk**:
   - Loading both `PP-OCRv6` (`PP-OCRv6_medium_det`, `PP-OCRv6_medium_rec`) and `PP-StructureV3` (`PP-DocLayout_plus-L`, `PP-OCRv5_server_det`, `en_PP-OCRv5_mobile_rec`, `PP-LCNet_x1_0_table_cls`, `SLANeXt_wired`, `SLANet_plus`, `RT-DETR-L_wired_table_cell_det`, `RT-DETR-L_wireless_table_cell_det`) onto a 6 GB GPU alongside Ollama (`2677 MiB` already allocated + inference KV buffers) risks CUDA out-of-memory failures or evicting Ollama from GPU to CPU.
   - Missing host CUDA Toolkit / cuDNN libraries on end-user clean Windows 11 machines would also break the zero-prerequisite offline setup guarantee unless multi-GB CUDA DLLs were bundled.

3. **WSL2 / Linux Evaluation**:
   - WSL2 (`Ubuntu` v2) is available on this developer machine, and Linux CUDA environments work smoothly for headless server deployments with `>= 12 GB` VRAM.
   - However, OpenNotebook AI is a **native Windows 11 Tauri 2 desktop application** packaged for offline single-machine installation without requiring WSL2 or Docker Desktop on customer laptops. Requiring WSL2 would break the native desktop deployment model.

4. **CPU Execution Engines Tested**:
   - **OneDNN / MKL-DNN (`enable_mkldnn=True`)**: Tested with `FLAGS_enable_pir_api=0`; `paddlepaddle==3.3.1` still raises `NotImplementedError: (Unimplemented) ConvertPirAttribute2RuntimeAttribute not support [pir::ArrayAttribute<pir::DoubleAttribute>]` in `onednn_instruction.cc:118`. Therefore `enable_mkldnn=False` (and `PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT=False`) is required on `paddlepaddle==3.3.1`.
   - **ONNXRuntime backend (`engine="onnxruntime"`)**: Requires downloading external ONNX converted artifacts from HuggingFace (`PP-OCRv6_medium_det_onnx`), which stalled during download probe and was cleanly aborted to preserve offline reproducibility.

---

## 4. Final Architecture Decision

| Runtime Role | Execution Device | Rationale |
|---|---|---|
| **Ollama (`llama3.2:3b` + `all-minilm:latest`)** | **NVIDIA RTX 3050 6GB GPU** | Exclusive GPU access prevents VRAM OOM, keeps standalone LLM response at `~3.4s` and embeddings at `~0.34s`. |
| **PaddleOCR 3.7.0 (`PP-OCRv6` & `PP-StructureV3`)** | **CPU (`paddlepaddle==3.3.1`, `cpu_threads=12`, `enable_mkldnn=False`)** | Zero GPU VRAM interference (`0 MiB` added), avoids bundling multi-GB CUDA/cuDNN DLLs, no WSL2 dependency, and achieves reliable local execution via thread/batch/model tuning + smart routing. |
| **Tesseract 5.4.0** | **CPU** | Lightweight `~1.09s/page` warm fallback for failed/low-confidence pages (`< 0.70`). |
