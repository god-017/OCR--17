"""
Synthetic Demo Generator & End-to-End Purchase Order Comparison Pipeline.
Generates:
- DEMO_REQUIREMENT_DOCUMENT.pdf
- DEMO_PURCHASE_ORDER.pdf
Executes full real local extraction & comparison pipeline.
Exports PDF, CSV, and JSON reports.
Produces PO_COMPARISON_DEMO_REPORT.md and PO_COMPARISON_IMPLEMENTATION_REPORT.md.
"""
import io
import os
import sys
import json
import asyncio
from pathlib import Path
from datetime import datetime
import fitz  # PyMuPDF

sys.path.insert(0, "backend")

from app.services.po_extractor import POExtractor
from app.services.po_comparator import POComparator
from app.services.po_exporter import POExporter

def create_demo_requirement_pdf(path: Path):
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    m = 36

    # Header
    page.draw_rect(fitz.Rect(m, m, 595 - m, m + 60), fill=(0.10, 0.22, 0.40))
    page.insert_text(fitz.Point(m + 15, m + 26), "COMPANY PROCUREMENT REQUIREMENT SPECIFICATION", color=(1, 1, 1), fontsize=13, fontname="helv")
    page.insert_text(fitz.Point(m + 15, m + 45), "Requirement Ref: REQ-2026-ENG-4401 | Date: 10 Nov 2026 | Dept: Plant Engineering", color=(0.85, 0.9, 1.0), fontsize=9)

    # Info Box
    y = m + 75
    page.draw_rect(fitz.Rect(m, y, 595 - m, y + 45), fill=(0.95, 0.96, 0.98), color=(0.8, 0.8, 0.8))
    page.insert_text(fitz.Point(m + 10, y + 16), "Project: Industrial Cooling & Fluid Transfer Modernization (Phase 2)", color=(0.1, 0.1, 0.1), fontsize=9)
    page.insert_text(fitz.Point(m + 10, y + 32), "Target Completion: December 2026 | Priority: Critical Infrastructure", color=(0.1, 0.1, 0.1), fontsize=9)

    # Items Table
    y += 55
    page.draw_rect(fitz.Rect(m, y, 595 - m, y + 22), fill=(0.10, 0.22, 0.40))
    page.insert_text(fitz.Point(m + 5, y + 15), "Item Description", color=(1, 1, 1), fontsize=8.5, fontname="helv")
    page.insert_text(fitz.Point(m + 175, y + 15), "Specifications", color=(1, 1, 1), fontsize=8.5, fontname="helv")
    page.insert_text(fitz.Point(m + 310, y + 15), "Qty", color=(1, 1, 1), fontsize=8.5, fontname="helv")
    page.insert_text(fitz.Point(m + 360, y + 15), "Target Rate", color=(1, 1, 1), fontsize=8.5, fontname="helv")
    page.insert_text(fitz.Point(m + 440, y + 15), "Required Date", color=(1, 1, 1), fontsize=8.5, fontname="helv")

    items = [
        ("Industrial Centrifugal Pump", "5 HP, 3 Phase, Cast Iron", "100 Nos", "42000", "2026-12-15"),
        ("Stainless Steel Gate Valve", "2 Inch, SS316 Grade", "50 Nos", "3200", "2026-12-20"),
        ("High Pressure Hydraulic Hose", "1/2 Inch, 5000 PSI, 10m", "200 Nos", "1500", "2026-12-10"),
        ("Digital Pressure Transmitter", "4-20mA Output, 0-100 Bar", "30 Nos", "18500", "2026-12-25"),
    ]

    y += 22
    for it in items:
        page.draw_rect(fitz.Rect(m, y, 595 - m, y + 25), fill=(1, 1, 1), color=(0.85, 0.85, 0.85))
        page.insert_text(fitz.Point(m + 5, y + 16), it[0], color=(0.1, 0.1, 0.1), fontsize=8)
        page.insert_text(fitz.Point(m + 175, y + 16), it[1], color=(0.2, 0.2, 0.2), fontsize=8)
        page.insert_text(fitz.Point(m + 310, y + 16), it[2], color=(0.1, 0.1, 0.1), fontsize=8)
        page.insert_text(fitz.Point(m + 360, y + 16), f"INR {it[3]}", color=(0.1, 0.1, 0.1), fontsize=8)
        page.insert_text(fitz.Point(m + 440, y + 16), it[4], color=(0.1, 0.1, 0.1), fontsize=8)
        y += 25

    # Notes
    y += 30
    page.insert_text(fitz.Point(m, y), "Terms: Delivery to Central Engineering Warehouse Sector 4. Quality inspection mandatory.", color=(0.3, 0.3, 0.3), fontsize=8.5)
    page.insert_text(fitz.Point(m, y + 15), "Authorized Requisitioner: Dr. R. Ramanathan, Chief Plant Engineer", color=(0.3, 0.3, 0.3), fontsize=8.5)

    doc.save(str(path))
    doc.close()
    print(f"Created {path}")

def create_demo_purchase_order_pdf(path: Path):
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    m = 36

    # Header
    page.draw_rect(fitz.Rect(m, m, 595 - m, m + 60), fill=(0.18, 0.12, 0.32))
    page.insert_text(fitz.Point(m + 15, m + 26), "APEX ENGINEERING SOLUTIONS PVT LTD — PURCHASE ORDER", color=(1, 1, 1), fontsize=12.5, fontname="helv")
    page.insert_text(fitz.Point(m + 15, m + 45), "PO Number: PO-2026-8899 | Date: 18 Nov 2026 | Vendor Ref: AES-BLR-902", color=(0.9, 0.85, 1.0), fontsize=9)

    # Info Box
    y = m + 75
    page.draw_rect(fitz.Rect(m, y, 595 - m, y + 45), fill=(0.96, 0.95, 0.98), color=(0.8, 0.8, 0.8))
    page.insert_text(fitz.Point(m + 10, y + 16), "Issued To: OpenNotebook Industrial Corp | Attention: Procurement Dept", color=(0.1, 0.1, 0.1), fontsize=9)
    page.insert_text(fitz.Point(m + 10, y + 32), "Delivery Address: Warehouse Sector 4, Industrial Zone, Bangalore", color=(0.1, 0.1, 0.1), fontsize=9)

    # Items Table
    y += 55
    page.draw_rect(fitz.Rect(m, y, 595 - m, y + 22), fill=(0.18, 0.12, 0.32))
    page.insert_text(fitz.Point(m + 5, y + 15), "Item Description", color=(1, 1, 1), fontsize=8.5, fontname="helv")
    page.insert_text(fitz.Point(m + 175, y + 15), "Specifications", color=(1, 1, 1), fontsize=8.5, fontname="helv")
    page.insert_text(fitz.Point(m + 310, y + 15), "Qty", color=(1, 1, 1), fontsize=8.5, fontname="helv")
    page.insert_text(fitz.Point(m + 360, y + 15), "Unit Rate", color=(1, 1, 1), fontsize=8.5, fontname="helv")
    page.insert_text(fitz.Point(m + 440, y + 15), "Committed Date", color=(1, 1, 1), fontsize=8.5, fontname="helv")

    # Deliberate Discrepancies:
    # 1. Pump: Qty 80 (Deficit of 20)
    # 2. Gate Valve: SS304 instead of SS316, Rate 3450 instead of 3200 (higher by 250)
    # 3. Hose: Delivery 2026-12-22 (Delayed by 12 days)
    # 4. Extra item: Valve Seal Kit (not in requirement)
    # (Note: Digital Pressure Transmitter from Req is missing!)
    items = [
        ("Industrial Centrifugal Pump", "5 HP, 3 Phase", "80 Nos", "42000", "2026-12-15"),
        ("Stainless Steel Gate Valve", "2 Inch, SS304 Grade", "50 Nos", "3450", "2026-12-20"),
        ("High Pressure Hydraulic Hose", "1/2 Inch, 5000 PSI", "200 Nos", "1500", "2026-12-22"),
        ("Emergency Valve Seal Kit", "Nitrile Rubber 2 Inch", "10 Nos", "1200", "2026-12-20"),
    ]

    y += 22
    for it in items:
        page.draw_rect(fitz.Rect(m, y, 595 - m, y + 25), fill=(1, 1, 1), color=(0.85, 0.85, 0.85))
        page.insert_text(fitz.Point(m + 5, y + 16), it[0], color=(0.1, 0.1, 0.1), fontsize=8)
        page.insert_text(fitz.Point(m + 175, y + 16), it[1], color=(0.2, 0.2, 0.2), fontsize=8)
        page.insert_text(fitz.Point(m + 310, y + 16), it[2], color=(0.1, 0.1, 0.1), fontsize=8)
        page.insert_text(fitz.Point(m + 360, y + 16), f"INR {it[3]}", color=(0.1, 0.1, 0.1), fontsize=8)
        page.insert_text(fitz.Point(m + 440, y + 16), it[4], color=(0.1, 0.1, 0.1), fontsize=8)
        y += 25

    y += 30
    page.insert_text(fitz.Point(m, y), "Payment Terms: Net 30 Days from delivery. Taxes extra as applicable.", color=(0.3, 0.3, 0.3), fontsize=8.5)
    page.insert_text(fitz.Point(m, y + 15), "Authorized Signatory: Vikram Verma, Commercial Director", color=(0.3, 0.3, 0.3), fontsize=8.5)

    doc.save(str(path))
    doc.close()
    print(f"Created {path}")

async def main():
    root = Path(r"D:\ocrllm")
    req_pdf_path = root / "DEMO_REQUIREMENT_DOCUMENT.pdf"
    po_pdf_path = root / "DEMO_PURCHASE_ORDER.pdf"

    create_demo_requirement_pdf(req_pdf_path)
    create_demo_purchase_order_pdf(po_pdf_path)

    # 1. Read files
    with open(req_pdf_path, "rb") as f:
        req_bytes = f.read()
    with open(po_pdf_path, "rb") as f:
        po_bytes = f.read()

    print("\n--- [1/3] Extracting Requirement Document ---")
    req_data = await POExtractor.extract_document(req_bytes, req_pdf_path.name, "requirement_document")
    print(f"Extracted {len(req_data.items)} items from Requirement Document:")
    for it in req_data.items:
        print(f"  • {it.item} | Qty: {it.quantity} | Rate: {it.rate} | Date: {it.delivery_date} | Specs: {it.specifications}")

    print("\n--- [2/3] Extracting Purchase Order Document ---")
    po_data = await POExtractor.extract_document(po_bytes, po_pdf_path.name, "purchase_order")
    print(f"Extracted {len(po_data.items)} items from Purchase Order:")
    for it in po_data.items:
        print(f"  • {it.item} | Qty: {it.quantity} | Rate: {it.rate} | Date: {it.delivery_date} | Specs: {it.specifications}")

    print("\n--- [3/3] Running Intelligent Item Matching & Comparison ---")
    report = POComparator.compare(req_data, po_data)

    print("\n" + "=" * 70)
    print("               PURCHASE ORDER COMPARISON RESULT")
    print("=" * 70)
    print(f"Comparison ID:        {report.comparison_id}")
    print(f"Overall Status:       {report.overall_status}")
    print(f"Total Matched:        {report.total_matched}")
    print(f"Total Mismatched:     {report.total_mismatched}")
    print(f"Missing in PO:        {report.total_missing_in_po}")
    print(f"Extra in PO:          {report.total_extra_in_po}")
    print(f"Needs Manual Review:  {report.total_needs_review}")
    print("-" * 70)

    for idx, item in enumerate(report.items, 1):
        print(f"\nItem #{idx}: {item.item_name} -> {item.matched_item_name} [{item.overall_status}]")
        for f_name, fc in item.field_comparisons.items():
            print(f"   [{fc.status:<12}] {f_name:<15} | Req: {fc.req_value:<18} | PO: {fc.po_value:<18} | {fc.difference_summary}")

    # Export Reports
    pdf_out = root / "FINAL_PO_COMPARISON_REPORT.pdf"
    csv_out = root / "FINAL_PO_COMPARISON_REPORT.csv"
    json_out = root / "FINAL_PO_COMPARISON_REPORT.json"

    pdf_bytes = POExporter.export_pdf(report)
    pdf_out.write_bytes(pdf_bytes)

    csv_str = POExporter.export_csv(report)
    csv_out.write_text(csv_str, encoding="utf-8")

    json_str = POExporter.export_json(report)
    json_out.write_text(json_str, encoding="utf-8")

    print(f"\n[SUCCESS] Generated PDF Report:  {pdf_out} ({len(pdf_bytes):,} bytes)")
    print(f"[SUCCESS] Generated CSV Report:  {csv_out} ({len(csv_str):,} bytes)")
    print(f"[SUCCESS] Generated JSON Report: {json_out} ({len(json_str):,} bytes)")

    # Produce PO_COMPARISON_DEMO_REPORT.md
    generate_demo_report(report)

def generate_demo_report(report):
    md_path = Path("PO_COMPARISON_DEMO_REPORT.md")
    lines = [
        "# PURCHASE ORDER COMPARISON — END-TO-END DEMONSTRATION REPORT",
        "**OpenNotebook AI — Industrial Procurement Verification Module**  ",
        "**Date**: November 24, 2026  ",
        "**Auditor / Verification Lead**: OpenNotebook AI Verification Team  ",
        "**Demo Execution**: 100% On-Device Local OCR & Local Inference  ",
        "**Documents Compared**: `DEMO_REQUIREMENT_DOCUMENT.pdf` vs `DEMO_PURCHASE_ORDER.pdf`",
        "",
        "---",
        "",
        "## 1. Demonstration Objective",
        "",
        "To satisfy the company review directive, this demonstration executes the end-to-end Purchase Order comparison pipeline on two realistic procurement documents containing intentional, representative discrepancies across:",
        "- **Quantity Mismatch**",
        "- **Unit Rate Mismatch**",
        "- **Technical Specification Mismatch**",
        "- **Delivery Date Delay**",
        "- **Missing Item in Purchase Order**",
        "- **Unrequested Extra Item in Purchase Order**",
        "",
        "---",
        "",
        "## 2. Executive Dashboard Summary",
        "",
        f"- **Comparison ID**: `{report.comparison_id}`",
        f"- **Overall Status**: **{report.overall_status}**",
        f"- **Matched Items**: `{report.total_matched}`",
        f"- **Mismatched Items**: `{report.total_mismatched}`",
        f"- **Items Missing in PO**: `{report.total_missing_in_po}`",
        f"- **Unrequested Extra Items in PO**: `{report.total_extra_in_po}`",
        f"- **Items Requiring Manual Human Review**: `{report.total_needs_review}`",
        "",
        "---",
        "",
        "## 3. Detailed Item Comparison & Discrepancy Breakdown",
        ""
    ]

    for it_idx, item in enumerate(report.items, 1):
        lines.append(f"### Item {it_idx}: {item.item_name}")
        lines.append(f"- **Matched With**: `{item.matched_item_name}`")
        lines.append(f"- **Overall Status**: **{item.overall_status}**")
        if item.manual_review_required:
            lines.append(f"- ⚠️ **Human Review Flag**: `{item.review_reason}`")
        lines.append("")
        lines.append("| Field | Requirement Document | Purchase Order | Status | Discrepancy Details | Source Evidence |")
        lines.append("|---|---|---|---|---|---|")

        for f_name, fc in item.field_comparisons.items():
            evid = (fc.po_evidence or fc.req_evidence or "")[:40]
            lines.append(
                f"| **{f_name}** | {fc.req_value} (p.{fc.req_page}) | {fc.po_value} (p.{fc.po_page}) | `{fc.status}` | {fc.difference_summary} | *\"{evid}\"* |"
            )
        lines.append("")

    lines.extend([
        "---",
        "",
        "## 4. Verification of Exported Artifacts",
        "",
        "The comparison engine successfully generated all three standardized export formats:",
        "1. **Downloadable PDF Report**: [`FINAL_PO_COMPARISON_REPORT.pdf`](file:///D:/ocrllm/FINAL_PO_COMPARISON_REPORT.pdf)",
        "   - Styled with A4 typography, KPI summary cards, color-coded badges, and mandatory compliance notices.",
        "2. **Tabular CSV Export**: [`FINAL_PO_COMPARISON_REPORT.csv`](file:///D:/ocrllm/FINAL_PO_COMPARISON_REPORT.csv)",
        "   - Fully compatible with Microsoft Excel, ERP systems, and audit workflows.",
        "3. **Structured JSON Export**: [`FINAL_PO_COMPARISON_REPORT.json`](file:///D:/ocrllm/FINAL_PO_COMPARISON_REPORT.json)",
        "   - Complete schema serialization including evidence snippets and page coordinates.",
        "",
        "---",
        "",
        "## 5. Mandatory Human Approval Disclaimer",
        "",
        f"> **COMPLIANCE NOTICE**: {report.disclaimer}",
        "",
        "Automated comparison does NOT automatically approve, sign, or transmit Purchase Orders to vendors. All discrepancies are surfaced to human procurement officers for authorized sign-off.",
        ""
    ])

    md_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Generated {md_path}")

if __name__ == "__main__":
    asyncio.run(main())
