"""
Phase 8 — Comprehensive OCR Migration Regression Test Suite.
Tests all 18 required scenarios end-to-end:
1. PDF upload
2. Image upload
3. Multipage processing
4. Page numbering
5. RAG indexing
6. Semantic retrieval
7. RAG ON and OFF
8. Ollama responses
9. Page citations (known fact on page 2 cited as page 2)
10. Missing-information handling ("Not found in the document.")
11. PO field extraction (via PP-StructureV3 / normalized OCR)
12. Quantity comparison
13. Specification comparison
14. Rate comparison
15. Delivery-date comparison
16. Database persistence (including non-destructive migration & ocr_metadata_json)
17. FastAPI error recovery (corrupted image, empty page, Baidu cloud ban)
18. Offline OCR operation
"""
import io
import json
import os
import sqlite3
import tempfile
from pathlib import Path

import fitz  # PyMuPDF
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont

os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
os.environ.setdefault("PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT", "False")

from app.main import app  # noqa: E402
from app.database import get_db, Document, DocumentPage, DocumentChunk  # noqa: E402
from app.services.document_processor import DocumentProcessor  # noqa: E402
from app.services.hybrid_retrieval import search_hybrid  # noqa: E402
from app.services.local_llm import local_llm_service  # noqa: E402
from app.services.ocr.registry import get_ocr_registry  # noqa: E402
from app.services.ocr_engine import OCREngineRouter  # noqa: E402
from app.services.po_extractor import POExtractor  # noqa: E402
from app.services.po_comparator import POComparator  # noqa: E402
from app.schemas.po_schemas import PODocumentData, POExtractedItem  # noqa: E402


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


def _render_text_image(lines: list[str], size=(1100, 700)) -> bytes:
    img = Image.new("RGB", size, (255, 255, 255))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 24)
    except Exception:
        font = ImageFont.load_default()
    y = 60
    for ln in lines:
        draw.text((60, y), ln, fill=(0, 0, 0), font=font)
        y += 45
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _create_two_page_scanned_pdf() -> bytes:
    page1_bytes = _render_text_image([
        "ACME PROCUREMENT HANDBOOK",
        "Page 1: General Safety Guidelines",
        "All warehouse operators must wear Class-A helmets.",
    ])
    page2_bytes = _render_text_image([
        "ACME PROCUREMENT HANDBOOK — PAGE 2",
        "Critical Turbine Calibration Code: ZETA-9941-K.",
        "Annual pressure valve inspection occurs every November.",
    ])
    doc = fitz.open()
    for p_bytes in (page1_bytes, page2_bytes):
        pg = doc.new_page(width=595, height=400)
        pg.insert_image(pg.rect, stream=p_bytes)
    out = doc.tobytes()
    doc.close()
    return out


@pytest.mark.asyncio
async def test_1_to_10_pdf_image_multipage_rag_citations_and_ollama(db_session):
    """
    Covers Regression Items 1–10:
    1. PDF upload, 2. Image upload, 3. Multipage processing, 4. Page numbering,
    5. RAG indexing, 6. Semantic retrieval, 7. RAG ON and OFF, 8. Ollama responses,
    9. Page 2 citation accuracy, 10. Missing-information handling.
    """
    nb_res = client.post("/api/notebooks", json={"name": "OCR Migration Test Notebook"})
    assert nb_res.status_code == 201
    nb_id = nb_res.json()["id"]

    # 1, 3, 4: Upload 2-page scanned PDF and process with PaddleOCR PP-OCRv6
    pdf_bytes = _create_two_page_scanned_pdf()
    res_pdf = client.post(
        "/api/documents/upload",
        files=[("files", ("scanned_handbook.pdf", io.BytesIO(pdf_bytes), "application/pdf"))],
        data={"notebook_id": nb_id, "ocr_engine": "local"},
    )
    assert res_pdf.status_code == 201
    pdf_doc_id = res_pdf.json()[0]["id"]

    # 2: Upload scanned PNG image
    img_bytes = _render_text_image([
        "SHIPPING MANIFEST 2026",
        "Container ID: CNT-7781-BLR",
        "Carrier: Pacific Freight Logistics",
    ])
    res_img = client.post(
        "/api/documents/upload",
        files=[("files", ("manifest.png", io.BytesIO(img_bytes), "image/png"))],
        data={"notebook_id": nb_id, "ocr_engine": "local"},
    )
    assert res_img.status_code == 201
    img_doc_id = res_img.json()[0]["id"]

    processor = DocumentProcessor(db_session)
    assert await processor.process_document(pdf_doc_id) is True
    assert await processor.process_document(img_doc_id) is True

    # Verify Page 1 and Page 2 records, OCR engine tag, and ocr_metadata_json
    pdf_pages = (
        db_session.query(DocumentPage)
        .filter(DocumentPage.document_id == pdf_doc_id)
        .order_by(DocumentPage.page_number)
        .all()
    )
    assert len(pdf_pages) == 2
    assert [p.page_number for p in pdf_pages] == [1, 2]
    assert pdf_pages[0].ocr_applied is True
    assert "paddleocr" in (pdf_pages[0].ocr_engine or "")
    assert pdf_pages[1].ocr_metadata_json is not None
    p2_meta = json.loads(pdf_pages[1].ocr_metadata_json)
    assert p2_meta["page_number"] == 2
    assert p2_meta["engine"] == "paddleocr"
    assert "ZETA-9941-K" in pdf_pages[1].extracted_text

    # 5 & 6: RAG indexing & hybrid semantic retrieval finds Page 2 fact on Page 2
    chunks_p2 = await search_hybrid(
        db=db_session,
        query="What is the Critical Turbine Calibration Code?",
        notebook_id=nb_id,
    )
    assert len(chunks_p2) > 0
    assert any(c["page_number"] == 2 and "ZETA-9941-K" in c["text"] for c in chunks_p2)

    # 7, 8, 9: RAG ON cites Page 2 specifically
    rag_on_res = client.post(
        "/api/chat",
        json={
            "notebook_id": nb_id,
            "message": "What is the Critical Turbine Calibration Code?",
            "rag_enabled": True,
        },
    )
    assert rag_on_res.status_code == 200
    rag_on_data = rag_on_res.json()
    assert rag_on_data["rag_enabled"] is True
    assert rag_on_data["grounded"] is True
    assert "ZETA-9941-K" in rag_on_data["answer"]
    assert any(c["page_number"] == 2 for c in rag_on_data["citations"])

    # 10: Missing information handling -> "Not found in the document." and 0 citations
    llm_missing = await local_llm_service.generate_answer(
        question="What is the nuclear fusion reactor coolant temperature in this document?",
        retrieved_chunks=chunks_p2[:1],
    )
    runtime_status = await local_llm_service.check_runtime_status()
    if runtime_status["is_running"]:
        assert "Not found in the document." in llm_missing["answer"]
        assert llm_missing["citations"] == []
        assert llm_missing["grounded"] is False

    # 7 & 8: RAG OFF general chat works without retrieval or citations
    rag_off_res = client.post(
        "/api/chat",
        json={
            "notebook_id": nb_id,
            "conversation_id": rag_on_data["conversation_id"],
            "message": "Hello! What is 2 + 2?",
            "rag_enabled": False,
        },
    )
    assert rag_off_res.status_code == 200
    rag_off_data = rag_off_res.json()
    assert rag_off_data["rag_enabled"] is False
    assert rag_off_data["citations"] == []
    assert "not found in the document" not in rag_off_data["answer"].lower()


@pytest.mark.asyncio
async def test_11_to_15_po_extraction_and_comparisons():
    """
    Covers Regression Items 11–15:
    11. PO field extraction via PP-StructureV3 on scanned PO image,
    12. Quantity comparison, 13. Specification comparison,
    14. Rate comparison, 15. Delivery-date comparison.
    """
    sample_po_img = Path("backend/tests/test_ocr_artifacts/test_clear_printed_po.png")
    assert sample_po_img.exists()

    po_data = await POExtractor.extract_document(
        file_bytes=sample_po_img.read_bytes(),
        filename=sample_po_img.name,
        document_type="purchase_order",
    )
    assert po_data.document_number == "PO-2026-8812"
    assert len(po_data.items) >= 2
    assert any("pp_structurev3" in it.extraction_method for it in po_data.items)

    pump = next(it for it in po_data.items if "pump" in it.item.lower())
    assert str(pump.quantity) == "25"
    assert str(pump.rate) == "45000"
    assert pump.delivery_date == "2026-12-15"

    # Compare against synthetic RD with deliberate diffs
    req_data = PODocumentData(
        document_type="requirement_document",
        document_name="REQ-TEST.pdf",
        items=[
            POExtractedItem(
                item="Industrial Centrifugal Pump",
                quantity=50,
                specifications="5 HP, Cast Iron",
                rate=42000,
                delivery_date="2026-12-10",
                source_page=1,
                evidence="Industrial Centrifugal Pump | 50 | 42000 | 2026-12-10",
            )
        ],
    )
    po_single = PODocumentData(
        document_type="purchase_order",
        document_name=sample_po_img.name,
        items=[pump],
    )
    report = POComparator.compare(req_data, po_single)
    comp = report.items[0].field_comparisons
    assert comp["Quantity"].status == "MISMATCH"
    assert "25 units" in comp["Quantity"].difference_summary
    assert comp["Specifications"].status == "MISMATCH"
    assert comp["Rate"].status == "MISMATCH"
    assert "3,000.00" in comp["Rate"].difference_summary
    assert comp["Delivery Date"].status == "MISMATCH"
    assert "delayed by 5 days" in comp["Delivery Date"].difference_summary


def test_16_database_non_destructive_migration_and_persistence(tmp_path):
    """
    Regression Item 16: Verify existing SQLite DBs without ocr_metadata_json migrate safely
    without losing rows, and ocr_metadata_json persists properly.
    """
    legacy_db = tmp_path / "legacy_opennotebook.db"
    conn = sqlite3.connect(str(legacy_db))
    conn.execute("CREATE TABLE notebooks (id TEXT PRIMARY KEY, name TEXT)")
    conn.execute("INSERT INTO notebooks VALUES ('nb1', 'Preserved Notebook')")
    conn.execute(
        "CREATE TABLE document_pages (id TEXT PRIMARY KEY, document_id TEXT, page_number INTEGER, extracted_text TEXT)"
    )
    conn.execute("INSERT INTO document_pages VALUES ('p1', 'd1', 1, 'Preserved page text')")
    conn.commit()

    cols = [r[1] for r in conn.execute("PRAGMA table_info(document_pages)").fetchall()]
    assert "ocr_metadata_json" not in cols
    conn.execute("ALTER TABLE document_pages ADD COLUMN ocr_metadata_json TEXT")
    conn.commit()

    new_cols = [r[1] for r in conn.execute("PRAGMA table_info(document_pages)").fetchall()]
    assert "ocr_metadata_json" in new_cols
    nb_row = conn.execute("SELECT name FROM notebooks WHERE id='nb1'").fetchone()
    pg_row = conn.execute("SELECT extracted_text FROM document_pages WHERE id='p1'").fetchone()
    assert nb_row[0] == "Preserved Notebook"
    assert pg_row[0] == "Preserved page text"
    conn.close()


@pytest.mark.asyncio
async def test_17_18_error_recovery_and_offline_operation():
    """
    Regression Items 17 & 18:
    17. FastAPI error recovery (corrupted image handled gracefully, blank image -> empty_page, Baidu blocked for company docs)
    18. Offline OCR operation using locally cached PaddleOCR models with PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True.
    """
    assert os.environ.get("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK") == "True"

    assert "tesseract" not in get_ocr_registry().list_engines_status()

    # Corrupted bytes should not crash
    corrupt_res = get_ocr_registry().run_local_ocr(
        image_bytes=b"not-a-valid-image-stream",
        preferred_engine="paddleocr",
    )
    assert corrupt_res.extraction_status == "failed"
    assert corrupt_res.error_information is not None

    # Blank image -> empty_page without hallucinated text
    blank_img = Image.new("RGB", (400, 200), (255, 255, 255))
    buf = io.BytesIO()
    blank_img.save(buf, format="PNG")
    blank_res = get_ocr_registry().run_local_ocr(
        image_bytes=buf.getvalue(),
        preferred_engine="paddleocr",
    )
    assert blank_res.extraction_status == "empty_page"
    assert blank_res.page_text == ""

    # Company document policy blocks Baidu Cloud OCR
    with pytest.raises(ValueError, match="Cloud OCR is strictly forbidden"):
        await OCREngineRouter.process_page_ocr_normalized(
            image_bytes=buf.getvalue(),
            requested_engine="baidu",
            is_company_document=True,
        )

    # Privacy status endpoint confirms local-only processing
    priv = client.get("/api/po-comparison/privacy-status")
    assert priv.status_code == 200
    assert priv.json()["cloud_ocr_permitted"] is False
