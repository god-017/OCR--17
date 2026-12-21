"""
Mandatory Regression Tests for Document Understanding, Structure-Aware Segmentation,
Semantic Relationship Discovery, and Adaptive PO vs Offer Comparison (Kirloskar Pair + Edge Cases).
"""
import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.doc_understanding import classify_document
from app.services.po_extractor import POExtractor
from app.services.po_comparator import POComparator
from app.services.po_exporter import POExporter

OFFER_PATH = Path(r"D:\ghost\Kirloskar final Offer Document M 150 A.pdf")
PO_PATH = Path(r"D:\ghost\Kirloskar PO Document.pdf")

client = TestClient(app)


@pytest.mark.asyncio
async def test_kirloskar_all_14_mandatory_criteria():
    assert OFFER_PATH.exists(), f"Missing regression fixture: {OFFER_PATH}"
    assert PO_PATH.exists(), f"Missing regression fixture: {PO_PATH}"

    offer_bytes = OFFER_PATH.read_bytes()
    po_bytes = PO_PATH.read_bytes()

    # Upload Offer in RD slot and PO in PO slot via API end-to-end
    files = {
        "requirement_file": (OFFER_PATH.name, offer_bytes, "application/pdf"),
        "po_file": (PO_PATH.name, po_bytes, "application/pdf"),
    }
    res = client.post("/api/po-comparison/compare-files", files=files)
    assert res.status_code == 200, res.text
    report = res.json()

    # 1. Final Offer classified as Vendor Quotation / Final Offer (even though uploaded in RD slot)
    d1_cls = report["doc1_classification"]
    assert d1_cls["detected_type"] == "Vendor Quotation / Final Offer"
    assert d1_cls["upload_label"] == "Requirement / Reference Upload Slot"
    assert d1_cls["confidence"] >= 0.85
    assert d1_cls["requires_confirmation"] is False

    # 2. PO classified as Purchase Order
    d2_cls = report["doc2_classification"]
    assert d2_cls["detected_type"] == "Purchase Order"
    assert d2_cls["confidence"] >= 0.85

    # Inspect extracted structured objects too
    d1_data = report["requirement_data"]
    d2_data = report["po_data"]

    # 3. Equipment descriptions extracted cleanly as Technical Scope (10 Offer items, 1 consolidated PO item)
    assert len(d1_data["items"]) == 10
    assert any("SMART POUR 2000KG" in it["item"] for it in d1_data["items"])
    assert len(d2_data["items"]) == 1
    assert "SMART POURING SYSTEM OF CAPACITY 2000KG" in d2_data["items"][0]["item"]

    # 4. Warranty exclusions classified as WARRANTY_TERMS (never equipment items)
    warranty_segs = [s for s in d1_data["segments"] if s["category"] == "WARRANTY_TERMS"]
    assert len(warranty_segs) >= 2
    assert any("rubber seals" in s["text"].lower() for s in warranty_segs)
    assert not any("rubber seals" in it["item"].lower() for it in d1_data["items"])

    # 5 & 9. Legal clauses & PO Annexures classified as Contractual Conditions, NOT Extra PO equipment
    assert report["total_extra_in_po"] == 0
    assert not any("whistle blower" in it["matched_item_name"].lower() or "bribery" in it["matched_item_name"].lower() for it in report["items"])
    po_contract_segs = [s for s in d2_data["segments"] if s["category"] == "CONTRACTUAL_CLAUSES"]
    assert len(po_contract_segs) >= 5

    # 6 & 7. Clause numbers & 120-day Force Majeure NEVER interpreted as Quantity
    all_extracted_qtys = [str(it["quantity"]) for it in (d1_data["items"] + d2_data["items"])]
    assert "120" not in all_extracted_qtys
    assert "17" not in all_extracted_qtys
    assert "21" not in all_extracted_qtys
    assert not any("120" in it["item"] or "steel work embedded" in it["item"].lower() for it in d1_data["items"])
    fm_segs = [s for s in d1_data["segments"] if "120" in s["text"] and "days" in s["text"].lower()]
    assert fm_segs and fm_segs[0]["category"] == "CONTRACTUAL_CLAUSES"
    assert fm_segs[0]["structured_fields"].get("contractual_duration_days") == 120

    # 8. Continuous paragraphs stitched across page boundaries (Offer Inspection P.4 -> P.5)
    stitched = [s for s in d1_data["segments"] if s.get("end_page") is not None]
    assert any(s["source_page"] == 4 and s["end_page"] == 5 and "not carried out within 8 days" in s["text"] for s in stitched)

    findings = report["findings"]
    by_aspect = {f["aspect"]: f for f in findings}

    # 10. Payment percentages compared accurately
    assert "Payment Terms & Milestones" in by_aspect
    assert by_aspect["Payment Terms & Milestones"]["status"] == "MISMATCH"
    assert "30" in str(d1_data["commercial_facts"].get("payment_percentages"))
    assert "20" in str(d2_data["commercial_facts"].get("payment_percentages"))

    # 11. Delivery & Warranty compared in their own categories (not squeezed into Equipment rows)
    assert by_aspect["Delivery Basis / Incoterms"]["category"] == "Delivery & Transportation"
    assert by_aspect["Delivery Basis / Incoterms"]["status"] == "MISMATCH"
    assert by_aspect["Warranty Period & Commencement"]["category"] == "Warranty"
    assert by_aspect["Warranty Period & Commencement"]["status"] == "MATCH"
    assert by_aspect["Dispute Resolution & Legal Jurisdiction"]["category"] == "Contractual Conditions"
    assert by_aspect["Dispute Resolution & Legal Jurisdiction"]["status"] == "MISMATCH"

    # 12. Missing prices marked NOT_SPECIFIED, never invented
    assert by_aspect["Unit Prices & Total Order Value"]["status"] == "NOT_SPECIFIED"
    assert d2_data["total_amount"] == "Not found"

    # 13. Traceable source evidence & pages on substantive findings
    for f in findings:
        assert f["status"] in {"MATCH", "MISMATCH", "MISSING", "EXTRA", "RELATED", "NOT_COMPARABLE", "NEEDS_REVIEW", "NOT_SPECIFIED"}
        assert f["comparison_explanation"]
        if f["status"] in ("MISMATCH", "MATCH"):
            assert f["req_page"] is not None or f["po_page"] is not None

    # 14. PDF, CSV, and JSON exports consistent
    cid = report["comparison_id"]
    pdf_res = client.get(f"/api/po-comparison/reports/{cid}/export/pdf")
    csv_res = client.get(f"/api/po-comparison/reports/{cid}/export/csv")
    json_res = client.get(f"/api/po-comparison/reports/{cid}/export/json")

    assert pdf_res.status_code == 200 and len(pdf_res.content) > 5000
    assert csv_res.status_code == 200
    assert json_res.status_code == 200

    exported_json = json.loads(json_res.text)
    assert exported_json["comparison_id"] == cid
    assert exported_json["overall_status"] == report["overall_status"]
    assert len(exported_json["findings"]) == len(findings)
    assert "Vendor Quotation / Final Offer" in csv_res.text
    assert "SECTION 1 — TECHNICAL AND ITEM COMPARISON" in csv_res.text
    assert "SECTION 2 — IMPORTANT COMMERCIAL DIFFERENCES" in csv_res.text
    assert "SECTION 3 — ADDITIONAL CONTRACTUAL DIFFERENCES" in csv_res.text
    assert "SECTION 4 — INFORMATION THAT CANNOT YET BE VERIFIED" in csv_res.text
    assert "SECTION 5 — OVERALL INITIAL STATUS" in csv_res.text

    # 15. Verify 5-section HumanComparisonReport (`structured_report`) in API payload & JSON export
    sr = report.get("structured_report")
    assert sr is not None
    assert exported_json["structured_report"] is not None
    assert sr["document_a"]["page_count"] == 9
    assert sr["document_b"]["page_count"] == 3
    assert len(sr["technical_comparison"]) >= 8
    assert len(sr["commercial_differences"]) >= 8
    assert len(sr["contractual_differences"]) >= 4
    assert any("LOI" in u["topic"].upper() for u in sr["unverified_information"])
    assert any(r["comparison_field"] == "Unit Prices & Total Order Value" and r["status"] == "NOT_SPECIFIED" for r in sr["commercial_differences"])
    assert sr["overall_initial_status"]["technical_scope_assessment"]
    assert sr["overall_initial_status"]["commercial_terms_assessment"]
    assert sr["overall_initial_status"]["pending_verification_assessment"]
    assert sr["overall_initial_status"]["overall_conclusion"]


@pytest.mark.asyncio
async def test_non_kirloskar_demo_pair_five_section_report():
    """Verify general engine on the Demo Procurement pair with zero Kirloskar hardcoding."""
    demo_req = Path(r"D:\ocrllm\DEMO_REQUIREMENT_DOCUMENT.pdf")
    demo_po = Path(r"D:\ocrllm\DEMO_PURCHASE_ORDER.pdf")
    if not (demo_req.exists() and demo_po.exists()):
        pytest.skip("Demo PDFs not present in workspace")

    res = client.post(
        "/api/po-comparison/compare-files",
        files={
            "requirement_file": (demo_req.name, demo_req.read_bytes(), "application/pdf"),
            "po_file": (demo_po.name, demo_po.read_bytes(), "application/pdf"),
        },
    )
    assert res.status_code == 200, res.text
    report = res.json()
    sr = report["structured_report"]
    assert sr is not None
    assert len(sr["technical_comparison"]) >= 1
    assert sr["overall_initial_status"]["overall_conclusion"]
    dumped = json.dumps(sr).lower()
    assert "kirloskar" not in dumped
    assert "smart pour" not in dumped
    assert "ssec" not in dumped


@pytest.mark.asyncio
async def test_non_kirloskar_it_server_usd_cif_pair():
    """Verify general engine on a completely unrelated USD IT hardware quotation vs PO pair."""
    import fitz

    def make_pdf(pages_text):
        doc = fitz.open()
        for txt in pages_text:
            p = doc.new_page(width=595, height=842)
            p.insert_textbox(fitz.Rect(36, 36, 559, 806), txt, fontsize=10, fontname="helv")
        data = doc.tobytes()
        doc.close()
        return data

    quote_pdf = make_pdf([
        (
            "VENDOR QUOTATION\n"
            "Quotation Ref: QT-2026-8841\n"
            "Date: 10-AUG-2026\n"
            "Supplier Name: Apex Compute Systems Inc.\n"
            "Customer Name: Meridian BioLabs Ltd.\n"
            "Currency: USD\n"
            "Incoterms: CIF Singapore\n\n"
            "1. Rack Server Node R760 | Qty: 8 Nos | Spec: Dual Xeon 32C, 256GB RAM | Rate: 9500 | Delivery: 2026-10-15\n"
            "2. 100GbE Top-of-Rack Switch | Qty: 2 Nos | Spec: 32x QSFP28 Ports | Rate: 4200 | Delivery: 2026-10-15\n"
        ),
        (
            "Commercial Terms & Contractual Clauses\n"
            "Terms of Payment: 30% Advance against order confirmation, 70% before shipment.\n"
            "1. Warranty: 36 months onsite hardware warranty from commissioning.\n"
            "2. Arbitration & Jurisdiction: Disputes settled via arbitration under Singapore courts.\n"
            "3. Liquidated Damages: Delayed delivery attracts penalty at 0.5% per week up to 5%.\n"
        ),
    ])

    po_pdf = make_pdf([
        (
            "PURCHASE ORDER\n"
            "PO Number: PO-IT-90421\n"
            "Date: 18-AUG-2026\n"
            "Vendor Name: Apex Compute Systems Inc.\n"
            "Customer Name: Meridian BioLabs Ltd.\n"
            "Currency: USD\n"
            "Delivery Basis: DDP Bengaluru Warehouse\n\n"
            "1. Rack Server Node R760 | Qty: 6 Nos | Spec: Dual Xeon 32C, 256GB RAM | Rate: 9200 | Delivery: 2026-10-30\n"
            "2. 100GbE Top-of-Rack Switch | Qty: 2 Nos | Spec: 32x QSFP28 Ports | Rate: 4200 | Delivery: 2026-10-30\n"
        ),
        (
            "Terms and Conditions\n"
            "Terms of Payment: 20% Advance, 70% before delivery, 10% after 30-day UAT & PBG.\n"
            "1. Warranty: 24 months from date of dispatch.\n"
            "2. Jurisdiction: Subject to Bengaluru court jurisdiction only.\n"
            "3. Liquidated Damages: Penalty at the rate of 1% per week for delayed delivery.\n"
        ),
    ])

    res = client.post(
        "/api/po-comparison/compare-files",
        files={
            "requirement_file": ("apex_it_quotation.pdf", quote_pdf, "application/pdf"),
            "po_file": ("meridian_it_po.pdf", po_pdf, "application/pdf"),
        },
    )
    assert res.status_code == 200, res.text
    rep = res.json()
    sr = rep["structured_report"]
    assert sr is not None
    assert sr["document_a"]["document_number"] != "Not available"
    assert sr["document_b"]["document_number"] != "Not available"
    assert sr["document_a"]["page_count"] == 2
    assert sr["document_b"]["page_count"] == 2
    assert rep["requirement_data"]["currency"] == "USD"
    assert rep["po_data"]["currency"] == "USD"
    # Quantity (8 vs 6) or Rate (9500 vs 9200) or Payment (30/70 vs 20/70/10) or Warranty (36m vs 24m) must trigger MISMATCH
    assert rep["status_counts"].get("MISMATCH", 0) >= 2
    assert len(sr["technical_comparison"]) >= 2
    assert len(sr["commercial_differences"]) >= 4
    dumped = json.dumps(sr).lower()
    assert "kirloskar" not in dumped
    assert "smart pour" not in dumped

    cid = rep["comparison_id"]
    pdf_bytes = client.get(f"/api/po-comparison/reports/{cid}/export/pdf").content
    assert pdf_bytes[:4] == b"%PDF" and len(pdf_bytes) > 4000


@pytest.mark.asyncio
async def test_low_confidence_classification_requests_confirmation():
    cls = await classify_document(
        full_text="Notes for internal discussion on site layout meeting next Tuesday.",
        filename="misc_notes.txt",
        upload_label="Upload Slot 1 (RD)",
        use_ollama=False,
    )
    assert cls.requires_confirmation is True
    assert cls.confidence < 0.70
    assert cls.upload_label == "Upload Slot 1 (RD)"
