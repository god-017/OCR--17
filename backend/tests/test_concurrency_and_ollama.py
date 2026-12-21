"""
Tests for SQLite Concurrency, WAL mode, busy_timeout, rollback handling,
and Ollama runtime availability / offline state.
"""
import pytest
import asyncio
import threading
import sqlite3
import time
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from app.database import get_db, Notebook, Document, DocumentPage, DocumentChunk
from app.database.session import engine, safe_commit, execute_with_retry, SessionLocal
from app.services.local_llm import local_llm_service
from app.services.document_processor import DocumentProcessor

client = TestClient(app)

def test_database_busy_timeout_and_wal_pragma():
    """Verify that every new SQLite connection configures WAL mode and busy_timeout=10000."""
    with engine.connect() as conn:
        raw_conn = conn.connection
        cursor = raw_conn.cursor()

        # Check journal_mode (in WAL mode)
        cursor.execute("PRAGMA journal_mode;")
        journal_mode = cursor.fetchone()[0]
        assert journal_mode.upper() == "WAL"

        # Check busy_timeout (must be 10000 ms)
        cursor.execute("PRAGMA busy_timeout;")
        timeout_val = cursor.fetchone()[0]
        assert timeout_val == 10000

        # Check foreign_keys
        cursor.execute("PRAGMA foreign_keys;")
        fk_val = cursor.fetchone()[0]
        assert fk_val == 1

        cursor.close()

def test_database_rollback_on_failed_commit():
    """Verify that when a transaction violates a constraint or fails, rollback restores session."""
    session = SessionLocal()
    try:
        # Create notebook
        nb = Notebook(id="nb_rollback_test", name="Rollback Test")
        session.add(nb)
        safe_commit(session)

        # Intentionally cause an error by inserting an invalid document
        invalid_doc = Document(
            id="doc_rollback_invalid",
            notebook_id="non_existent_notebook_12345",  # Violates foreign key
            filename="invalid.pdf",
            file_type="pdf",
            file_size=10,
            sha256="hash123",
            storage_path="/tmp/invalid.pdf"
        )
        session.add(invalid_doc)

        with pytest.raises(Exception):
            safe_commit(session)

        # After rollback, session should be usable for valid operations
        session.rollback()
        nb_check = session.query(Notebook).filter(Notebook.id == "nb_rollback_test").first()
        assert nb_check is not None
        assert nb_check.name == "Rollback Test"

        # Clean up
        session.delete(nb_check)
        safe_commit(session)
    finally:
        session.close()

def test_session_cleanup():
    """Verify get_db provisions unique sessions and guarantees closing."""
    gen1 = get_db()
    s1 = next(gen1)
    gen2 = get_db()
    s2 = next(gen2)

    assert s1 is not s2

    # Close sessions
    try:
        next(gen1)
    except StopIteration:
        pass
    try:
        next(gen2)
    except StopIteration:
        pass

    assert s1.is_active is False or s1.get_transaction() is None
    assert s2.is_active is False or s2.get_transaction() is None

def test_multiple_simultaneous_chat_requests(db_session):
    """Verify that concurrent chat requests execute without SQLite 'database is locked' errors."""
    # Create notebook and a sample document with chunk
    nb = Notebook(id="nb_concurrent", name="Concurrency Notebook")
    doc = Document(
        id="doc_concurrent",
        notebook_id="nb_concurrent",
        filename="Concurrency_Guide.pdf",
        file_type="pdf",
        file_size=2048,
        sha256="sha_concurrent_123",
        storage_path="/tmp/guide.pdf",
        page_count=1,
        processing_status="completed"
    )
    chunk = DocumentChunk(
        id="chunk_conc_1",
        document_id="doc_concurrent",
        page_number=1,
        chunk_index=0,
        extracted_text="High concurrency SQLite architectures rely on WAL mode and short transactions.",
        source_filename="Concurrency_Guide.pdf"
    )
    db_session.add_all([nb, doc, chunk])
    db_session.commit()

    # Index chunk in FTS5
    db_session.execute(
        text("INSERT INTO chunks_fts (chunk_id, document_id, page_number, source_filename, extracted_text) VALUES (:c, :d, :p, :f, :t)"),
        {"c": chunk.id, "d": doc.id, "p": 1, "f": doc.filename, "t": chunk.extracted_text}
    )
    db_session.commit()

    results = []
    errors = []

    def make_chat_call(req_id: int):
        thread_client = TestClient(app)
        try:
            res = thread_client.post("/api/chat", json={
                "notebook_id": "nb_concurrent",
                "question": f"What does request {req_id} say about concurrency?"
            })
            if res.status_code == 200:
                results.append(res.json())
            else:
                errors.append(f"Request {req_id} failed with {res.status_code}: {res.text}")
        except Exception as e:
            errors.append(f"Request {req_id} exception: {str(e)}")

    # Launch 6 concurrent threads hitting /api/chat simultaneously
    threads = [threading.Thread(target=make_chat_call, args=(i,)) for i in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=15.0)

    assert len(errors) == 0, f"Concurrent chat errors: {errors}"
    assert len(results) == 6

@pytest.mark.asyncio
async def test_concurrent_document_indexing_and_chat(db_session, tmp_path):
    """
    Verify that background document indexing running concurrently with chat queries
    does not cause SQLite database lock errors.
    """
    nb = Notebook(id="nb_indexing_chat", name="Indexing + Chat Test")
    db_session.add(nb)
    db_session.commit()

    # Create dummy text file
    sample_file = tmp_path / "sample_doc.txt"
    sample_file.write_text("Parallel document processing and concurrent RAG queries in SQLite.", encoding="utf-8")

    doc = Document(
        id="doc_indexing_test",
        notebook_id="nb_indexing_chat",
        filename="sample_doc.txt",
        file_type="txt",
        file_size=sample_file.stat().st_size,
        sha256="dummy_hash_idx",
        storage_path=str(sample_file),
        page_count=0,
        processing_status="pending"
    )
    db_session.add(doc)
    db_session.commit()

    # Run indexing and chat concurrently using asyncio.gather
    async def run_indexing():
        sess = SessionLocal()
        try:
            proc = DocumentProcessor(sess)
            return await proc.process_document(doc.id)
        finally:
            sess.close()

    async def run_chat():
        # Short sleep to ensure indexing has started
        await asyncio.sleep(0.01)
        res = client.post("/api/chat", json={
            "notebook_id": "nb_indexing_chat",
            "question": "Can I query while documents are indexing?"
        })
        return res.status_code

    idx_res, chat_code = await asyncio.gather(run_indexing(), run_chat())

    assert idx_res is True
    assert chat_code == 200

@pytest.mark.asyncio
async def test_ollama_unavailable_state():
    """Verify that when Ollama is offline, it returns honest excerpts without crashing or fabricating."""
    # Force offline check by using invalid port
    service = local_llm_service
    with patch.object(service, "base_url", "http://127.0.0.1:9999"):
        status = await service.check_runtime_status(force_refresh=True)
        assert status["is_running"] is False
        assert "Cannot connect to Ollama" in status["error"]

        # Call generate_answer with retrieved chunks
        chunks = [{
            "citation_index": 1,
            "document_id": "doc_off_1",
            "filename": "Offline_Doc.pdf",
            "page_number": 4,
            "text": "Data must remain private and encrypted on user devices."
        }]

        ans_data = await service.generate_answer(
            question="What is the privacy policy?",
            retrieved_chunks=chunks,
            model_name="llama3.2:3b"
        )

        assert ans_data["grounded"] is True
        assert len(ans_data["citations"]) == 1
        assert ans_data["citations"][0]["page_number"] == 4
        # Must clearly state that Ollama is offline
        assert "Ollama) is Offline" in ans_data["answer"]
        # Must include the real document excerpt
        assert "Offline_Doc.pdf" in ans_data["answer"]
        assert "Data must remain private" in ans_data["answer"]
        # Must include Windows setup instructions
        assert "ollama.com/download/windows" in ans_data["answer"]

@pytest.mark.asyncio
async def test_ollama_available_with_mocked_responses():
    """Verify that when Ollama is active, it generates AI answer with accurate citations."""
    service = local_llm_service

    # Mock Ollama status response
    mock_status = {"is_running": True, "version": "0.3.12", "error": None}
    # Mock Ollama generate API response
    mock_gen_resp = MagicMock()
    mock_gen_resp.status_code = 200
    mock_gen_resp.json.return_value = {
        "response": "Based on [1], data encryption is strictly enforced."
    }

    chunks = [{
        "citation_index": 1,
        "document_id": "doc_on_1",
        "filename": "Online_Doc.pdf",
        "page_number": 2,
        "text": "Encryption of customer records is mandatory."
    }]

    with patch.object(service, "check_runtime_status", return_value=mock_status):
        with patch("httpx.AsyncClient.post", return_value=mock_gen_resp):
            ans_data = await service.generate_answer(
                question="What is mandatory?",
                retrieved_chunks=chunks,
                model_name="llama3.2:3b"
            )

            assert ans_data["grounded"] is True
            assert "data encryption is strictly enforced" in ans_data["answer"]
            assert len(ans_data["citations"]) == 1
            assert ans_data["citations"][0]["filename"] == "Online_Doc.pdf"
            assert ans_data["citations"][0]["page_number"] == 2
