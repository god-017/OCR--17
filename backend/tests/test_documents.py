"""Tests for Document Processing and Page-Preserving Chunking."""
import pytest
from pathlib import Path
from app.services.document_processor import chunk_text_by_page, calculate_sha256

def test_page_preserving_chunking():
    """Verify that text chunks strictly stay within page boundaries and preserve offsets."""
    page_text = (
        "This is paragraph one of page twelve. It discusses security architecture in detail. "
        "Every endpoint must enforce TLS 1.3 and require authentication headers. "
        "Paragraph two continues with encryption at rest specifications for customer records."
    )
    
    chunks = chunk_text_by_page(
        page_text=page_text,
        page_number=12,
        doc_id="doc_abc",
        source_filename="Security_Architecture.pdf",
        target_chunk_size=100,
        overlap=20
    )

    assert len(chunks) > 1
    for c in chunks:
        # Crucial requirement: page_number MUST be preserved in every chunk!
        assert c["page_number"] == 12
        assert c["source_filename"] == "Security_Architecture.pdf"
        assert c["document_id"] == "doc_abc"
        assert c["char_start"] < c["char_end"]
        assert len(c["extracted_text"]) > 0

def test_sha256_calculation(tmp_path):
    """Test file SHA-256 hash deduplication calculation."""
    test_file = tmp_path / "test.txt"
    test_file.write_text("OpenNotebook AI Deduplication Test Content", encoding="utf-8")

    h1 = calculate_sha256(test_file)
    h2 = calculate_sha256(test_file)
    assert h1 == h2
    assert len(h1) == 64
