"""
Export Service for Purchase Order Comparison Reports.
Supports PDF (via PyMuPDF vector drawing), CSV, and JSON formats.
"""
import io
import csv
import json
from datetime import datetime
from typing import Dict, Any
import fitz  # PyMuPDF

from app.schemas.po_schemas import POComparisonReport

class POExporter:
    @staticmethod
    def export_json(report: POComparisonReport) -> str:
        """Export comparison report as serialized formatted JSON."""
        return json.dumps(report.model_dump(), indent=2, ensure_ascii=False)

    @staticmethod
    def export_csv(report: POComparisonReport) -> str:
        """Export comparison report as structured CSV string."""
        output = io.StringIO()
        writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)

        # Meta Header
        writer.writerow(["OpenNotebook AI — Purchase Order Comparison Report"])
        writer.writerow(["Comparison ID", report.comparison_id])
        writer.writerow(["Generated At", report.created_at])
        writer.writerow(["Requirement Document", report.requirement_doc_name])
        writer.writerow(["Purchase Order", report.po_doc_name])
        writer.writerow(["Overall Status", report.overall_status])
        writer.writerow(["Summary", f"Matched: {report.total_matched} | Mismatched: {report.total_mismatched} | Missing in PO: {report.total_missing_in_po} | Extra in PO: {report.total_extra_in_po} | Needs Review: {report.total_needs_review}"])
        writer.writerow(["Privacy Notice", report.privacy_notice])
        writer.writerow(["Disclaimer", report.disclaimer])
        writer.writerow([])

        # Table Column Headers
        writer.writerow([
            "Item Name",
            "Matched PO Item",
            "Field",
            "Requirement Value",
            "Req Page",
            "Purchase Order Value",
            "PO Page",
            "Field Status",
            "Difference Details",
            "Manual Review Required",
            "Review Reason",
            "Req Evidence Snippet",
            "PO Evidence Snippet"
        ])

        for item in report.items:
            for field_name, f_comp in item.field_comparisons.items():
                writer.writerow([
                    item.item_name,
                    item.matched_item_name,
                    field_name,
                    f_comp.req_value,
                    f_comp.req_page,
                    f_comp.po_value,
                    f_comp.po_page,
                    f_comp.status,
                    f_comp.difference_summary,
                    "YES" if item.manual_review_required else "NO",
                    item.review_reason or "",
                    f_comp.req_evidence,
                    f_comp.po_evidence
                ])

        return output.getvalue()

    @staticmethod
    def export_pdf(report: POComparisonReport) -> bytes:
        """
        Generate a professional, downloadable PDF comparison report using PyMuPDF.
        """
        doc = fitz.open()
        page_width, page_height = 595, 842  # Standard A4 at 72 DPI
        page = doc.new_page(width=page_width, height=page_height)

        # Margins & palette
        margin = 36
        content_width = page_width - 2 * margin

        c_navy = (0.08, 0.18, 0.36)
        c_gray_bg = (0.95, 0.96, 0.98)
        c_green = (0.13, 0.55, 0.13)
        c_red = (0.80, 0.15, 0.15)
        c_amber = (0.85, 0.50, 0.05)
        c_border = (0.80, 0.82, 0.86)

        # 1. Header Banner
        page.draw_rect(fitz.Rect(margin, margin, page_width - margin, margin + 55), fill=c_navy)
        page.insert_text(fitz.Point(margin + 15, margin + 24), "OPENNOTEBOOK AI — PURCHASE ORDER COMPARISON", color=(1, 1, 1), fontsize=14, fontname="helv", fontfile=None)
        page.insert_text(fitz.Point(margin + 15, margin + 42), f"Comparison ID: {report.comparison_id}  |  Generated: {report.created_at}", color=(0.85, 0.9, 1.0), fontsize=9)

        # 2. Privacy & Overall Status
        y = margin + 68
        status_color = c_green if report.overall_status == "MATCH" else (c_amber if report.overall_status == "NEEDS MANUAL REVIEW" else c_red)
        page.draw_rect(fitz.Rect(margin, y, margin + 180, y + 26), fill=status_color)
        page.insert_text(fitz.Point(margin + 10, y + 17), f"OVERALL STATUS: {report.overall_status}", color=(1, 1, 1), fontsize=10, fontname="helv")

        page.insert_text(fitz.Point(margin + 200, y + 16), "🔒 LOCAL PROCESSING — Zero Cloud Transmission", color=(0.2, 0.3, 0.4), fontsize=9)

        # 3. Document Details Box
        y += 35
        page.draw_rect(fitz.Rect(margin, y, page_width - margin, y + 42), fill=c_gray_bg, color=c_border)
        page.insert_text(fitz.Point(margin + 10, y + 16), f"Requirement Document: {report.requirement_doc_name}", color=(0.1, 0.1, 0.1), fontsize=9)
        page.insert_text(fitz.Point(margin + 10, y + 32), f"Purchase Order File:     {report.po_doc_name}", color=(0.1, 0.1, 0.1), fontsize=9)

        # 4. Summary KPI Cards
        y += 50
        kpi_w = (content_width - 30) / 4
        kpis = [
            ("Matched Items", str(report.total_matched), c_green),
            ("Mismatches", str(report.total_mismatched), c_red),
            ("Missing in PO", str(report.total_missing_in_po), c_red),
            ("Needs Review", str(report.total_needs_review), c_amber)
        ]
        for idx, (lbl, val, col) in enumerate(kpis):
            kx = margin + idx * (kpi_w + 10)
            page.draw_rect(fitz.Rect(kx, y, kx + kpi_w, y + 40), fill=c_gray_bg, color=col)
            page.insert_text(fitz.Point(kx + 8, y + 15), lbl, color=(0.3, 0.3, 0.3), fontsize=8)
            page.insert_text(fitz.Point(kx + 8, y + 32), val, color=col, fontsize=14, fontname="helv")

        # 5. Table of Comparison Items
        y += 55
        col_widths = [110, 80, 80, 80, 75, 98]
        col_names = ["Item & Field", "Requirement", "Purchase Order", "Status", "Difference", "Source Evidence"]

        # Table Header Row
        page.draw_rect(fitz.Rect(margin, y, page_width - margin, y + 20), fill=c_navy)
        tx = margin + 5
        for c_idx, name in enumerate(col_names):
            page.insert_text(fitz.Point(tx, y + 14), name, color=(1, 1, 1), fontsize=8, fontname="helv")
            tx += col_widths[c_idx]

        y += 20
        for it_idx, item in enumerate(report.items):
            # Check for page boundary
            if y > page_height - 90:
                page = doc.new_page(width=page_width, height=page_height)
                y = margin

            # Item header separator
            page.draw_rect(fitz.Rect(margin, y, page_width - margin, y + 16), fill=(0.90, 0.92, 0.95))
            page.insert_text(fitz.Point(margin + 6, y + 12), f"Item {it_idx + 1}: {item.item_name}  (Matched with: {item.matched_item_name})", color=(0.1, 0.1, 0.2), fontsize=8, fontname="helv")
            y += 16

            for field_name, fc in item.field_comparisons.items():
                if y > page_height - 60:
                    page = doc.new_page(width=page_width, height=page_height)
                    y = margin

                f_color = c_green if fc.status == "MATCH" else (c_amber if fc.status == "NEEDS MANUAL REVIEW" else c_red)
                row_bg = (1, 1, 1) if (field_name in ("Item", "Specifications")) else (0.98, 0.98, 0.99)
                page.draw_rect(fitz.Rect(margin, y, page_width - margin, y + 16), fill=row_bg, color=c_border)

                tx = margin + 5
                page.insert_text(fitz.Point(tx, y + 11), f"  {field_name}", color=(0.2, 0.2, 0.2), fontsize=7.5)
                tx += col_widths[0]

                # Req value
                req_disp = f"{fc.req_value} (p.{fc.req_page})" if fc.req_value != "Not found" else fc.req_value
                page.insert_text(fitz.Point(tx, y + 11), req_disp[:18], color=(0.2, 0.2, 0.2), fontsize=7.5)
                tx += col_widths[1]

                # PO value
                po_disp = f"{fc.po_value} (p.{fc.po_page})" if fc.po_value != "Not found" else fc.po_value
                page.insert_text(fitz.Point(tx, y + 11), po_disp[:18], color=(0.2, 0.2, 0.2), fontsize=7.5)
                tx += col_widths[2]

                # Status
                page.insert_text(fitz.Point(tx, y + 11), fc.status[:12], color=f_color, fontsize=7.5, fontname="helv")
                tx += col_widths[3]

                # Difference
                page.insert_text(fitz.Point(tx, y + 11), fc.difference_summary[:22], color=(0.1, 0.1, 0.1), fontsize=7.0)
                tx += col_widths[4]

                # Evidence
                evid_snippet = (fc.po_evidence or fc.req_evidence or "")[:28]
                page.insert_text(fitz.Point(tx, y + 11), evid_snippet, color=(0.4, 0.4, 0.4), fontsize=6.5)

                y += 16

        # 6. Bottom Signatory & Approval Disclaimer
        if y > page_height - 70:
            page = doc.new_page(width=page_width, height=page_height)
            y = margin

        y += 20
        page.draw_rect(fitz.Rect(margin, y, page_width - margin, y + 42), fill=(1.0, 0.97, 0.92), color=c_amber)
        page.insert_text(fitz.Point(margin + 10, y + 15), "⚠️ MANDATORY COMPLIANCE & HUMAN APPROVAL NOTICE:", color=(0.7, 0.3, 0.0), fontsize=8, fontname="helv")
        page.insert_text(fitz.Point(margin + 10, y + 27), report.disclaimer[:95], color=(0.2, 0.2, 0.2), fontsize=7.5)
        page.insert_text(fitz.Point(margin + 10, y + 37), report.disclaimer[95:190], color=(0.2, 0.2, 0.2), fontsize=7.5)

        pdf_bytes = doc.tobytes()
        doc.close()
        return pdf_bytes
