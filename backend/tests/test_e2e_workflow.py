"""End-to-End Workflow Integration Test."""
import pytest
import io
from fastapi.testclient import TestClient
from app.main import app
from app.database import get_db

@pytest.fixture(autouse=True)
def override_db(db_session):
    def _get_db():
        try:
            yield db_session
        finally:
            pass
    app.dependency_overrides[get_db] = _get_db
    yield
    app.dependency_overrides.clear()

client = TestClient(app)

@pytest.mark.asyncio
async def test_full_document_rag_citation_pipeline(db_session):
    """
    Test complete user flow:
    1. Create notebook
    2. Upload document
    3. Process document chunks and index
    4. Query RAG chat
    5. Verify accurate citations and page preview
    """
    # 1. Create Notebook
    res_nb = client.post("/api/notebooks", json={
        "name": "Cloud Security Guidelines",
        "description": "Enterprise cloud security reference"
    })
    assert res_nb.status_code == 201
    nb_id = res_nb.json()["id"]

    # 2. Upload Document
    doc_content = (
        "Cloud Security Standard 2026.\n"
        "Section 1: Zero Trust Architecture requires mandatory multi-factor authentication (MFA).\n"
        "Section 2: All database volumes must employ AES-256 encryption at rest.\n"
        "Section 3: Incident response drills must be conducted biannually."
    )
    file_bytes = io.BytesIO(doc_content.encode("utf-8"))
    files = [("files", ("Security_Standard.txt", file_bytes, "text/plain"))]
    data = {"notebook_id": nb_id, "ocr_engine": "local"}

    res_upload = client.post("/api/documents/upload", files=files, data=data)
    assert res_upload.status_code == 201
    docs = res_upload.json()
    assert len(docs) == 1
    doc_id = docs[0]["id"]
    assert docs[0]["filename"] == "Security_Standard.txt"

    # 3. Process document synchronously for test
    from app.services.document_processor import DocumentProcessor
    processor = DocumentProcessor(db_session)
    success = await processor.process_document(doc_id)
    assert success is True

    # Verify document details
    res_doc = client.get(f"/api/documents/{doc_id}")
    assert res_doc.status_code == 200
    doc_detail = res_doc.json()
    assert doc_detail["processing_status"] == "completed"
    assert len(doc_detail["pages"]) > 0

    # 4. Check Page Preview Endpoint
    res_page = client.get(f"/api/documents/{doc_id}/pages/1")
    assert res_page.status_code == 200
    page_data = res_page.json()
    assert page_data["page_number"] == 1
    assert "Zero Trust Architecture" in page_data["extracted_text"]

    # 5. Query Chat with Grounded RAG
    res_chat = client.post("/api/chat", json={
        "notebook_id": nb_id,
        "question": "What encryption standard is required for database volumes?"
    })
    assert res_chat.status_code == 200
    chat_data = res_chat.json()
    assert chat_data["grounded"] is True
    assert len(chat_data["citations"]) > 0

    # 6. Verify Citation Accuracy
    citation = chat_data["citations"][0]
    assert citation["document_id"] == doc_id
    assert citation["filename"] == "Security_Standard.txt"
    assert citation["page_number"] == 1
    assert "AES-256" in citation["snippet"]
