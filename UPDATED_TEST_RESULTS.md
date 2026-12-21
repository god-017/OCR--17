# OpenNotebook AI — Updated Test Results

**Date**: 2026-11-23  
**Environment**: Windows 11, Python 3.11.9, SQLite 3 (WAL Mode), Node.js v24.11.1  
**Hardware Profile**: Intel i5-13450HX, 24GB RAM, NVIDIA RTX 3050 Laptop GPU (6GB VRAM)  
**Total Tests**: 18  
**Passed**: 18 (100%)  
**Failed**: 0  

---

## 📊 Test Suite Breakdown

### 1. SQLite Concurrency, WAL, and Session Management
| Test Name | File | Status | Description |
|---|---|---|---|
| `test_database_busy_timeout_and_wal_pragma` | `test_concurrency_and_ollama.py` | ✅ PASSED | Verifies PRAGMA journal_mode=WAL, PRAGMA busy_timeout=10000, PRAGMA foreign_keys=1 |
| `test_database_rollback_on_failed_commit` | `test_concurrency_and_ollama.py` | ✅ PASSED | Verifies transaction rollback restores session state on foreign key or schema violation |
| `test_session_cleanup` | `test_concurrency_and_ollama.py` | ✅ PASSED | Verifies request dependency provisions isolated sessions and guarantees session closure |
| `test_multiple_simultaneous_chat_requests` | `test_concurrency_and_ollama.py` | ✅ PASSED | Executes 6 concurrent threads sending simultaneous `/api/chat` requests with zero locks |
| `test_concurrent_document_indexing_and_chat` | `test_concurrency_and_ollama.py` | ✅ PASSED | Runs document indexing in parallel with concurrent chat queries without lock contention |

### 2. Local AI (Ollama) Integration & Offline State
| Test Name | File | Status | Description |
|---|---|---|---|
| `test_ollama_unavailable_state` | `test_concurrency_and_ollama.py` | ✅ PASSED | Verifies offline Ollama returns honest excerpts and Windows setup guide without crashing |
| `test_ollama_available_with_mocked_responses` | `test_concurrency_and_ollama.py` | ✅ PASSED | Verifies online Ollama synthesizes answer and accurately binds page citations |

### 3. OCR Engines & BYOK Baidu Integration
| Test Name | File | Status | Description |
|---|---|---|---|
| `test_credential_storage_and_masking` | `test_ocr.py` | ✅ PASSED | Verifies secure storage of API/Secret keys in Windows Credential Manager |
| `test_baidu_quota_tracking_and_safety_cutoff` | `test_ocr.py` | ✅ PASSED | Verifies local monthly tracking and safe automatic cutoff at 2,000 pages free limit |
| `test_mocked_baidu_api_workflow` | `test_ocr.py` | ✅ PASSED | Verifies official Baidu OAuth 2.0 token acquisition and JSON response parsing |
| `test_ocr_engine_router_fallback` | `test_ocr.py` | ✅ PASSED | Verifies automatic fallback to Local OCR when cloud quota limit is exceeded |

### 4. Document Processing & Ingestion
| Test Name | File | Status | Description |
|---|---|---|---|
| `test_page_preserving_chunking` | `test_documents.py` | ✅ PASSED | Verifies text chunks strictly respect page boundaries and preserve offsets |
| `test_sha256_calculation` | `test_documents.py` | ✅ PASSED | Verifies SHA-256 deduplication hash computation |

### 5. RAG Retrieval & End-to-End Pipeline
| Test Name | File | Status | Description |
|---|---|---|---|
| `test_hybrid_search_and_notebook_isolation` | `test_rag_retrieval.py` | ✅ PASSED | Verifies FTS5 + Vector Reciprocal Rank Fusion respects notebook isolation |
| `test_full_document_rag_citation_pipeline` | `test_e2e_workflow.py` | ✅ PASSED | Verifies full user flow: notebook create -> upload -> index -> chat -> citation |
| `test_health_check` | `test_api.py` | ✅ PASSED | Verifies system health and AppData storage path |
| `test_notebook_crud` | `test_api.py` | ✅ PASSED | Verifies notebook creation, retrieval, updates, and deletion |
| `test_ocr_settings_endpoint` | `test_api.py` | ✅ PASSED | Verifies OCR engine toggle and validation rules |

---

## 🚀 Pytest Execution Output
```
backend/tests/test_api.py::test_health_check PASSED                      [  5%]
backend/tests/test_api.py::test_notebook_crud PASSED                     [ 11%]
backend/tests/test_api.py::test_ocr_settings_endpoint PASSED             [ 16%]
backend/tests/test_concurrency_and_ollama.py::test_database_busy_timeout_and_wal_pragma PASSED [ 22%]
backend/tests/test_concurrency_and_ollama.py::test_database_rollback_on_failed_commit PASSED [ 27%]
backend/tests/test_concurrency_and_ollama.py::test_session_cleanup PASSED [ 33%]
backend/tests/test_concurrency_and_ollama.py::test_multiple_simultaneous_chat_requests PASSED [ 38%]
backend/tests/test_concurrency_and_ollama.py::test_concurrent_document_indexing_and_chat PASSED [ 44%]
backend/tests/test_concurrency_and_ollama.py::test_ollama_unavailable_state PASSED [ 50%]
backend/tests/test_concurrency_and_ollama.py::test_ollama_available_with_mocked_responses PASSED [ 55%]
backend/tests/test_documents.py::test_page_preserving_chunking PASSED    [ 61%]
backend/tests/test_documents.py::test_sha256_calculation PASSED          [ 66%]
backend/tests/test_e2e_workflow.py::test_full_document_rag_citation_pipeline PASSED [ 72%]
backend/tests/test_ocr.py::test_credential_storage_and_masking PASSED    [ 77%]
backend/tests/test_ocr.py::test_baidu_quota_tracking_and_safety_cutoff PASSED [ 83%]
backend/tests/test_ocr.py::test_mocked_baidu_api_workflow PASSED         [ 88%]
backend/tests/test_ocr.py::test_ocr_engine_router_fallback PASSED        [ 94%]
backend/tests/test_rag_retrieval.py::test_hybrid_search_and_notebook_isolation PASSED [100%]
======================= 18 passed, 1 warning in 33.72s ========================
```
