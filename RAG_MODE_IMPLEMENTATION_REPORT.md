# OpenNotebook AI — RAG Mode ON/OFF & General AI Chat Implementation Report

**Project Directory:** `D:\ocrllm`  
**Date:** November 23, 2026  
**Status:** **Completed & Verified (10/10 Tests Passed)**  
**Target Model:** `llama3.2:3b` (100% Local Inference via Ollama)  

---

## 1. Executive Summary

Previously, asking casual questions, greetings ("Hi", "Hello"), or general knowledge queries in OpenNotebook AI would trigger document retrieval against uploaded files, causing the model to respond with:
> *"I could not find any relevant information in your uploaded documents."*

This limitation has been eliminated by introducing a dual-mode conversational engine with an interactive **RAG Mode Toggle** directly in the UI and backend:

1. **RAG Mode ON — Document Mode (Default)**:
   - Executes hybrid document search (SQLite FTS5 full-text search + dense vector retrieval).
   - Generates answers strictly grounded in retrieved passages with clickable page-level citations (`[1]`, `[2]`).
   - If uploaded documents do not contain the answer, honestly returns that information was not found.
2. **RAG Mode OFF — General AI Chat**:
   - **Completely bypasses document retrieval** — zero SQLite FTS5 queries, zero vector search.
   - Does not require uploaded documents (works seamlessly with 0 documents or non-existent notebooks).
   - Routes multi-turn conversational context directly to local Ollama LLM (`llama3.2:3b`).
   - Supports natural greetings, explanations, coding, brainstorming, and general knowledge.
   - Returns empty citations (`citations: []`, `grounded: false`) and never returns the document-not-found error.

---

## 2. Architecture & Design

```
+--------------------------------------------------------------------------------------------------+
|                                    OpenNotebook AI Chat View                                     |
|                                                                                                  |
|   +------------------------------------------------------------------------------------------+   |
|   |  Toggle Pill: [ * Document Mode (RAG ON) ]  [ o General Chat (RAG OFF) ]                 |   |
|   +------------------------------------------------------------------------------------------+   |
+--------------------------------------------------------------------------------------------------+
                                                 |
                                                 v
                               POST /api/chat { "rag_enabled": true/false }
                                                 |
                +--------------------------------+--------------------------------+
                |                                                                 |
                v (rag_enabled = True)                                            v (rag_enabled = False)
    +-----------------------+                                         +-----------------------+
    |     RAG Pipeline      |                                         |   General AI Chat     |
    +-----------------------+                                         +-----------------------+
    | 1. SQLite FTS5 Search |                                         | 1. Load Chat History  |
    | 2. Vector Embedding   |                                         | 2. Bypass Retrieval   |
    | 3. Grounded Synthesis |                                         | 3. Direct Local Ollama|
    | 4. Page Citations     |                                         | 4. Zero Citations     |
    +-----------------------+                                         +-----------------------+
                |                                                                 |
                +--------------------------------+--------------------------------+
                                                 |
                                                 v
                                   Save Message & History to SQLite
```

---

## 3. Implementation Details

### A. Database Layer (`backend/app/database/`)
- **Non-Destructive Schema Upgrade (`session.py`)**:
  - In `init_db()`, an automated `PRAGMA table_info(conversations)` inspection checks if `rag_enabled` exists.
  - If missing, executes `ALTER TABLE conversations ADD COLUMN rag_enabled BOOLEAN DEFAULT 1 NOT NULL`.
  - Guarantees **zero data loss**: existing notebooks, documents, chunks, and SQLite databases remain 100% intact.
- **Model Attribute (`models.py`)**:
  - Added `rag_enabled = Column(Boolean, default=True, nullable=False)` to `Conversation`.

### B. Schemas (`backend/app/schemas/schemas.py`)
- `ChatRequest`: Supports `rag_enabled: bool = True`, accepting either `question: str` or `message: str`.
- `ChatResponse`: Returns `rag_enabled: bool`, `grounded: bool`, and `citations: List[CitationItem]`.
- `ConversationResponse`: Serializes `rag_enabled: bool` for conversation history listing and retrieval.
- `ConversationModeUpdate`: Defines schema for updating conversation mode dynamically.

### C. Local AI Service (`backend/app/services/local_llm.py`)
- Implemented `generate_general_chat(question, chat_history, model_name)`:
  - Connects to Ollama `/api/chat` with structured multi-turn message history (`system`, `user`, `assistant`).
  - Includes resilient fallback to `/api/generate` if `/api/chat` is not supported on older runtimes.
  - If Ollama is offline, returns an informative troubleshooting prompt guiding the user to start Ollama (`ollama serve`).

### D. Chat Route (`backend/app/routes/chat.py`)
- Evaluates `payload.rag_enabled`:
  - When `True`: Executes `search_hybrid(db, query, notebook_id)` and generates grounded answers with citation snippets.
  - When `False`: Fetches the last 10 turns of conversation history for multi-turn coherence and directly calls `generate_general_chat`.
- Added `PATCH /api/chat/conversations/{conversation_id}/mode` to update RAG mode per conversation.

### E. Frontend UI (`frontend/src/`)
- **Pill Switch Control (`ChatView.tsx`)**:
  - Positioned prominently above the floating chat input bar.
  - Segment 1: `[ Document Mode (RAG ON) ]` — Green pulsating indicator, answers grounded in documents.
  - Segment 2: `[ General Chat (RAG OFF) ]` — Purple pulsating indicator, direct AI chat without documents.
- **Dynamic Canvas & Placeholders**:
  - In General Chat mode, blank canvas suggestion cards suggest general questions ("Explain Artificial Intelligence", "Write a Python Program", "Brainstorm Creative Ideas").
  - Placeholder automatically adjusts: *"Ask anything (general knowledge, coding, brainstorming)..."*.
  - Right input badge indicates *"Direct AI"* instead of source count.
- **Message Badges**:
  - Assistant message headers indicate whether the response was generated in `Document Mode` or `General Chat`.
- **State Persistence (`App.tsx`)**:
  - Remembers selected RAG mode per conversation and syncs with the backend.
  - Dark Mode and Light Mode remain persistent across reloads.
  - Removed unwanted UI elements: `PLUS` pill badge, `G` profile avatar, and Gemini disclaimer.

---

## 4. Verification Test Results (10/10 Passed)

The automated test script (`test_rag_modes.py`) ran 10 real tests against the local backend and Ollama `llama3.2:3b`:

| # | Test Scenario | Expected Outcome | Actual Result | Status |
|---|---------------|------------------|---------------|--------|
| **1** | RAG OFF + `"Hi"` | General greeting, zero citations, no doc error | `"Hello! It's nice to meet you. How can I assist you today?..."` (Citations: 0) | **PASS** |
| **2** | RAG OFF + `"What is artificial intelligence?"` | In-depth AI explanation without document errors | 1,011 character explanation generated cleanly (Citations: 0) | **PASS** |
| **3** | RAG OFF + `"Write a clean Python function to calculate factorial"` | Python code block | Generates valid `def factorial(n):` implementation | **PASS** |
| **4** | RAG ON + `"What is machine learning according to the notes?"` | Grounded answer with citations | Answer synthesized with 6 citations referencing `AI_ML_Lab_Record_10_Programs.docx` | **PASS** |
| **5** | RAG ON + Martian space gelato question | Honest not-found notification | `"The provided documents do not contain information to answer this question."` | **PASS** |
| **6** | Switch ON -> OFF in same conversation | Immediate general chat functionality | Conversation ID preserved; answered with programming joke; zero citations | **PASS** |
| **7** | Switch OFF -> ON in same conversation | Immediate document retrieval | Same conversation; switched to document mode; retrieved 6 citations | **PASS** |
| **8** | Mode persistence in DB and Conversation object | Mode saved and retrievable via GET / PATCH | Verified `rag_enabled` stored in SQLite and synced via API | **PASS** |
| **9** | Conversation history preserved across mode switches | Multi-turn message history intact | All 6 turns (3 user, 3 assistant) preserved in database | **PASS** |
| **10** | Zero FTS5 / Vector Search when RAG is OFF | Bypasses retrieval on non-existent notebook | 3.65s direct inference without document lookup errors | **PASS** |

---

## 5. File Changes Summary

| File | Change Description |
|------|--------------------|
| `backend/app/schemas/schemas.py` | Added `rag_enabled` to `ChatRequest`, `ChatResponse`, `ConversationResponse`; added `ConversationModeUpdate`. |
| `backend/app/database/models.py` | Added `rag_enabled` column to `Conversation` model. |
| `backend/app/database/session.py` | Added non-destructive `ALTER TABLE` check in `init_db()`. |
| `backend/app/services/local_llm.py` | Added `generate_general_chat` with Ollama `/api/chat` multi-turn context support. |
| `backend/app/routes/chat.py` | Implemented mode-aware chat routing, history loading, and `PATCH` mode endpoint. |
| `frontend/src/types/index.ts` | Added `rag_enabled?: boolean` to `Conversation`. |
| `frontend/src/services/api.ts` | Added `rag_enabled` to `api.chat` and added `updateConversationMode`. |
| `frontend/src/components/ChatView.tsx` | Added RAG Mode ON/OFF toggle pill, dynamic cards, mode badges, and direct AI input state. |
| `frontend/src/App.tsx` | Bound `ragEnabled` state to conversations, updated message sender. |
| `run_desktop.py` | Added `--no-browser` flag to support background service mode without unwanted browser popups. |
| `dist_release/` | Rebuilt production frontend and updated Windows distribution package. |

---

## 6. Current Server Status

As requested (*"localhost panatha stop panu"*), the background development web server on port `8765` has been **stopped and closed**.

Whenever you want to start the desktop application:
- **Desktop Mode (Opens Native Shell / Browser)**:
  ```powershell
  Set-Location D:\ocrllm
  .\.venv\Scripts\python.exe run_desktop.py
  ```
- **Service Mode (Starts Server on Port 8765 Without Opening Browser Popups)**:
  ```powershell
  Set-Location D:\ocrllm
  .\.venv\Scripts\python.exe run_desktop.py --no-browser
  ```
