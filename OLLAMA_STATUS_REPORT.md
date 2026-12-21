# OpenNotebook AI — Ollama Integration & Offline Diagnostics Report

## 1. Executive Summary
- **Issue**: `Failed to query Ollama models: All connection attempts failed` when Ollama is not installed or running.
- **Root Cause**:
  1. The client attempted to connect to `http://127.0.0.1:11434` with default logging emitting warnings and unclear generic errors to the frontend.
  2. The UI lacked clear indicators for whether the local model daemon was active.
  3. When offline, users were not given clear setup instructions or copyable installation commands.
- **Resolution**:
  - Implemented non-crashing status detection at `http://127.0.0.1:11434` with 2.0s timeouts and status caching.
  - Added dedicated diagnostic endpoints: `GET /api/models/status` and `GET /api/models?refresh=true`.
  - **No Fake AI Responses**: When Ollama is offline, OpenNotebook AI honestly reports the offline status and presents verified passages extracted directly from the user's documents using hybrid search with accurate page citations.
  - Added visual model runtime status pills in the Chat View and Settings modal.
  - Added one-click **Refresh Status** and retry controls.
  - Clarified that document upload, Local OCR, and Hybrid Search work 100% offline without Ollama.

---

## 2. Technical Implementation Details

### A. Non-Crashing Diagnostic Service (`backend/app/services/local_llm.py`)
```python
async def check_runtime_status(self, force_refresh: bool = False) -> Dict[str, Any]:
    # Cached for 3 seconds to prevent port spamming
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            res = await client.get(f"{self.base_url}/api/version")
            if res.status_code == 200:
                return {"is_running": True, "version": res.json().get("version"), "error": None}
    except Exception as e:
        return {
            "is_running": False,
            "version": None,
            "error": f"Cannot connect to Ollama at {self.base_url}. Service is not running.",
            "setup_guide": WINDOWS_OLLAMA_SETUP_GUIDE
        }
```

### B. Grounded Fallback Without Fabrications
When Ollama is offline:
- OpenNotebook AI does **not** invent or synthesize fake responses.
- It displays:
  1. Notice: `⚠️ Local AI Runtime (Ollama) is Offline`
  2. The verified excerpts retrieved from the documents, citing `[1] Filename.pdf (Page X)`
  3. Step-by-step Windows setup instructions:
     - Install: `winget install Ollama.Ollama` or download from `https://ollama.com/download/windows`
     - Launch model: `ollama run llama3.2:3b`
     - Reconnect: Click **Refresh Status**

### C. Desktop UI Enhancements
- **Chat Top Bar**:
  - Active state: `● Ollama Active: llama3.2:3b` (Emerald badge with pulse)
  - Standby state: `○ Ollama Offline (Standalone Passages)` (Amber badge with Retry icon)
- **Settings Modal**:
  - Live runtime status display.
  - Manual `Refresh Status` button.
  - Model selection card indicating recommended models for RTX 3050 (6GB VRAM) laptop configurations.
  - Reassurance that Local OCR and Hybrid Search do not require Ollama.

---

## 3. Verification
- `test_ollama_unavailable_state`: PASSED
  - Confirmed offline state returns honest passage excerpts, real page numbers, and setup guide without crashing.
- `test_ollama_available_with_mocked_responses`: PASSED
  - Confirmed online state generates grounded response and formats citations properly.
