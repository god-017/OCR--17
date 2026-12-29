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
from typing import Any, Dict, List, Optional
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
        """
        Generate an executive tabular A4 PDF report styled with structured comparison tables,
        metadata grid, 3-column summary strip, status-tinted cells, contractual observation table,
        unverified items list, recommended follow-up checklist, and conclusion box.
        100% document-driven with zero hardcoded company or product names.
        """
        import re

        doc = fitz.open()
        pw, ph = 595.0, 842.0
        margin = 32.0
        content_w = pw - 2 * margin  # 531.0 pt
        footer_y = ph - 26.0
        page = doc.new_page(width=pw, height=ph)

        c_navy = (0.07, 0.21, 0.36)
        c_slate_bg = (0.95, 0.96, 0.98)
        c_zebra = (0.985, 0.988, 0.994)
        c_border = (0.81, 0.84, 0.88)
        c_ink = (0.12, 0.14, 0.18)
        c_muted = (0.37, 0.41, 0.47)

        def pdf_safe(txt: str) -> str:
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

        def clip_clean(txt: str, max_len: int = 155) -> str:
            s = " ".join(pdf_safe(txt).split()).strip()
            if len(s) <= max_len:
                return s
            cut = s[:max_len - 3].rsplit(" ", 1)[0]
            return (cut if cut else s[:max_len - 3]) + "..."

        def focus_relevant_clause(field_name: str, raw_val: str) -> str:
            """Extract the sentence most relevant to a commercial field when multiple clauses share a paragraph."""
            val = " ".join(pdf_safe(raw_val).split()).strip()
            if len(val) <= 135:
                return val
            fl = field_name.lower()
            kw_map = {
                "packing": ("packing", "carriage"),
                "escalation": ("fluctuation", "raw material", "variation", "escalation"),
                "price": ("unit", "total", "blank", "price"),
                "delivery": ("ex-works", "ex works", "ex -", "fob", "cif", "ddp", "weeks", "days"),
                "insurance": ("insurance",),
                "transport": ("transport", "carrier", "freight"),
                "tax": ("tax", "gst", "igst", "duties", "levies"),
            }
            for k, kws in kw_map.items():
                if k in fl:
                    sents = re.split(r"(?<=[.!?;])\s+", val)
                    for s in sents:
                        if any(w in s.lower() for w in kws):
                            return clip_clean(s, 145)
            return clip_clean(val, 145)

        def status_style(st: str):
            u = (st or "").upper()
            if u in ("MATCH", "RELATED"):
                return (0.87, 0.95, 0.89), (0.09, 0.42, 0.18), "Match" if u == "MATCH" else "Related"
            if u in ("MISMATCH", "MISSING", "EXTRA"):
                label = "Mismatch" if u == "MISMATCH" else ("Missing" if u == "MISSING" else "Extra")
                return (0.99, 0.89, 0.89), (0.70, 0.10, 0.10), label
            if u in ("REVIEW", "NEEDS_REVIEW", "NEEDS REVIEW", "NEEDS MANUAL REVIEW", "NOT AVAILABLE"):
                label = "Review" if "REVIEW" in u else "Not available"
                return (1.00, 0.96, 0.84), (0.64, 0.41, 0.02), label
            label = "Not specified" if "SPECIFIED" in u else "Context"
            return (0.92, 0.94, 0.97), (0.26, 0.34, 0.46), label

        def wrap_for_width(text: str, col_w: float, fontsize: float = 7.8) -> List[str]:
            """Word-wrap text using actual PyMuPDF glyph widths so uppercase/mixed lines never touch cell borders."""
            usable_w = max(24.0, col_w - 11.0)
            safe = pdf_safe(text)
            lines: List[str] = []
            for para in safe.split("\n"):
                words = para.strip().split()
                if not words:
                    lines.append("")
                    continue
                cur_line = words[0]
                for w in words[1:]:
                    cand = f"{cur_line} {w}"
                    if fitz.get_text_length(cand, fontname="helv", fontsize=fontsize) <= usable_w:
                        cur_line = cand
                    else:
                        lines.append(cur_line)
                        cur_line = w
                lines.append(cur_line)
            return lines or [""]

        def new_page_reset() -> float:
            nonlocal page
            page = doc.new_page(width=pw, height=ph)
            return margin

        def ensure_space(needed_h: float, cur_y: float) -> float:
            if cur_y + needed_h > footer_y - 10.0:
                return new_page_reset()
            return cur_y

        def draw_table_header(x0: float, y0: float, widths: List[float], headers: List[str], fontsize: float = 8.0) -> float:
            hdr_h = 19.0
            cx = x0
            for w, htxt in zip(widths, headers):
                page.draw_rect(fitz.Rect(cx, y0, cx + w, y0 + hdr_h), fill=c_navy, color=c_navy)
                page.insert_text(fitz.Point(cx + 5, y0 + 13.0), pdf_safe(htxt)[:45], color=(1, 1, 1), fontsize=fontsize, fontname="hebo")
                cx += w
            return y0 + hdr_h

        def draw_table(
            y_start: float,
            widths: List[float],
            headers: List[str],
            rows_data: List[Dict[str, Any]],
            fontsize: float = 7.6,
        ) -> float:
            y_cur = ensure_space(42.0, y_start)
            y_cur = draw_table_header(margin, y_cur, widths, headers, fontsize=8.0)
            line_step = fontsize * 1.32

            for r_idx, row in enumerate(rows_data):
                cells: List[str] = row["cells"]
                status_col_idx: Optional[int] = row.get("status_col_idx")
                status_raw: str = row.get("status_raw", "")
                bold_first: bool = row.get("bold_first", False)

                wrapped_cells = [wrap_for_width(c, w, fontsize) for c, w in zip(cells, widths)]
                max_lines = max(len(wc) for wc in wrapped_cells)
                row_h = max(18.0, max_lines * line_step + 8.0)

                if y_cur + row_h > footer_y - 10.0:
                    y_cur = new_page_reset()
                    y_cur = draw_table_header(margin, y_cur, widths, headers, fontsize=8.0)

                cx = margin
                default_fill = (1.0, 1.0, 1.0) if r_idx % 2 == 0 else c_zebra
                for c_idx, (w, w_lines) in enumerate(zip(widths, wrapped_cells)):
                    cell_fill = default_fill
                    txt_color = c_ink
                    fn = "hebo" if (c_idx == 0 and bold_first) else "helv"

                    if status_col_idx is not None and c_idx == status_col_idx:
                        s_bg, s_fg, _ = status_style(status_raw)
                        cell_fill = s_bg
                        txt_color = s_fg
                        fn = "hebo"

                    page.draw_rect(fitz.Rect(cx, y_cur, cx + w, y_cur + row_h), fill=cell_fill, color=c_border)
                    ty = y_cur + 11.5
                    for ln in w_lines:
                        page.insert_text(fitz.Point(cx + 5, ty), ln, color=txt_color, fontsize=fontsize, fontname=fn)
                        ty += line_step
                    cx += w
                y_cur += row_h
            return y_cur

        sr = report.structured_report
        if sr is None:
            # Minimal fallback if structured_report absent
            page.insert_text(fitz.Point(margin, margin + 18), pdf_safe(report.overall_status), fontsize=12, color=c_navy, fontname="hebo")
            pdf_bytes = doc.tobytes()
            doc.close()
            return pdf_bytes

        da, db = sr.document_a, sr.document_b
        # Derive clean header org name strictly from parsed document metadata (zero hardcoding)
        raw_org = db.buyer_name if db.buyer_name not in ("Not found", "Not available", "") else da.buyer_name
        if raw_org in ("Not found", "Not available", ""):
            raw_org = db.vendor_name if db.vendor_name not in ("Not found", "Not available", "") else sr.title
        raw_org = re.sub(r"^M/S\.?\s*", "", raw_org or "", flags=re.I).strip()
        org_banner = pdf_safe(raw_org).upper()[:46]

        doc_a_short = "Final Offer" if "offer" in da.detected_type.lower() else ("Requirement" if "requirement" in da.detected_type.lower() else da.detected_type)
        doc_b_short = "Purchase Order" if "purchase order" in db.detected_type.lower() else db.detected_type

        # 1. Executive Title & Accent Rule
        y = margin
        page.insert_text(fitz.Point(margin, y + 15), org_banner, color=c_navy, fontsize=17.5, fontname="hebo")
        page.insert_text(fitz.Point(margin, y + 30), pdf_safe(f"{doc_a_short} vs {doc_b_short} - Initial Comparison Report"), color=c_muted, fontsize=9.2, fontname="helv")
        page.draw_line(fitz.Point(margin, y + 36), fitz.Point(pw - margin, y + 36), color=c_navy, width=1.2)
        y += 43

        # 2. Compact 4-Column Bordered Metadata Grid
        meta_widths = [92.0, 175.0, 86.0, content_w - 92.0 - 175.0 - 86.0]
        meta_rows = [
            (doc_a_short, da.document_number if da.document_number not in ("Not found", "Not available") else da.document_name, "Offer / Doc A date", da.document_date),
            (doc_b_short, db.document_number if db.document_number not in ("Not found", "Not available") else db.document_name, "PO / Doc B date", db.document_date),
            ("Document length", f"Doc A: {da.page_count or '-'} pages | Doc B: {db.page_count or '-'} pages", "Review status", "Initial comparison"),
        ]
        for k1, v1, k2, v2 in meta_rows:
            rh = 18.0
            vals = [k1, clip_clean(v1, 46), k2, clip_clean(v2, 34)]
            cx = margin
            for idx_c, (w, txt) in enumerate(zip(meta_widths, vals)):
                is_lbl = (idx_c in (0, 2))
                page.draw_rect(fitz.Rect(cx, y, cx + w, y + rh), fill=c_slate_bg if is_lbl else (1, 1, 1), color=c_border)
                page.insert_text(fitz.Point(cx + 5, y + 12), pdf_safe(txt), fontsize=7.8, color=c_muted if is_lbl else c_ink, fontname="hebo" if is_lbl else "helv")
                cx += w
            y += rh
        y += 8

        # 3. Purpose Paragraph
        purpose_txt = (
            f"Purpose: Compare the supplied {da.document_name} ({da.detected_type}) and {db.document_name} ({db.detected_type}) "
            "for technical scope, commercial terms, and contractual conditions. This is an initial document review; "
            "items marked Review, Missing, or Not specified require verification against the complete contract set."
        )
        p_lines = wrap_for_width(purpose_txt, content_w, fontsize=8.0)
        for pl in p_lines:
            page.insert_text(fitz.Point(margin, y + 9), pl, fontsize=8.0, color=c_ink, fontname="helv")
            y += 10.6
        y += 6

        # 4. 3-Column Executive Status Callout Strip
        box_w = content_w / 3.0
        tech_matched = sum(1 for r in sr.technical_comparison if r.status.upper() in ("MATCH", "RELATED"))
        tech_issues = len(sr.technical_comparison) - tech_matched
        comm_mismatches = [r for r in sr.commercial_differences if r.status.upper() in ("MISMATCH", "MISSING")]

        cards = [
            (
                "TECHNICAL SCOPE",
                "Mostly aligned" if tech_matched >= tech_issues else "Attention required",
                (0.09, 0.42, 0.18) if tech_matched >= tech_issues else (0.70, 0.10, 0.10),
                f"{tech_matched} aligned/related and {tech_issues} item(s) flagged missing/review.",
            ),
            (
                "COMMERCIAL TERMS",
                f"{len(comm_mismatches)} difference(s) identified" if comm_mismatches else "Mostly aligned",
                (0.70, 0.10, 0.10) if comm_mismatches else (0.09, 0.42, 0.18),
                ", ".join(r.comparison_field.split(" & ")[0] for r in comm_mismatches[:4]) or "Key terms aligned.",
            ),
            (
                "PENDING ITEMS",
                f"{len(sr.unverified_information)} item(s) need verification",
                (0.64, 0.41, 0.02),
                ", ".join(u.topic.replace("Referenced Document: ", "") for u in sr.unverified_information[:4]) or "None pending.",
            ),
        ]
        card_wrapped = [wrap_for_width(c[3], box_w - 6, fontsize=7.4) for c in cards]
        card_h = max(48.0, 34.0 + max(len(cw) for cw in card_wrapped) * 9.8)
        cx = margin
        for (hdr, sub_h, sub_col, _), b_lines in zip(cards, card_wrapped):
            page.draw_rect(fitz.Rect(cx, y, cx + box_w, y + card_h), fill=c_slate_bg, color=c_border)
            page.insert_text(fitz.Point(cx + 7, y + 12), hdr, fontsize=7.2, color=c_muted, fontname="hebo")
            page.insert_text(fitz.Point(cx + 7, y + 23), pdf_safe(sub_h)[:32], fontsize=8.0, color=sub_col, fontname="hebo")
            ly = y + 34
            for bl in b_lines[:3]:
                page.insert_text(fitz.Point(cx + 7, ly), bl, fontsize=7.4, color=c_ink, fontname="helv")
                ly += 9.8
            cx += box_w
        y += card_h + 12

        def draw_section_heading(title: str, cur_y: float) -> float:
            # Keep heading + navy table header + at least the first row together (no orphaned table headers)
            cur_y = ensure_space(74.0, cur_y)
            page.insert_text(fitz.Point(margin, cur_y + 11), pdf_safe(title), fontsize=11.0, color=c_navy, fontname="hebo")
            return cur_y + 16.0

        def draw_source_ref_note(pages_a: List[Optional[int]], pages_b: List[Optional[int]], cur_y: float) -> float:
            pa = sorted({p for p in pages_a if p is not None})
            pb = sorted({p for p in pages_b if p is not None})
            pa_str = ", ".join(str(p) for p in pa) if pa else "-"
            pb_str = ", ".join(str(p) for p in pb) if pb else "-"
            note = f"Source references: {doc_a_short} page(s) {pa_str}; {doc_b_short} page(s) {pb_str}."
            cur_y = ensure_space(16.0, cur_y)
            page.insert_text(fitz.Point(margin, cur_y + 10), pdf_safe(note), fontsize=7.2, color=c_muted, fontname="helv")
            return cur_y + 18.0

        # SECTION 1 — Technical and item comparison
        if sr.technical_comparison:
            y = draw_section_heading("1. Technical and item comparison", y)
            s1_widths = [132.0, 165.0, 158.0, content_w - 132.0 - 165.0 - 158.0]
            s1_rows = []
            for row in sr.technical_comparison:
                clean_field = re.sub(r"^(?:Equipment / Supply Item|Deliverable|Drawings & Engineering)\s*[-–—]\s*", "", row.comparison_field).strip()
                _, _, label = status_style(row.status)
                s1_rows.append({
                    "cells": [
                        clip_clean(clean_field, 52),
                        clip_clean(row.doc_a_value, 130),
                        clip_clean(row.doc_b_value, 125),
                        label,
                    ],
                    "status_col_idx": 3,
                    "status_raw": row.status,
                })
            y = draw_table(y, s1_widths, ["Comparison field", doc_a_short, doc_b_short, "Initial result"], s1_rows, fontsize=7.5)
            y = draw_source_ref_note(
                [r.doc_a_page for r in sr.technical_comparison],
                [r.doc_b_page for r in sr.technical_comparison],
                y,
            )

        # SECTION 2 — Important commercial differences
        if sr.commercial_differences:
            y = draw_section_heading("2. Important commercial differences", y)
            s2_widths = [116.0, 174.0, 165.0, content_w - 116.0 - 174.0 - 165.0]
            s2_rows = []
            for row in sr.commercial_differences:
                _, _, label = status_style(row.status)
                s2_rows.append({
                    "cells": [
                        clip_clean(row.comparison_field, 44),
                        focus_relevant_clause(row.comparison_field, row.doc_a_value),
                        focus_relevant_clause(row.comparison_field, row.doc_b_value),
                        label,
                    ],
                    "status_col_idx": 3,
                    "status_raw": row.status,
                })
            y = draw_table(y, s2_widths, ["Field", doc_a_short, doc_b_short, "Finding"], s2_rows, fontsize=7.5)
            y = draw_source_ref_note(
                [r.doc_a_page for r in sr.commercial_differences],
                [r.doc_b_page for r in sr.commercial_differences],
                y,
            )

        # SECTION 3 — Additional contractual differences
        if sr.contractual_differences:
            y = draw_section_heading("3. Additional contractual differences", y)
            s3_widths = [122.0, 305.0, content_w - 122.0 - 305.0]
            s3_rows = []
            for idx, cl in enumerate(sr.contractual_differences, start=1):
                letter = chr(64 + idx) if idx <= 26 else str(idx)
                f_up = cl.finding.upper()
                if f_up == "MISMATCH":
                    action_txt = "Contractual difference"
                elif f_up == "NOT_SPECIFIED":
                    action_txt = "Commercial review required"
                elif f_up == "NOT_COMPARABLE":
                    action_txt = "Compliance policy note"
                elif "loi" in (cl.explanation + cl.doc_b_summary).lower():
                    action_txt = "LOI / review required"
                else:
                    action_txt = "Legal review required"

                obs_text = f"{doc_a_short}: {clip_clean(cl.doc_a_summary, 95)} | {doc_b_short}: {clip_clean(cl.doc_b_summary, 90)}"
                s3_rows.append({
                    "cells": [
                        f"{letter}. {clip_clean(cl.clause_title, 42)}",
                        obs_text,
                        action_txt,
                    ],
                    "bold_first": True,
                })
            y = draw_table(y, s3_widths, ["Topic", "Observation", "Action"], s3_rows, fontsize=7.5)
            y = draw_source_ref_note(
                [c.doc_a_page for c in sr.contractual_differences],
                [c.doc_b_page for c in sr.contractual_differences],
                y,
            )

        # SECTION 4 — Information not yet verifiable
        if sr.unverified_information:
            y = draw_section_heading("4. Information not yet verifiable", y)
            s4_widths = [180.0, content_w - 180.0]
            s4_rows = [
                {
                    "cells": [
                        clip_clean(u.topic, 56),
                        clip_clean(f"[{u.status}] {u.reason}", 135),
                    ],
                }
                for u in sr.unverified_information
            ]
            y = draw_table(y, s4_widths, ["Item", "Verification status"], s4_rows, fontsize=7.5)
            note_txt = "These items should be recorded as NOT AVAILABLE / NEEDS REVIEW. No missing prices, values, durations or contractual terms have been estimated."
            y = ensure_space(26.0, y + 4)
            for nl in wrap_for_width(note_txt, content_w, fontsize=7.6):
                page.insert_text(fitz.Point(margin, y + 10), nl, fontsize=7.6, color=c_ink, fontname="helv")
                y += 10.2
            y += 6

        # SECTION 5 — Overall initial status and recommended follow-up
        y = draw_section_heading("5. Overall initial status and recommended follow-up", y)
        follow_bullets: List[str] = []
        for r in sr.commercial_differences:
            if r.status.upper() in ("MISMATCH", "MISSING"):
                follow_bullets.append(f"Confirm and align {r.comparison_field}: {clip_clean(r.explanation, 105)}")
        for u in sr.unverified_information:
            if "Referenced Document" in u.topic or "Unit Prices" in u.topic or "Delivery" in u.topic:
                follow_bullets.append(f"Obtain/verify {u.topic}: {clip_clean(u.reason, 105)}")
        for cl in sr.contractual_differences:
            if cl.finding.upper() == "MISMATCH":
                follow_bullets.append(f"Resolve {cl.clause_title}: {clip_clean(cl.explanation, 105)}")
        for tr in sr.technical_comparison:
            if tr.status.upper() in ("MISSING", "REVIEW"):
                clean_tr_field = re.sub(r"^(?:Equipment / Supply Item|Deliverable|Drawings & Engineering)\s*[-–—]\s*", "", tr.comparison_field).strip()
                follow_bullets.append(f"Confirm {clean_tr_field}: {clip_clean(tr.explanation, 100)}")

        if not follow_bullets:
            follow_bullets = [
                sr.overall_initial_status.technical_scope_assessment,
                sr.overall_initial_status.commercial_terms_assessment,
                sr.overall_initial_status.pending_verification_assessment,
            ]

        for b_txt in follow_bullets[:8]:
            b_lines = wrap_for_width(b_txt, content_w - 14.0, fontsize=7.8)
            need_h = len(b_lines) * 10.5 + 3.0
            y = ensure_space(need_h, y)
            page.insert_text(fitz.Point(margin + 4, y + 9), "*", fontsize=8.0, color=c_navy, fontname="hebo")
            for bl in b_lines:
                page.insert_text(fitz.Point(margin + 14, y + 9), bl, fontsize=7.8, color=c_ink, fontname="helv")
                y += 10.5
            y += 2.0

        # Conclusion & Disclaimer Box
        y += 6.0
        st5 = sr.overall_initial_status
        conc_text = f"{st5.overall_conclusion} {report.disclaimer}"
        conc_lines = wrap_for_width(conc_text, content_w - 16.0, fontsize=7.8)
        conc_h = 22.0 + len(conc_lines) * 10.6 + 8.0
        y = ensure_space(conc_h + 6.0, y)
        page.draw_rect(fitz.Rect(margin, y, pw - margin, y + conc_h), fill=(0.93, 0.96, 0.99), color=c_navy)
        page.draw_rect(fitz.Rect(margin, y, margin + 3.5, y + conc_h), fill=c_navy)
        page.insert_text(fitz.Point(margin + 10, y + 14), "Conclusion", fontsize=9.2, color=c_navy, fontname="hebo")
        cy = y + 27
        for cl in conc_lines:
            page.insert_text(fitz.Point(margin + 10, cy), cl, fontsize=7.8, color=c_ink, fontname="helv")
            cy += 10.6

        # Running Footers across all generated pages
        total_pages = len(doc)
        footer_left = pdf_safe(f"{org_banner[:34]} | {doc_a_short.upper()} VS {doc_b_short.upper()} | {report.comparison_id}")
        for p_idx, pg in enumerate(doc, start=1):
            pg.draw_line(fitz.Point(margin, footer_y - 4), fitz.Point(pw - margin, footer_y - 4), color=c_border, width=0.6)
            pg.insert_text(fitz.Point(margin, footer_y + 8), footer_left, fontsize=7.2, color=c_muted, fontname="helv")
            pg.insert_text(fitz.Point(pw - margin - 52, footer_y + 8), f"Page {p_idx} of {total_pages}", fontsize=7.2, color=c_muted, fontname="helv")

        pdf_bytes = doc.tobytes()
        doc.close()
        return pdf_bytes
