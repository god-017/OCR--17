"""
Structure-Aware Document Classification & Semantic Segmentation Engine.
Executes 100% locally using PyMuPDF layout/table primitives, PaddleOCR PP-StructureV3
normalized outputs, deterministic clause/paragraph reconstruction, and optional local Ollama verification.

Core Principle:
UNDERSTAND DOCUMENTS FIRST — classify document role, reconstruct continuous paragraphs and numbered
clauses across lines & page boundaries, and categorize every segment before item/term extraction.
"""
import re
import uuid
import json
import logging
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import fitz  # PyMuPDF
import httpx

from app.schemas.ocr_schemas import NormalizedOCRResult, OCRTable
from app.schemas.po_schemas import DocumentClassification, DocumentSegment
from app.services.local_llm import local_llm_service

logger = logging.getLogger(__name__)


# Known section headings & category hints
SECTION_CATEGORY_RULES: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"^(?:exclusions?|scope\s+of\s+supply|scope|included|optional\s+items?)\b", re.I), "SCOPE_OF_SUPPLY"),
    (re.compile(r"^(?:payment\s+terms?|price|taxes?\s*(?:&|and)\s*duties|terms\s+of\s+payment|commercial\s+terms?|packing|order\s+cancellation)\b", re.I), "COMMERCIAL_TERMS"),
    (re.compile(r"^(?:delivery|transportation\s*(?:and|&)?\s*(?:transit\s+)?insurance|freight|dispatch|inspection\s+of\s+equipment)\b", re.I), "DELIVERY_TERMS"),
    (re.compile(r"^(?:warranty|warranty\s+and\s+post-acceptance|guarantee)\b", re.I), "WARRANTY_TERMS"),
    (re.compile(r"^(?:erection\s+charges?|installation|commissioning|training|acceptance\s+conditions?)\b", re.I), "INSTALLATION_COMMISSIONING"),
    (re.compile(r"^(?:force\s+majeure|disputes?\s*(?:&|and)?\s*jurisdiction|arbitration|intellectual\s+property|validity|general\s+condition|annexure|general\s+terms\s*(?:&|and)\s*conditions)\b", re.I), "CONTRACTUAL_CLAUSES"),
    (re.compile(r"^(?:machine\s+spec|equipment\s+spec|technical\s+spec|customer\s+spec|design\s+basis|process\s+parameters|specifications?)\b", re.I), "TECHNICAL_SPECIFICATION"),
    (re.compile(r"^(?:painting\s+and\s+finishing|make)\b", re.I), "TECHNICAL_SPECIFICATION"),
]

# Standalone heading detector patterns
EXPLICIT_HEADING_PATTERNS = [
    re.compile(r"^(?:TERMS\s+AND\s+CONDITIONS|EXCLUSIONS|PURCHASE\s+ORDER|REQUIREMENT\s+DOCUMENT)\b", re.I),
    re.compile(r"^(?:Scope|Make|Price|Payment\s+Terms|Delivery|Taxes\s+and\s+Duties|Acceptance\s+Conditions|Erection\s+charges|Order\s+Cancellation|Painting\s+and\s+Finishing|Warranty|Force\s+Majeure|Disputes\s*&?\s*Jurisdiction|Intellectual\s+Property(?:\s*\(IP\))?\s*Rights|Validity|General\s+Condition)\s*:?$", re.I),
    re.compile(r"^(?:Transportation\s+and\s+transit\s+insurance|Inspection\s+of\s+Equipment/Items)\s*:?$", re.I),
    re.compile(r"^Annexure\s*[–-]\s*General\s+Terms", re.I),
    re.compile(r"^[AB]\s*\)\s*General\s+Terms\s*&?\s*Conditions", re.I),
]

BARE_CLAUSE_NUM_RE = re.compile(r"^\s*(?:(\d{1,2})\s*[\.\)]|([a-zA-Z])\s*[\.\)]|\(([a-zA-Z0-9]{1,3})\))\s*$")
LEADING_CLAUSE_RE = re.compile(r"^\s*(?:(\d{1,2})\s*[\.\)]|([a-zA-Z])\s*[\.\)]|\(([a-zA-Z0-9]{1,3})\))\s+(.+)$", re.DOTALL)


@dataclass
class RawPageData:
    page_number: int
    raw_text: str
    tables: List[OCRTable] = field(default_factory=list)
    table_bboxes: List[Tuple[float, float, float, float]] = field(default_factory=list)
    prose_blocks: List[Tuple[float, float, float, float, str]] = field(default_factory=list)  # (x0,y0,x1,y1,text)
    confidence: float = 0.95
    is_scanned: bool = False


def clean_cell_text(text: str) -> str:
    """Normalize internal whitespace in table cells while fixing missing spaces before units/numbers."""
    if not text:
        return ""
    s = " ".join(str(text).split())
    return s.strip()


def _extract_borderless_table_from_words(
    page: fitz.Page,
) -> Tuple[Optional[OCRTable], Optional[Tuple[float, float, float, float]]]:
    """
    Detect borderless ERP/PO line-item tables using word header coordinates
    (e.g. 'Sl. No. | MATERIAL | UOM | QUANTITY | RATE | VALUE | DELIVERY SCHEDULE')
    when PyMuPDF `find_tables()` finds no grid borders.
    """
    words = page.get_text("words") or []
    if not words:
        return None, None

    # Group words into visual rows (8px band for wrapped headers like Sl.\nNo. or DLY QTY)
    by_y: Dict[int, List[tuple]] = defaultdict(list)
    for w in words:
        by_y[round(w[1] / 6.0) * 6].append(w)

    y_keys = sorted(by_y.keys())
    header_y: Optional[float] = None
    header_words: List[tuple] = []

    for idx, yk in enumerate(y_keys):
        row_ws = sorted(by_y[yk], key=lambda x: x[0])
        row_txt = " ".join(w[4].lower() for w in row_ws)
        # Reject long prose sentences, numbered clauses, and non-table paragraphs
        if len(row_ws) > 10 or len(row_txt) > 90:
            continue
        if re.match(r"^\s*\d{1,2}\s*[\.\)]", row_txt):
            continue
        if any(pw in row_txt.split() for pw in ("shall", "must", "will", "unless", "should", "against", "supplied")):
            continue
        has_desc = any(w[4].lower().rstrip(".:") in ("material", "item", "description", "particular", "particulars") for w in row_ws)
        has_num = any(w[4].lower().rstrip(".:") in ("quantity", "qty", "uom", "rate", "price") for w in row_ws)
        if has_desc and has_num:
            header_y = yk
            # Merge adjacent band within 14px (for two-line headers like Sl. No. / DLY DATE)
            band = [w for yk2 in y_keys if abs(yk2 - yk) <= 14 for w in by_y[yk2]]
            header_words = sorted(band, key=lambda x: (x[0], x[1]))
            break

    if header_y is None or not header_words:
        return None, None

    # Locate key column x-starts from header tokens
    col_defs: List[Tuple[str, float]] = []
    # Map logical columns in left-to-right order
    tokens_by_text = [(w[4].lower(), float(w[0])) for w in header_words]
    find_x = lambda *keys: min((x for t, x in tokens_by_text if any(k in t for k in keys)), default=None)

    x_sl = find_x("sl.", "s.no", "sno")
    x_desc = find_x("material", "item", "description", "particular")
    x_uom = find_x("uom", "unit")
    x_qty = find_x("quantity", "qty")
    x_rate = find_x("rate", "price")
    x_val = find_x("value", "amount")
    x_dly = find_x("dly", "delivery")

    # Need at least description and qty/rate column
    if x_desc is None or (x_qty is None and x_rate is None):
        return None, None

    # Build ordered column boundaries
    raw_cols: List[Tuple[str, float]] = []
    if x_sl is not None:
        raw_cols.append(("Sl. No.", x_sl))
    raw_cols.append(("Item Description", x_desc))
    if x_uom is not None:
        raw_cols.append(("UOM", x_uom))
    if x_qty is not None and x_qty > x_desc + 20:
        raw_cols.append(("Quantity", x_qty))
    if x_rate is not None:
        raw_cols.append(("Rate", x_rate))
    if x_val is not None:
        raw_cols.append(("Value", x_val))
    # Handle split DLY QTY / DLY DATE vs single Delivery column
    dly_dates_x = [x for t, x in tokens_by_text if t == "date"]
    if dly_dates_x and x_dly is not None:
        raw_cols.append(("Dly Qty", x_dly))
        raw_cols.append(("Delivery Date", min(dly_dates_x)))
    elif x_dly is not None:
        raw_cols.append(("Delivery Date", x_dly))

    raw_cols.sort(key=lambda c: c[1])
    # Compute midpoint / left-margin boundaries between columns
    bounds: List[Tuple[str, float, float]] = []
    for ci, (cname, cx) in enumerate(raw_cols):
        if ci == 0:
            left = 0.0
        else:
            prev_cx = raw_cols[ci - 1][1]
            # Give Item Description slightly more room on left & right before narrow UOM/Rate columns
            left = (prev_cx + cx) / 2.0
            if raw_cols[ci - 1][0] == "Sl. No.":
                left = max(cx - 45.0, prev_cx + 15.0)
            elif cname == "UOM":
                left = cx - 22.0
            elif cname in ("Quantity", "Rate", "Value"):
                left = cx - 20.0
            elif cname == "Delivery Date" and ci > 0 and raw_cols[ci - 1][0] == "Dly Qty":
                left = cx - 20.0
        right = 9999.0  # overwritten next iteration
        if bounds:
            prev_name, prev_l, _ = bounds[-1]
            bounds[-1] = (prev_name, prev_l, left)
        bounds.append((cname, left, right))

    header_bottom = max(w[3] for w in header_words) + 2.0
    end_y = float(page.rect.height) - 40.0
    stop_markers = ("value total", "grand total", "total amount", "value in words", "fob", "terms of payment", "note to vendor")

    body_words = [w for w in words if w[1] > header_bottom]
    body_by_y: Dict[int, List[tuple]] = defaultdict(list)
    for w in body_words:
        body_by_y[round(w[1] / 5.0) * 5].append(w)

    table_end_y = header_bottom
    table_lines: List[Dict[str, str]] = []
    for yk in sorted(body_by_y.keys()):
        ws = sorted(body_by_y[yk], key=lambda x: x[0])
        line_low = " ".join(w[4].lower() for w in ws)
        if any(m in line_low for m in stop_markers):
            break
        table_end_y = max(table_end_y, max(w[3] for w in ws) + 2.0)
        row_dict: Dict[str, List[str]] = {cname: [] for cname, _, _ in bounds}
        for w in ws:
            wx = (w[0] + w[2]) / 2.0
            for cname, lb, rb in bounds:
                if lb <= wx < rb:
                    row_dict[cname].append(w[4])
                    break
        table_lines.append({k: " ".join(v).strip() for k, v in row_dict.items()})

    if not table_lines:
        return None, None

    # Merge multi-line descriptions into a single logical item row (starting when Sl. No. appears or anchored row)
    merged_rows: List[Dict[str, str]] = []
    has_sl_col = any(c[0] == "Sl. No." for c in bounds)
    if has_sl_col:
        # Check if multiple non-empty lines form a single item block (e.g. Sl. No. '1' sits vertically centered)
        sl_positions = [idx for idx, r in enumerate(table_lines) if r.get("Sl. No.", "").isdigit()]
        if len(sl_positions) <= 1:
            combined: Dict[str, str] = {cname: "" for cname, _, _ in bounds}
            for cname, _, _ in bounds:
                parts = [r[cname] for r in table_lines if r.get(cname)]
                combined[cname] = " ".join(parts).strip()
            if any(combined.values()):
                merged_rows.append(combined)
        else:
            curr: Optional[Dict[str, str]] = None
            for r in table_lines:
                if r.get("Sl. No.", "").isdigit():
                    if curr:
                        merged_rows.append(curr)
                    curr = dict(r)
                elif curr:
                    for cname, _, _ in bounds:
                        if r.get(cname):
                            curr[cname] = (curr.get(cname, "") + " " + r[cname]).strip()
            if curr:
                merged_rows.append(curr)
    else:
        for r in table_lines:
            if any(r.values()):
                merged_rows.append(r)

    if not merged_rows:
        return None, None

    headers = [c[0] for c in bounds]
    rows_matrix = [headers] + [[mr.get(h, "") for h in headers] for mr in merged_rows]
    bbox = (0.0, float(header_y) - 4.0, float(page.rect.width), table_end_y)
    return OCRTable(table_id=0, rows=rows_matrix, columns=headers, cells=[], html=None), bbox


def extract_digital_pdf_page(page: fitz.Page, page_num: int) -> RawPageData:
    """
    Extract both native PyMuPDF tables (with clean word spacing from clip rects),
    borderless ERP/PO tables when bordered grids are absent,
    and non-table prose blocks (splitting side-by-side 2-column footer KV forms cleanly).
    """
    tables: List[OCRTable] = []
    table_bboxes: List[Tuple[float, float, float, float]] = []

    try:
        found = page.find_tables()
        if found and found.tables:
            for t_idx, tbl in enumerate(found.tables):
                tb = tuple(float(v) for v in tbl.bbox)
                table_bboxes.append(tb)

                raw_rows = tbl.extract() or []
                clean_rows: List[List[str]] = []
                tbl_row_objs = getattr(tbl, "rows", None) or []
                for r_idx, raw_row in enumerate(raw_rows):
                    row_cells_text: List[str] = []
                    row_bboxes = tbl_row_objs[r_idx].cells if r_idx < len(tbl_row_objs) else []
                    for c_idx, cell_val in enumerate(raw_row):
                        cell_str = ""
                        if c_idx < len(row_bboxes) and row_bboxes[c_idx] is not None:
                            try:
                                c_rect = fitz.Rect(row_bboxes[c_idx])
                                words = page.get_text("words", clip=c_rect)
                                if words:
                                    words.sort(key=lambda w: (round(w[1] / 5.0) * 5, w[0]))
                                    cell_str = " ".join(w[4] for w in words).strip()
                            except Exception:
                                cell_str = ""
                        if not cell_str and cell_val:
                            cell_str = clean_cell_text(str(cell_val))
                        row_cells_text.append(cell_str)
                    if any(row_cells_text):
                        clean_rows.append(row_cells_text)

                if clean_rows:
                    tables.append(
                        OCRTable(
                            table_id=t_idx,
                            rows=clean_rows,
                            columns=clean_rows[0] if clean_rows else [],
                            cells=[],
                            html=None,
                        )
                    )
    except Exception as exc:
        logger.debug(f"PyMuPDF find_tables note on page {page_num}: {exc}")

    # Borderless PO table fallback (handles ERP Purchase Orders without gridlines)
    if not tables:
        b_tbl, b_box = _extract_borderless_table_from_words(page)
        if b_tbl and b_box:
            tables.append(b_tbl)
            table_bboxes.append(b_box)

    # Extract prose blocks (outside detected tables); when a borderless PO table exists,
    # also cleanly split lower two-column KV footer fields by horizontal zone (left vs right column).
    prose_blocks: List[Tuple[float, float, float, float, str]] = []
    try:
        blocks = page.get_text("blocks") or []
        blocks.sort(key=lambda b: (round(b[1] / 5.0) * 5, b[0]))
        mid_x = float(page.rect.width) * 0.51
        footer_kv_top: Optional[float] = None
        if table_bboxes and len(tables) == 1:
            # Check if lower area below table contains side-by-side PO metadata fields
            below_y = table_bboxes[0][3]
            if any(b[1] >= below_y - 2 and any(k in b[4].lower() for k in ("terms of payment", "fob", "freight", "carrier", "insurance by", "note to vendor")) for b in blocks if len(b) >= 5):
                footer_kv_top = below_y

        if footer_kv_top is not None:
            # 1. Header lines above table (split left Buyer/Vendor vs right Order/Ref cleanly)
            top_words = page.get_text("words", clip=fitz.Rect(0, 0, page.rect.width, table_bboxes[0][1] - 2)) or []
            for sx0, sx1 in ((0.0, mid_x - 10.0), (mid_x - 10.0, float(page.rect.width))):
                sws = [w for w in top_words if sx0 <= w[0] < sx1]
                if sws:
                    by_y_h: Dict[int, List[tuple]] = defaultdict(list)
                    for w in sws:
                        by_y_h[round(w[1] / 6.0) * 6].append(w)
                    h_lines = [" ".join(x[4] for x in sorted(by_y_h[yk], key=lambda t: t[0])) for yk in sorted(by_y_h.keys())]
                    prose_blocks.append((sx0, 0.0, sx1, float(table_bboxes[0][1]), "\n".join(h_lines)))

            # 2. Cleanly reconstruct Left vs Right Column KV pairs in the PO footer zone (labels x < cut, values x >= cut)
            footer_bottom = float(page.rect.height) - 65.0
            kv_words = page.get_text("words", clip=fitz.Rect(0, footer_kv_top - 2, page.rect.width, footer_bottom)) or []
            for side_name, col_words in (
                ("left", [w for w in kv_words if w[0] < mid_x - 5]),
                ("right", [w for w in kv_words if w[0] >= mid_x - 5]),
            ):
                if col_words:
                    key_x_cut = 165.0 if side_name == "left" else 415.0
                    c_lines: Dict[int, List[tuple]] = defaultdict(list)
                    for w in col_words:
                        c_lines[round(w[1] / 5.0) * 5].append(w)
                    label_rows: List[Tuple[float, str]] = []
                    for yk in sorted(c_lines.keys()):
                        lws = sorted(c_lines[yk], key=lambda x: x[0])
                        lbl = " ".join(w[4] for w in lws if w[0] < key_x_cut).strip()
                        if lbl and not any(lbl.lower().startswith(v) for v in ("value total", "igst", "grand total", "value in words")):
                            label_rows.append((float(yk), lbl))

                    kv_out: List[str] = []
                    for li, (ly, lbl_txt) in enumerate(label_rows):
                        y_min = ly - 10.0
                        y_max = (label_rows[li + 1][0] - 8.0) if li + 1 < len(label_rows) else footer_bottom
                        val_ws = [w for w in col_words if w[0] >= key_x_cut and y_min <= w[1] < y_max]
                        val_ws.sort(key=lambda w: (round(w[1] / 5.0) * 5, w[0]))
                        val_txt = " ".join(w[4] for w in val_ws).strip()
                        kv_out.append(f"{lbl_txt} {val_txt}".strip())
                    if kv_out:
                        prose_blocks.append((0.0 if side_name == "left" else mid_x, footer_kv_top, mid_x if side_name == "left" else float(page.rect.width), footer_bottom, "\n".join(kv_out)))
        else:
            # Pair left-column clause numbers ('1)', '12)') directly with paragraph lines via visual word rows!
            all_words = page.get_text("words") or []
            outside_words = []
            for w in all_words:
                wx = (float(w[0]) + float(w[2])) / 2.0
                wy = (float(w[1]) + float(w[3])) / 2.0
                if not any(tb[0] - 2 <= wx <= tb[2] + 2 and tb[1] - 2 <= wy <= tb[3] + 2 for tb in table_bboxes):
                    outside_words.append(w)
            by_y_p: Dict[int, List[tuple]] = defaultdict(list)
            for w in outside_words:
                by_y_p[round(w[1] / 6.0) * 6].append(w)
            row_lines = [
                " ".join(x[4] for x in sorted(by_y_p[yk], key=lambda t: t[0]))
                for yk in sorted(by_y_p.keys())
            ]
            if row_lines:
                prose_blocks.append((0.0, 0.0, float(page.rect.width), float(page.rect.height), "\n".join(row_lines)))
    except Exception:
        pass

    raw_text = page.get_text("text") or ""
    return RawPageData(
        page_number=page_num,
        raw_text=raw_text,
        tables=tables,
        table_bboxes=table_bboxes,
        prose_blocks=prose_blocks,
        confidence=1.0,
        is_scanned=False,
    )


def _strip_running_headers_and_footers(pages: List[RawPageData]) -> Dict[int, List[str]]:
    """
    Remove repeated running headers/footers across pages (e.g., GST banners, company addresses, Page X of Y)
    so cross-page sentences reconstruct seamlessly.
    """
    page_lines_raw: Dict[int, List[str]] = {}
    line_freq: Counter = Counter()

    for p in pages:
        lines: List[str] = []
        if p.prose_blocks:
            for _x0, _y0, _x1, _y1, btext in p.prose_blocks:
                for ln in btext.splitlines():
                    s = " ".join(ln.split()).strip()
                    if s:
                        lines.append(s)
        else:
            for ln in p.raw_text.splitlines():
                s = " ".join(ln.split()).strip()
                if s:
                    lines.append(s)
        page_lines_raw[p.page_number] = lines
        for unique_ln in set(lines):
            line_freq[unique_ln] += 1

    min_repeat = max(2, len(pages) // 2) if len(pages) >= 3 else 999
    filtered_pages: Dict[int, List[str]] = {}
    page_marker_re = re.compile(r"^(?:Page\s+\d+\s+of\s+\d+|\*{2,}|_{3,}|-{3,}|GST\s*NO\s*:.*)$", re.I)

    for p_num, lines in page_lines_raw.items():
        clean_lines: List[str] = []
        for idx, ln in enumerate(lines):
            if page_marker_re.match(ln):
                continue
            # Remove lines that repeat identically across >= half of pages (or >= 2 pages in top/bottom 5 lines)
            is_edge = (idx < 5 or idx >= len(lines) - 4)
            if line_freq[ln] >= min_repeat or (len(pages) >= 2 and is_edge and line_freq[ln] >= 2 and len(ln) > 15):
                # Keep real content lines if they are clause numbers
                if not LEADING_CLAUSE_RE.match(ln):
                    continue
            clean_lines.append(ln)
        filtered_pages[p_num] = clean_lines

    return filtered_pages


def _is_heading_line(line: str) -> bool:
    s = line.strip()
    if not s or len(s) > 75:
        return False
    for pat in EXPLICIT_HEADING_PATTERNS:
        if pat.match(s):
            return True
    # Short header ending with ':' containing no digits like quantities
    if s.endswith(":") and len(s.split()) <= 6 and not re.search(r"\d{2,}", s):
        return True
    return False


def _infer_segment_category(text: str, heading: Optional[str]) -> str:
    """Classify a reconstructed paragraph/clause into its domain category (A..H)."""
    low_t = text.lower()
    low_h = (heading or "").lower()

    # Explicit procurement line items (with Qty/Rate/Spec columns) belong to TECHNICAL_ITEM even if they mention a delivery date
    if re.search(r"\bQty\s*[:#-]\s*\d+", text, re.I) or (re.search(r"\bRate\s*[:#-]\s*\d+", text, re.I) and "|" in text):
        return "TECHNICAL_ITEM"

    # Check explicit heading context first
    if heading:
        for pat, cat in SECTION_CATEGORY_RULES:
            if pat.search(heading.strip()):
                # Within Annexures, override specific clauses that govern Delivery, Packing, Price, Jurisdiction
                if cat == "CONTRACTUAL_CLAUSES":
                    if any(k in low_t for k in ("delayed delivery", "penalty at the rate", "delivery dates as on the purchase order")):
                        return "DELIVERY_TERMS"
                    if any(k in low_t for k in ("carriage or packing", "packing material", "no variation in prices")):
                        return "COMMERCIAL_TERMS"
                    if any(k in low_t for k in ("jurisdiction", "court", "arbitration")):
                        return "CONTRACTUAL_CLAUSES"
                if "acceptance conditions" in low_h and "warranty" in low_t:
                    return "WARRANTY_TERMS"
                if cat == "SCOPE_OF_SUPPLY" and any(k in low_t for k in ("erection", "commissioning")) and "exclusion" not in low_h:
                    return "INSTALLATION_COMMISSIONING"
                return cat

    # Lexical semantic fallback when no active section heading applies
    # Address / Registration headers must not trigger tax-clause misclassification
    if any(k in low_t for k in ("gst no", "pan no", "cin no", "order no.", "ref num", "vendor name", "customer name", "authorised signatory", "thanking you")):
        return "HEADER_METADATA"
    if any(k in low_t for k in ("warranty", "guarantee", "defective parts", "rubber seals", "maker's warranty")):
        return "WARRANTY_TERMS"
    if any(k in low_t for k in ("payment terms", "terms of payment", "advance bank guarantee", "proforma invoice", "packing charges", "raw material cost", "sales tax", "igst", "levies", "gst returns", "cancellation charges", "forfeiture of", "overdue payment")):
        return "COMMERCIAL_TERMS"
    if any(k in low_t for k in ("ex-works", "ex works", "delivery", "dispatch", "transit insurance", "transportation", "carrier", "freight", "delayed delivery", "liquidated damages", "penalty at the rate")):
        return "DELIVERY_TERMS"
    if any(k in low_t for k in ("erection", "installation", "commissioning", "acceptance meeting", "acceptance stamp", "deemed accepted", "boarding and lodging")):
        return "INSTALLATION_COMMISSIONING"
    if any(k in low_t for k in ("foundation and civil", "steel work", "first fill of lubricants", "unloading arrangement", "casual labour", "excludes the items")):
        return "SCOPE_OF_SUPPLY"
    if any(k in low_t for k in ("arbitration", "jurisdiction", "court", "force majeure", "amicable consultation", "intellectual property", "confidential", "indemnify", "limitation of liability", "consequential loss", "vigil mechanism", "whistle blower", "child labor", "bribery", "environmental laws", "esi/", "pf/", "code of conduct", "msme")):
        return "CONTRACTUAL_CLAUSES"
    return "OTHER"


def _extract_structured_clause_facts(category: str, text: str, heading: Optional[str], clause_num: Optional[str]) -> Dict[str, Any]:
    """Parse safe, deterministic structured attributes inside non-item clauses without inventing quantities."""
    facts: Dict[str, Any] = {}
    low = text.lower()
    if clause_num:
        facts["clause_number"] = clause_num
    if heading and "exclusion" in heading.lower():
        facts["is_exclusion"] = True

    if category == "WARRANTY_TERMS":
        m_mon = re.search(r"(\d+|twelve|twenty[- ]four|eighteen)\s+months?", low)
        if m_mon:
            word_map = {"twelve": 12, "eighteen": 18, "twenty-four": 24, "twenty four": 24}
            val = m_mon.group(1)
            facts["duration_months"] = word_map.get(val, int(val) if val.isdigit() else val)
        if "dispatch" in low:
            facts["commencement"] = "date of dispatch"
        elif "acceptance" in low or "delivery" in low:
            facts["commencement"] = "delivery or acceptance"
        if "not valid for" in low or "excludes" in low:
            facts["contains_exclusions"] = True

    elif category == "COMMERCIAL_TERMS":
        pcts = re.findall(r"(\d+(?:\.\d+)?)\s*%", text)
        if pcts:
            facts["percentages"] = [float(p) for p in pcts]
        if "packing" in low:
            facts["topic"] = "packing"
        elif "fluctuation" in low or "variation in prices" in low or "escalation" in low:
            facts["topic"] = "price_variation"
        elif "payment" in low or "abg" in low or "bank guarantee" in low or "pbg" in low:
            facts["topic"] = "payment_terms"
        elif "gst" in low or "tax" in low or "levies" in low or "vat" in low:
            facts["topic"] = "taxes"
        elif "cancellation" in low or "termination" in low:
            facts["topic"] = "cancellation"
        elif "validity" in low or "valid for" in low:
            facts["topic"] = "validity"
        elif "discount" in low:
            facts["topic"] = "discount"

    elif category == "DELIVERY_TERMS":
        w_m = re.search(r"(\d+)\s+weeks?", low)
        if w_m:
            facts["duration_weeks"] = int(w_m.group(1))
        d_m = re.search(r"(\d+)\s+days?", low)
        if d_m and "weeks" not in low and "notice" not in low:
            facts["duration_days"] = int(d_m.group(1))
        exw_m = re.search(r"(ex[-\s]*works[^,.;\n]{0,40}|fob\s*[:#-]?\s*[^,.;\n]{2,40}|cif\s+[^,.;\n]{2,40}|ddp\s+[^,.;\n]{2,40}|ex\s*[-–]\s*[a-z0-9\s]{2,25}works)", text, re.I)
        if exw_m:
            facts["delivery_basis"] = " ".join(exw_m.group(1).split()).strip()
        if "penalty" in low or "liquidated damages" in low:
            facts["penalty_pcts"] = [float(p) for p in re.findall(r"(\d+(?:\.\d+)?)\s*%", text)]

    elif category == "CONTRACTUAL_CLAUSES":
        d_m = re.search(r"(?:\((\d+)\)|(\d+))\s+days?", low)
        if d_m:
            facts["contractual_duration_days"] = int(d_m.group(1) or d_m.group(2))
        if "arbitration" in low:
            facts["dispute_mode"] = "Arbitration"
        elif "court" in low and "jurisdiction" in low:
            facts["dispute_mode"] = "Court Jurisdiction"
        city_m = re.search(r"(?:venue.*?at|subject\s+to|jurisdiction\s+of)\s+([A-Za-z]+)", text, re.I)
        if city_m:
            facts["jurisdiction_city"] = city_m.group(1).strip().title()
        if "force majeure" in low:
            facts["clause_topic"] = "force_majeure"
        elif "arbitration" in low or "jurisdiction" in low:
            facts["clause_topic"] = "dispute_jurisdiction"
        elif "intellectual property" in low or "confidential" in low:
            facts["clause_topic"] = "ip_confidentiality"
        elif "cancellation" in low or "termination" in low:
            facts["clause_topic"] = "cancellation"
        elif "validity" in low or "valid for" in low:
            facts["clause_topic"] = "validity"
        else:
            facts["clause_topic"] = "compliance_or_general"

    return facts


def reconstruct_paragraphs_and_segments(pages: List[RawPageData]) -> List[DocumentSegment]:
    """
    Reconstruct logical paragraphs & numbered clauses across wrapped lines and page boundaries.
    Guarantees:
    - Bare clause markers ('2.', '17)') attach to their body text.
    - Cross-page broken sentences merge into a single segment with source_page & end_page.
    - Section headings cascade cleanly across pages until superseded.
    - Duplicate lines are eliminated.
    """
    filtered_by_page = _strip_running_headers_and_footers(pages)

    # First build intra-page logical paragraphs/clauses
    raw_paras: List[Dict[str, Any]] = []
    current_heading: Optional[str] = None

    for p_num in sorted(filtered_by_page.keys()):
        lines = filtered_by_page[p_num]
        i = 0
        pending_clause_num: Optional[str] = None
        buf: List[str] = []
        active_clause_num: Optional[str] = None
        active_heading: Optional[str] = current_heading

        def _flush_buf() -> None:
            nonlocal buf, active_clause_num, active_heading
            if buf:
                joined = " ".join(buf).strip()
                joined = re.sub(r"\s+", " ", joined)
                raw_paras.append({
                    "text": joined,
                    "source_page": p_num,
                    "end_page": p_num,
                    "section_heading": active_heading,
                    "clause_number": active_clause_num,
                })
                buf = []
                active_clause_num = None

        while i < len(lines):
            ln = lines[i].strip()
            i += 1
            if not ln:
                continue

            # Check bare clause number (e.g. "2." or "17)")
            bare_m = BARE_CLAUSE_NUM_RE.match(ln)
            if bare_m:
                _flush_buf()
                pending_clause_num = (bare_m.group(1) or bare_m.group(2) or bare_m.group(3) or "").strip()
                continue

            # Check standalone heading
            if _is_heading_line(ln) and not pending_clause_num:
                _flush_buf()
                current_heading = ln.rstrip(":").strip()
                active_heading = current_heading
                continue

            # Check leading numbered clause with text on same line
            lead_m = LEADING_CLAUSE_RE.match(ln)
            if lead_m:
                _flush_buf()
                c_num = (lead_m.group(1) or lead_m.group(2) or lead_m.group(3) or "").strip()
                active_clause_num = c_num
                active_heading = current_heading
                buf.append(ln)
                pending_clause_num = None
                continue

            # If preceded by bare clause number line, start clause with that marker!
            if pending_clause_num:
                _flush_buf()
                active_clause_num = pending_clause_num
                active_heading = current_heading
                buf.append(f"{pending_clause_num}. {ln}")
                pending_clause_num = None
                continue

            # Flush single KV metadata lines (e.g. "FOB : ...", "Terms of Payment : ...", "Note to Vendor : ...") immediately
            if re.match(r"^(?:FOB|Carrier|Terms\s+of\s+Payment|Note\s+to\s+Vendor|Insurance\s+By|Mode\s+of\s+Delivery|Freight|ORDER\s*NO|Ref\s*Num)\s*:", ln, re.I):
                _flush_buf()
                buf.append(ln)
                _flush_buf()
                continue

            # Start or continue current paragraph
            active_heading = current_heading
            buf.append(ln)

            # Flush if line clearly ends a sentence AND next line looks like a fresh heading/clause/short sentence break
            if ln.endswith((".", "!", "?")) and i < len(lines):
                nxt = lines[i].strip()
                if _is_heading_line(nxt) or BARE_CLAUSE_NUM_RE.match(nxt) or LEADING_CLAUSE_RE.match(nxt):
                    _flush_buf()
                elif active_clause_num is None and len(" ".join(buf)) > 140:
                    _flush_buf()

        _flush_buf()

    # Cross-page sentence stitching pass
    stitched: List[Dict[str, Any]] = []
    for para in raw_paras:
        if stitched:
            prev = stitched[-1]
            same_or_adj_page = (para["source_page"] == prev["end_page"] + 1)
            prev_text = prev["text"].rstrip()
            curr_text = para["text"].lstrip()

            prev_unterminated = bool(prev_text) and prev_text[-1] not in ".!?:;"
            curr_continues = bool(curr_text) and (curr_text[0].islower() or curr_text.startswith(("(", "and ", "or ", "to ", "not ")))
            not_new_clause = (para["clause_number"] is None)

            if same_or_adj_page and prev_unterminated and curr_continues and not_new_clause:
                prev["text"] = f"{prev_text} {curr_text}"
                prev["end_page"] = para["end_page"]
                continue

        stitched.append(para)

    # Deduplicate and build typed DocumentSegment list
    segments: List[DocumentSegment] = []
    seen_hashes = set()

    for idx, p in enumerate(stitched):
        txt = p["text"].strip()
        if len(txt) < 4:
            continue
        norm_key = re.sub(r"\W+", "", txt.lower())[:160]
        if norm_key in seen_hashes:
            continue
        seen_hashes.add(norm_key)

        cat = _infer_segment_category(txt, p.get("section_heading"))
        facts = _extract_structured_clause_facts(cat, txt, p.get("section_heading"), p.get("clause_number"))

        segments.append(
            DocumentSegment(
                segment_id=f"seg_{idx+1}_{uuid.uuid4().hex[:6]}",
                category=cat,
                section_heading=p.get("section_heading"),
                clause_number=p.get("clause_number"),
                text=txt,
                source_page=p["source_page"],
                end_page=p["end_page"] if p["end_page"] != p["source_page"] else None,
                confidence=0.95,
                structured_fields=facts,
            )
        )

    return segments


async def classify_document(
    full_text: str,
    filename: str,
    upload_label: str,
    use_ollama: bool = True,
) -> DocumentClassification:
    """
    Detect true document type from document content and structure (not blindly from upload slot).
    Preserves upload_label and flags requires_confirmation when confidence < 0.70.
    """
    low = full_text.lower()
    fname_low = filename.lower()
    signals: List[str] = []

    scores: Dict[str, float] = {
        "Purchase Order": 0.0,
        "Vendor Quotation / Final Offer": 0.0,
        "Internal Requirement Document": 0.0,
        "Technical Specification": 0.0,
        "Bill of Materials": 0.0,
        "Proforma Invoice": 0.0,
        "Commercial Agreement": 0.0,
        "General Terms and Conditions": 0.0,
    }

    # Purchase Order signals (match heading/form usage, not incidental prose like "purchase order based on this quotation")
    if re.search(r"(?:^|\n)\s*PURCHASE\s+ORDER\b", full_text, re.I) or ("purchase order" in low and "our offer" not in low and "based on this quotation" not in low):
        scores["Purchase Order"] += 0.45
        signals.append("Contains 'PURCHASE ORDER' header")
    if re.search(r"\border\s*no\.?\s*[:#-]?\s*\d+", low) or "dly qty" in low or "dly date" in low:
        scores["Purchase Order"] += 0.30
        signals.append("Contains PO ORDER NO / DLY QTY / DLY DATE schedule")
    if "ship to" in low and ("vendor name" in low or "mode of delivery" in low):
        scores["Purchase Order"] += 0.20
        signals.append("Contains buyer Ship-To and Vendor Address structure")
    if "annexure" in low and "general terms and conditions" in low:
        scores["Purchase Order"] += 0.05

    # Vendor Quotation / Final Offer signals
    if "final offer" in low or "best and final offer" in low:
        scores["Vendor Quotation / Final Offer"] += 0.45
        signals.append("Contains 'Final Offer' subject/salutation")
    if any(k in low for k in ("thank you very much for your enquiry", "with reference to your enquiry", "our offer is for", "in the quotation")):
        scores["Vendor Quotation / Final Offer"] += 0.30
        signals.append("Quotation response phrasing ('Enquiry', 'Our offer')")
    if "exclusions" in low and "validity" in low and "ex-works" in low:
        scores["Vendor Quotation / Final Offer"] += 0.20
        signals.append("Commercial quote structure (Ex-Works, Validity, Exclusions)")
    if "offer" in fname_low or "quotation" in fname_low:
        scores["Vendor Quotation / Final Offer"] += 0.05

    # Internal Requirement Document signals
    if any(k in low for k in ("requirement document", "internal requisition", "purchase requisition", "material requisition")):
        scores["Internal Requirement Document"] += 0.60
        signals.append("Contains 'Requirement Document' / requisition header")
    if any(k in low for k in ("requirement ref", "req ref", "target specifications", "requested quantity")):
        scores["Internal Requirement Document"] += 0.30
        signals.append("Contains requirement reference / target specifications")
    if "requirement" in fname_low:
        scores["Internal Requirement Document"] += 0.05

    # Proforma Invoice / BOM / Tech Spec / Agreement / GTC
    if "proforma invoice" in low or "tax invoice" in low:
        scores["Proforma Invoice"] += 0.55
    if "bill of materials" in low or re.search(r"\bbom\b", low):
        scores["Bill of Materials"] += 0.50
    if "machine specifications" in low or "technical specification" in low or "design basis" in low:
        scores["Technical Specification"] += 0.25
    if "commercial agreement" in low or "witnesseth" in low:
        scores["Commercial Agreement"] += 0.50
    if "general terms and conditions" in low and scores["Purchase Order"] < 0.3 and scores["Vendor Quotation / Final Offer"] < 0.3:
        scores["General Terms and Conditions"] += 0.50

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    top_type, top_score = ranked[0]
    second_score = ranked[1][1] if len(ranked) > 1 else 0.0

    # Clamp confidence naturally from observed signals
    confidence = round(min(0.99, max(0.25, top_score)), 2)
    method = "deterministic_rules"

    # Optional Ollama refinement if ambiguous or moderate confidence and Ollama is running
    if use_ollama and (top_score < 0.75 or (top_score - second_score) < 0.15):
        try:
            status = await local_llm_service.check_runtime_status()
            if status.get("is_running"):
                excerpt = full_text[:1800]
                prompt = (
                    "Classify this business/procurement document into EXACTLY ONE type from:\n"
                    "Internal Requirement Document | Technical Specification | Bill of Materials | "
                    "Vendor Quotation / Final Offer | Purchase Order | Proforma Invoice | "
                    "Commercial Agreement | General Terms and Conditions | Other / Unknown\n\n"
                    "Return JSON only: {\"detected_type\": \"...\", \"confidence\": 0.0-1.0, \"reason\": \"...\"}\n\n"
                    f"FILENAME: {filename}\nEXCERPT:\n{excerpt}"
                )
                async with httpx.AsyncClient(timeout=20.0) as client:
                    resp = await client.post(
                        f"{local_llm_service.base_url}/api/generate",
                        json={"model": "llama3.2:3b", "prompt": prompt, "stream": False, "options": {"temperature": 0.0}},
                    )
                    if resp.status_code == 200:
                        raw = resp.json().get("response", "")
                        jm = re.search(r"\{.*\}", raw, re.DOTALL)
                        if jm:
                            data = json.loads(jm.group(0))
                            llm_type = data.get("detected_type")
                            if llm_type in scores or llm_type == "Other / Unknown":
                                top_type = llm_type
                                llm_conf = float(data.get("confidence", confidence))
                                confidence = round(max(confidence, min(0.95, llm_conf)), 2)
                                if data.get("reason"):
                                    signals.append(f"Ollama LLM classification: {data['reason']}")
                                method = "hybrid_rules_and_ollama"
        except Exception as exc:
            logger.debug(f"Ollama classification check skipped: {exc}")

    if top_score < 0.25 and confidence < 0.40:
        top_type = "Other / Unknown"

    return DocumentClassification(
        upload_label=upload_label,
        detected_type=top_type,
        confidence=confidence,
        requires_confirmation=(confidence < 0.70),
        evidence_signals=signals[:5],
        detection_method=method,
    )
