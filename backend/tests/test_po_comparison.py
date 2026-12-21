"""
Unit & Integration Tests for Purchase Order Comparison Module.
"""
import pytest
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_po_privacy_status_endpoint():
    res = client.get("/api/po-comparison/privacy-status")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "LOCAL_PROCESSING_ACTIVE"
    assert "LOCAL PROCESSING" in data["notice"]
    assert data["cloud_ocr_permitted"] is False
    assert data["external_network_calls"] is False

def test_po_comparison_end_to_end(tmp_path):
    root = Path(r"D:\ocrllm")
    req_file = root / "DEMO_REQUIREMENT_DOCUMENT.pdf"
    po_file = root / "DEMO_PURCHASE_ORDER.pdf"

    assert req_file.exists(), "Demo requirement document missing"
    assert po_file.exists(), "Demo purchase order missing"

    with open(req_file, "rb") as rf, open(po_file, "rb") as pf:
        files = {
            "requirement_file": ("DEMO_REQUIREMENT_DOCUMENT.pdf", rf, "application/pdf"),
            "po_file": ("DEMO_PURCHASE_ORDER.pdf", pf, "application/pdf")
        }
        res = client.post("/api/po-comparison/compare-files", files=files)

    assert res.status_code == 200
    report = res.json()

    assert report["overall_status"] == "MISMATCH"
    assert report["total_mismatched"] > 0
    assert report["total_missing_in_po"] >= 1
    assert report["total_extra_in_po"] >= 1
    assert "AUTOMATED COMPARISON" in report["disclaimer"]

    # Test PDF, CSV, and JSON Export endpoints
    cid = report["comparison_id"]
    res_pdf = client.get(f"/api/po-comparison/reports/{cid}/export/pdf")
    assert res_pdf.status_code == 200
    assert res_pdf.headers["content-type"] == "application/pdf"
    assert len(res_pdf.content) > 1000

    res_csv = client.get(f"/api/po-comparison/reports/{cid}/export/csv")
    assert res_csv.status_code == 200
    assert "text/csv" in res_csv.headers["content-type"]
    assert "Centrifugal Pump" in res_csv.text

    res_json = client.get(f"/api/po-comparison/reports/{cid}/export/json")
    assert res_json.status_code == 200
    assert "application/json" in res_json.headers["content-type"]
    assert res_json.json()["comparison_id"] == cid

    # Test PO Comparison Chat endpoint (grounded on cached comparison_id + empty guard)
    res_bad = client.post("/api/po-comparison/chat", json={"message": "   "})
    assert res_bad.status_code == 400

    res_chat = client.post("/api/po-comparison/chat", json={
        "message": "Summarize the mismatches in this comparison.",
        "comparison_id": cid,
    })
    assert res_chat.status_code == 200
    chat_data = res_chat.json()
    assert chat_data["grounded_in_report"] is True
    assert chat_data["comparison_id"] == cid
    assert len(chat_data["answer"].strip()) > 0

    res_general = client.post("/api/po-comparison/chat", json={
        "message": "What fields do you compare between RD and PO?",
    })
    assert res_general.status_code == 200
    assert res_general.json()["grounded_in_report"] is False
    assert len(res_general.json()["answer"].strip()) > 0
