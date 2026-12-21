"""Tests for Hybrid Search (FTS5 + Vector Reciprocal Rank Fusion)."""
import pytest
from sqlalchemy import text
from app.database.models import Document, DocumentChunk
from app.services.embeddings import deterministic_local_embedding
from app.services.hybrid_retrieval import search_hybrid
import json

@pytest.mark.asyncio
async def test_hybrid_search_and_notebook_isolation(db_session):
    """Test that hybrid search retrieves relevant chunks and respects notebook isolation."""
    from app.database.models import Notebook

    # 1. Create notebooks first (foreign key requirement)
    nb1 = Notebook(id="notebook_alpha", name="Alpha Project")
    nb2 = Notebook(id="notebook_beta", name="Beta Project")
    db_session.add_all([nb1, nb2])
    db_session.commit()

    # 2. Create two documents in two different notebooks
    doc_nb1 = Document(
        id="doc_nb1",
        notebook_id="notebook_alpha",
        filename="Alpha_Plan.pdf",
        file_type="pdf",
        file_size=1024,
        sha256="hash1",
        storage_path="/tmp/doc1.pdf",
        page_count=2,
        processing_status="completed"
    )
    doc_nb2 = Document(
        id="doc_nb2",
        notebook_id="notebook_beta",
        filename="Beta_Plan.pdf",
        file_type="pdf",
        file_size=1024,
        sha256="hash2",
        storage_path="/tmp/doc2.pdf",
        page_count=2,
        processing_status="completed"
    )
    db_session.add_all([doc_nb1, doc_nb2])
    db_session.commit()

    # 2. Add chunks
    t1 = "Alpha project requires quantum encryption protocols."
    vec1 = deterministic_local_embedding(t1)
    chunk1 = DocumentChunk(
        id="chunk_1",
        document_id="doc_nb1",
        page_number=3,
        chunk_index=0,
        extracted_text=t1,
        source_filename="Alpha_Plan.pdf",
        embedding_json=json.dumps(vec1)
    )

    t2 = "Beta project focuses on solar energy distribution grids."
    vec2 = deterministic_local_embedding(t2)
    chunk2 = DocumentChunk(
        id="chunk_2",
        document_id="doc_nb2",
        page_number=7,
        chunk_index=0,
        extracted_text=t2,
        source_filename="Beta_Plan.pdf",
        embedding_json=json.dumps(vec2)
    )
    db_session.add_all([chunk1, chunk2])
    db_session.commit()

    # Index in FTS5
    db_session.execute(
        text("""
            INSERT INTO chunks_fts (chunk_id, document_id, page_number, source_filename, extracted_text)
            VALUES (:cid, :did, :pnum, :fname, :text)
        """),
        {"cid": chunk1.id, "did": chunk1.document_id, "pnum": chunk1.page_number, "fname": chunk1.source_filename, "text": chunk1.extracted_text}
    )
    db_session.execute(
        text("""
            INSERT INTO chunks_fts (chunk_id, document_id, page_number, source_filename, extracted_text)
            VALUES (:cid, :did, :pnum, :fname, :text)
        """),
        {"cid": chunk2.id, "did": chunk2.document_id, "pnum": chunk2.page_number, "fname": chunk2.source_filename, "text": chunk2.extracted_text}
    )
    db_session.commit()

    # 3. Query within notebook_alpha: should ONLY return Alpha_Plan.pdf Chunk
    results = await search_hybrid(
        db=db_session,
        query="quantum encryption",
        notebook_id="notebook_alpha"
    )

    assert len(results) > 0
    assert results[0]["filename"] == "Alpha_Plan.pdf"
    assert results[0]["page_number"] == 3

    # Check isolation: Beta document must NOT be in notebook_alpha results
    found_beta = any(r["filename"] == "Beta_Plan.pdf" for r in results)
    assert not found_beta
