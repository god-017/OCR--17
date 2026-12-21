"""
Structured Export Service for Adaptive Purchase Order & Offer Comparison Reports.
Generates consistent PDF, CSV, and JSON outputs covering both the 5-section
HumanComparisonReport (`structured_report`):
  - Report Header (Documents received, numbers, dates, page counts, roles)
  - Section 1 — Technical and Item Comparison
  - Section 2 — Important Commercial Differences
  - Section 3 — Additional Contractual Differences
  - Section 4 — Information That Cannot Yet Be Verified
  - Section 5 — Overall Initial Status
and backwards-compatible legacy category findings / procurement line-item matrix.
"""
import io
import csv
import json
import textwrap
from typing import Dict, List
import fitz  # PyMuPDF

from app.schemas.po_schemas import POComparisonReport, AdaptiveFinding


CATEGORY_ORDER = [
    ("Technical Scope", "B. Technical Scope Comparison"),
    ("Commercial Terms", "C. Commercial Terms Comparison"),
    ("Delivery & Transportation", "D. Delivery & Transportation Comparison"),
    ("Warranty", "E. Warranty Comparison"),
    ("Installation & Commissioning", "F. Installation & Commissioning Comparison"),
    ("Contractual Conditions", "G. Contractual Conditions Comparison"),
    ("Missing / Unspecified", "H. Missing / Unspecified Information"),
]


class POExporter:
    @staticmethod
    def export_json(report: POComparisonReport) -> str:
        """Export comparison report as formatted JSON (canonical schema)."""
        return json.dumps(report.model_dump(), indent=2, ensure_ascii=False)

    @staticmethod
    def export_csv(report: POComparisonReport) -> str:
        """Export structured 5-section comparison report + itemized details as CSV."""
        output = io.StringIO()
        writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)
        sr = report.structured_report

        if sr is not None:
            writer.writerow([sr.title])
            writer.writerow(["Status", sr.status_banner])
            writer.writerow(["Comparison ID", report.comparison_id])
            writer.writerow(["Generated At", report.created_at])
            writer.writerow([
                "Document A",
                sr.document_a.document_name,
                f"Type: {sr.document_a.detected_type} ({sr.document_a.classification_confidence:.0%})",
                f"No: {sr.document_a.document_number}",
                f"Date: {sr.document_a.document_date}",
                f"Pages: {sr.document_a.page_count if sr.document_a.page_count is not None else 'Not available'}",
            ])
            writer.writerow([
                "Document B",
                sr.document_b.document_name,
                f"Type: {sr.document_b.detected_type} ({sr.document_b.classification_confidence:.0%})",
                f"No: {sr.document_b.document_number}",
                f"Date: {sr.document_b.document_date}",
                f"Pages: {sr.document_b.page_count if sr.document_b.page_count is not None else 'Not available'}",
            ])
            writer.writerow(["Overall Verdict", report.overall_status])
            writer.writerow(["Status Breakdown", json.dumps(report.status_counts)])
            writer.writerow(["Privacy Notice", report.privacy_notice])
            writer.writerow(["Disclaimer", report.disclaimer])
            writer.writerow([])

            # Section 1
            writer.writerow(["=== SECTION 1 — TECHNICAL AND ITEM COMPARISON ==="])
            writer.writerow([
                "Comparison Field",
                "Document A",
                "Doc A Page",
                "Document B",
                "Doc B Page",
                "Result",
                "Explanation",
                "Confidence",
                "Doc A Evidence",
                "Doc B Evidence",
            ])
            for row in sr.technical_comparison:
                writer.writerow([
                    row.comparison_field,
                    row.doc_a_value,
                    row.doc_a_page if row.doc_a_page is not None else "",
                    row.doc_b_value,
                    row.doc_b_page if row.doc_b_page is not None else "",
                    row.status,
                    row.explanation,
                    row.confidence,
                    row.doc_a_source_text,
                    row.doc_b_source_text,
                ])
            writer.writerow([])

            # Section 2
            writer.writerow(["=== SECTION 2 — IMPORTANT COMMERCIAL DIFFERENCES ==="])
            writer.writerow([
                "Field",
                "Document A",
                "Doc A Page",
                "Document B",
                "Doc B Page",
                "Finding",
                "Explanation",
                "Confidence",
                "Doc A Evidence",
                "Doc B Evidence",
            ])
            for row in sr.commercial_differences:
                writer.writerow([
                    row.comparison_field,
                    row.doc_a_value,
                    row.doc_a_page if row.doc_a_page is not None else "",
                    row.doc_b_value,
                    row.doc_b_page if row.doc_b_page is not None else "",
                    row.status,
                    row.explanation,
                    row.confidence,
                    row.doc_a_source_text,
                    row.doc_b_source_text,
                ])
            writer.writerow([])

            # Section 3
            writer.writerow(["=== SECTION 3 — ADDITIONAL CONTRACTUAL DIFFERENCES ==="])
            writer.writerow([
                "Clause Title",
                "Document A Summary",
                "Doc A Page",
                "Document B Summary",
                "Doc B Page",
                "Finding",
                "Explanation",
                "Confidence",
                "Doc A Evidence",
                "Doc B Evidence",
            ])
            for cl in sr.contractual_differences:
                writer.writerow([
                    cl.clause_title,
                    cl.doc_a_summary,
                    cl.doc_a_page if cl.doc_a_page is not None else "",
                    cl.doc_b_summary,
                    cl.doc_b_page if cl.doc_b_page is not None else "",
                    cl.finding,
                    cl.explanation,
                    cl.confidence,
                    cl.doc_a_source_text,
                    cl.doc_b_source_text,
                ])
            writer.writerow([])

            # Section 4
            writer.writerow(["=== SECTION 4 — INFORMATION THAT CANNOT YET BE VERIFIED ==="])
            writer.writerow(["Topic", "Status", "Affected Document", "Page", "Reason", "Source Evidence"])
            for u in sr.unverified_information:
                writer.writerow([
                    u.topic,
                    u.status,
                    u.affected_document,
                    u.page_number if u.page_number is not None else "",
                    u.reason,
                    u.source_text,
                ])
            writer.writerow([])

            # Section 5
            writer.writerow(["=== SECTION 5 — OVERALL INITIAL STATUS ==="])
            writer.writerow(["Technical scope", sr.overall_initial_status.technical_scope_assessment])
            writer.writerow(["Commercial terms", sr.overall_initial_status.commercial_terms_assessment])
            writer.writerow(["Pending verification", sr.overall_initial_status.pending_verification_assessment])
            writer.writerow(["Overall conclusion", sr.overall_initial_status.overall_conclusion])
            writer.writerow([])
        else:
            d1_cls = report.doc1_classification.detected_type if report.doc1_classification else report.requirement_data.document_type
            d2_cls = report.doc2_classification.detected_type if report.doc2_classification else report.po_data.document_type
            writer.writerow(["OpenNotebook AI — Adaptive Document & Purchase Order Comparison Report"])
            writer.writerow(["Comparison ID", report.comparison_id])
            writer.writerow(["Generated At", report.created_at])
            writer.writerow(["Document 1", f"{report.requirement_doc_name} ({d1_cls})"])
            writer.writerow(["Document 2", f"{report.po_doc_name} ({d2_cls})"])
            writer.writerow(["Overall Verdict", report.overall_status])
            writer.writerow(["Status Breakdown", json.dumps(report.status_counts)])
            writer.writerow([])
            writer.writerow(["Category", "Aspect", "Status", "Doc A Value", "Doc A Page", "Doc B Value", "Doc B Page", "Explanation", "Confidence"])
            for f in report.findings:
                writer.writerow([
                    f.category, f.aspect, f.status, f.req_or_offer_value,
                    f.req_page if f.req_page is not None else "",
                    f.po_value,
                    f.po_page if f.po_page is not None else "",
                    f.comparison_explanation, f.confidence,
                ])
            writer.writerow([])

        if report.items:
            writer.writerow(["=== PROCUREMENT LINE ITEM MATRIX ==="])
            writer.writerow([
                "Item Name",
                "Matched PO Item",
                "Field",
                "Document A Value",
                "Doc A Page",
                "Document B Value",
                "Doc B Page",
                "Field Status",
                "Difference Details",
                "Manual Review Required",
                "Review Reason",
                "Doc A Evidence",
                "Doc B Evidence",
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
                        f_comp.req_evidence or "",
                        f_comp.po_evidence or "",
                    ])

        return output.getvalue()

    @staticmethod
    def export_pdf(report: POComparisonReport) -> bytes:
        """Generate a clean, wrapped A4 PDF report rendering all 5 sections of structured_report."""
        doc = fitz.open()
        pw, ph = 595.0, 842.0
        margin = 32.0
        page = doc.new_page(width=pw, height=ph)

        c_navy = (0.09, 0.20, 0.38)
        c_bg = (0.95, 0.96, 0.98)
        c_green = (0.11, 0.52, 0.22)
        c_red = (0.76, 0.14, 0.14)
        c_amber = (0.78, 0.45, 0.04)
        c_blue = (0.10, 0.36, 0.72)
        c_muted = (0.35, 0.39, 0.45)
        c_border = (0.80, 0.83, 0.88)

        def pdf_safe(txt: str) -> str:
            """Normalize Unicode punctuation/currency for PyMuPDF built-in Helvetica font."""
            if not txt:
                return ""
            return (
                str(txt)
                .replace("\u2014", " - ")
                .replace("\u2013", "-")
                .replace("\u2022", "*")
                .replace("\u20b9", "INR ")
                .replace("\u2018", "'")
                .replace("\u2019", "'")
                .replace("\u201c", '"')
                .replace("\u201d", '"')
                .encode("latin-1", "replace")
                .decode("latin-1")
            )

        def wrap_lines(lines_in: List[str], max_chars: int = 92) -> List[str]:
            out: List[str] = []
            for raw_l in lines_in:
                safe_l = pdf_safe(raw_l)
                wrapped = textwrap.wrap(safe_l, width=max_chars, break_long_words=True, replace_whitespace=False)
                out.extend(wrapped if wrapped else [""])
            return out

        def draw_lines(x_pos: float, start_y: float, lines_list: List[str], fontsize: float = 7.6, color=(0.22, 0.25, 0.30), line_step: float = 10.5):
            cur = start_y
            for ln in lines_list:
                page.insert_text(fitz.Point(x_pos, cur), ln, fontsize=fontsize, color=color, fontname="helv")
                cur += line_step

        def status_color(st: str):
            u = (st or "").upper()
            if u in ("MATCH", "RELATED"):
                return c_green
            if u in ("MISMATCH", "MISSING", "EXTRA"):
                return c_red
            if u in ("REVIEW", "NEEDS_REVIEW", "NEEDS REVIEW", "NEEDS MANUAL REVIEW", "NOT AVAILABLE"):
                return c_amber
            return c_blue

        def ensure_space(needed_h: float, current_y: float) -> float:
            nonlocal page
            if current_y + needed_h > ph - margin - 18:
                page = doc.new_page(width=pw, height=ph)
                return margin
            return current_y

        def section_banner(title_txt: str, y_pos: float, fill=c_navy) -> float:
            y_pos = ensure_space(40, y_pos)
            page.draw_rect(fitz.Rect(margin, y_pos, pw - margin, y_pos + 19), fill=fill)
            page.insert_text(fitz.Point(margin + 8, y_pos + 13), pdf_safe(title_txt)[:92], color=(1, 1, 1), fontsize=9.0, fontname="helv")
            return y_pos + 23

        sr = report.structured_report
        # Report Header Banner
        banner_title = pdf_safe(sr.title if sr else "OPENNOTEBOOK AI - PROCUREMENT COMPARISON REPORT")
        page.draw_rect(fitz.Rect(margin, margin, pw - margin, margin + 52), fill=c_navy)
        page.insert_text(fitz.Point(margin + 10, margin + 21), banner_title[:76], color=(1, 1, 1), fontsize=11.5, fontname="helv")
        sub_banner = pdf_safe(f"{sr.status_banner if sr else 'Initial comparison completed'}  |  ID: {report.comparison_id}  |  100% On-Device")
        page.insert_text(fitz.Point(margin + 10, margin + 39), sub_banner[:96], color=(0.84, 0.90, 1.0), fontsize=8.2)
        y = margin + 62

        if sr is not None:
            # Header Metadata Box
            da, db = sr.document_a, sr.document_b
            hdr_lines = wrap_lines([
                f"Document A: {da.document_name}  |  Role: {da.detected_type} ({da.classification_confidence:.0%})",
                f"  No: {da.document_number}  |  Date: {da.document_date}  |  Pages: {da.page_count if da.page_count is not None else 'Not available'}",
                f"Document B: {db.document_name}  |  Role: {db.detected_type} ({db.classification_confidence:.0%})",
                f"  No: {db.document_number}  |  Date: {db.document_date}  |  Pages: {db.page_count if db.page_count is not None else 'Not available'}",
                f"Overall Verdict: {report.overall_status}  |  Matched/Related: {report.status_counts.get('MATCH',0)+report.status_counts.get('RELATED',0)}  |  Discrepancies: {report.status_counts.get('MISMATCH',0)+report.status_counts.get('MISSING',0)}  |  Pending Verification: {len(sr.unverified_information)}",
            ], max_chars=96)
            hdr_h = len(hdr_lines) * 11.2 + 12.0
            page.draw_rect(fitz.Rect(margin, y, pw - margin, y + hdr_h), fill=c_bg, color=c_border)
            draw_lines(margin + 8, y + 13, hdr_lines, fontsize=7.8, color=(0.12, 0.14, 0.18), line_step=11.0)
            y += hdr_h + 10

            def render_comparison_rows(sec_title: str, rows):
                nonlocal y
                if not rows:
                    return
                y = section_banner(f"{sec_title} ({len(rows)})", y)
                for row in rows:
                    body_lines = wrap_lines([
                        f"Document A (p.{row.doc_a_page or '-'}): {row.doc_a_value}",
                        f"Document B (p.{row.doc_b_page or '-'}): {row.doc_b_value}",
                        f"Explanation: {row.explanation}",
                    ], max_chars=94)
                    ch = 24.0 + len(body_lines) * 10.2 + 6.0
                    y = ensure_space(ch + 4, y)
                    sc = status_color(row.status)
                    page.draw_rect(fitz.Rect(margin, y, pw - margin, y + ch), fill=(1, 1, 1), color=c_border)
                    page.draw_rect(fitz.Rect(margin, y, margin + 4, y + ch), fill=sc)
                    page.insert_text(fitz.Point(margin + 10, y + 14), pdf_safe(row.comparison_field)[:64], color=(0.08, 0.10, 0.14), fontsize=8.4, fontname="helv")
                    page.insert_text(fitz.Point(pw - margin - 106, y + 14), pdf_safe(f"{row.status} ({row.confidence:.0%})"), color=sc, fontsize=7.8, fontname="helv")
                    draw_lines(margin + 10, y + 26, body_lines, fontsize=7.5, color=c_muted, line_step=10.2)
                    y += ch + 4

            # Section 1 & Section 2
            render_comparison_rows("Section 1 - Technical and Item Comparison", sr.technical_comparison)
            render_comparison_rows("Section 2 - Important Commercial Differences", sr.commercial_differences)

            # Section 3
            if sr.contractual_differences:
                y = section_banner(f"Section 3 - Additional Contractual Differences ({len(sr.contractual_differences)})", y)
                for idx, cl in enumerate(sr.contractual_differences, start=1):
                    letter = chr(64 + idx) if idx <= 26 else str(idx)
                    body_lines = wrap_lines([
                        f"Document A (p.{cl.doc_a_page or '-'}): {cl.doc_a_summary}",
                        f"Document B (p.{cl.doc_b_page or '-'}): {cl.doc_b_summary}",
                        f"Explanation: {cl.explanation}",
                    ], max_chars=94)
                    ch = 24.0 + len(body_lines) * 10.2 + 6.0
                    y = ensure_space(ch + 4, y)
                    sc = status_color(cl.finding)
                    page.draw_rect(fitz.Rect(margin, y, pw - margin, y + ch), fill=(1, 1, 1), color=c_border)
                    page.draw_rect(fitz.Rect(margin, y, margin + 4, y + ch), fill=sc)
                    page.insert_text(fitz.Point(margin + 10, y + 14), pdf_safe(f"{letter}. {cl.clause_title}")[:64], color=(0.08, 0.10, 0.14), fontsize=8.4, fontname="helv")
                    page.insert_text(fitz.Point(pw - margin - 96, y + 14), pdf_safe(cl.finding), color=sc, fontsize=7.8, fontname="helv")
                    draw_lines(margin + 10, y + 26, body_lines, fontsize=7.5, color=c_muted, line_step=10.2)
                    y += ch + 4

            # Section 4
            if sr.unverified_information:
                y = section_banner(f"Section 4 - Information That Cannot Yet Be Verified ({len(sr.unverified_information)})", y, fill=c_amber)
                for u in sr.unverified_information:
                    u_lines = wrap_lines([
                        f"[{u.status}] {u.topic} ({u.affected_document}, p.{u.page_number or '-'}) - {u.reason}"
                    ], max_chars=94)
                    bh = len(u_lines) * 10.2 + 12.0
                    y = ensure_space(bh + 3, y)
                    page.draw_rect(fitz.Rect(margin, y, pw - margin, y + bh), fill=(1.0, 0.98, 0.94), color=c_border)
                    draw_lines(margin + 8, y + 12, u_lines, fontsize=7.5, color=(0.25, 0.18, 0.05), line_step=10.2)
                    y += bh + 3

            # Section 5
            st5 = sr.overall_initial_status
            y = section_banner("Section 5 - Overall Initial Status", y, fill=c_navy)
            sec5_lines = wrap_lines([
                f"Technical scope: {st5.technical_scope_assessment}",
                f"Commercial terms: {st5.commercial_terms_assessment}",
                f"Pending verification: {st5.pending_verification_assessment}",
                f"Conclusion: {st5.overall_conclusion}",
            ], max_chars=94)
            sec5_h = len(sec5_lines) * 10.8 + 14.0
            y = ensure_space(sec5_h + 6, y)
            page.draw_rect(fitz.Rect(margin, y, pw - margin, y + sec5_h), fill=c_bg, color=c_border)
            draw_lines(margin + 8, y + 14, sec5_lines, fontsize=7.8, color=(0.12, 0.14, 0.18), line_step=10.8)
            y += sec5_h + 8
        else:
            # Legacy flat findings fallback
            by_cat: Dict[str, List[AdaptiveFinding]] = {}
            for f in report.findings:
                by_cat.setdefault(f.category, []).append(f)
            for cat_key, sec_title in CATEGORY_ORDER:
                cat_findings = by_cat.get(cat_key, [])
                if not cat_findings:
                    continue
                y = section_banner(f"{sec_title} ({len(cat_findings)})", y)
                for f in cat_findings:
                    f_lines = wrap_lines([f"Doc1(p.{f.req_page or '-'}): {f.req_or_offer_value} | PO(p.{f.po_page or '-'}): {f.po_value} | {f.comparison_explanation}"], max_chars=94)
                    bh = 22.0 + len(f_lines) * 10.2
                    y = ensure_space(bh + 3, y)
                    page.draw_rect(fitz.Rect(margin, y, pw - margin, y + bh), fill=(1, 1, 1), color=c_border)
                    page.insert_text(fitz.Point(margin + 8, y + 13), pdf_safe(f"{f.aspect[:60]} [{f.status}]"), fontsize=8.0, color=(0.1, 0.1, 0.14))
                    draw_lines(margin + 8, y + 24, f_lines, fontsize=7.4, color=c_muted, line_step=10.2)
                    y += bh + 3

        # Compliance Footer
        disc_lines = wrap_lines([report.disclaimer], max_chars=96)
        disc_h = 18.0 + len(disc_lines) * 9.8 + 6.0
        y = ensure_space(disc_h + 4, y + 4)
        page.draw_rect(fitz.Rect(margin, y, pw - margin, y + disc_h), fill=(1.0, 0.97, 0.92), color=c_amber)
        page.insert_text(fitz.Point(margin + 8, y + 13), "MANDATORY COMPLIANCE & HUMAN APPROVAL NOTICE", color=c_amber, fontsize=7.8, fontname="helv")
        draw_lines(margin + 8, y + 24, disc_lines, fontsize=7.2, color=(0.2, 0.2, 0.2), line_step=9.8)

        pdf_bytes = doc.tobytes()
        doc.close()
        return pdf_bytes
