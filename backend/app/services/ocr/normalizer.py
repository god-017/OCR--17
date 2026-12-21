"""
Shared OCR Output Normalizer (Phase 4).
Transforms engine-specific structures (PaddleOCR 3.x PP-OCRv6 and PP-StructureV3)
into one canonical NormalizedOCRResult schema.
"""
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional, Sequence
import numpy as np

from app.schemas.ocr_schemas import (
    NormalizedOCRResult,
    OCRBoundingBox,
    OCRTable,
    OCRTableCell,
    OCRTextBlock,
)


def _to_bbox(box_like: Any = None, poly_like: Any = None) -> Optional[OCRBoundingBox]:
    """Convert [x1, y1, x2, y2] or 4-point polygon into OCRBoundingBox."""
    polygon: Optional[List[List[float]]] = None
    if poly_like is not None:
        try:
            poly_arr = np.asarray(poly_like, dtype=float).tolist()
            if isinstance(poly_arr, list) and len(poly_arr) >= 4:
                polygon = [[float(pt[0]), float(pt[1])] for pt in poly_arr]
        except Exception:
            polygon = None

    if box_like is not None:
        try:
            arr = [float(v) for v in np.asarray(box_like, dtype=float).tolist()]
            if len(arr) >= 4:
                return OCRBoundingBox(
                    x1=arr[0],
                    y1=arr[1],
                    x2=arr[2],
                    y2=arr[3],
                    polygon=polygon,
                )
        except Exception:
            pass

    if polygon:
        xs = [pt[0] for pt in polygon]
        ys = [pt[1] for pt in polygon]
        return OCRBoundingBox(
            x1=min(xs),
            y1=min(ys),
            x2=max(xs),
            y2=max(ys),
            polygon=polygon,
        )
    return None


class _HTMLTableParser(HTMLParser):
    """Minimal deterministic HTML table parser for PP-StructureV3 pred_html."""

    def __init__(self) -> None:
        super().__init__()
        self.rows: List[List[str]] = []
        self.cell_meta: List[Dict[str, Any]] = []
        self._in_tr = False
        self._in_cell = False
        self._current_row: List[str] = []
        self._current_cell_text: List[str] = []
        self._current_row_span = 1
        self._current_col_span = 1

    def handle_starttag(self, tag: str, attrs: list) -> None:
        t = tag.lower()
        if t == "tr":
            self._in_tr = True
            self._current_row = []
        elif t in ("td", "th") and self._in_tr:
            self._in_cell = True
            self._current_cell_text = []
            attr_map = dict(attrs)
            try:
                self._current_row_span = max(1, int(attr_map.get("rowspan", 1)))
            except ValueError:
                self._current_row_span = 1
            try:
                self._current_col_span = max(1, int(attr_map.get("colspan", 1)))
            except ValueError:
                self._current_col_span = 1

    def handle_data(self, data: str) -> None:
        if self._in_cell:
            self._current_cell_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("td", "th") and self._in_cell:
            text_val = " ".join("".join(self._current_cell_text).split())
            row_idx = len(self.rows)
            col_idx = len(self._current_row)
            self._current_row.append(text_val)
            self.cell_meta.append({
                "row_index": row_idx,
                "col_index": col_idx,
                "row_span": self._current_row_span,
                "col_span": self._current_col_span,
                "text": text_val,
            })
            self._in_cell = False
        elif t == "tr" and self._in_tr:
            if self._current_row:
                self.rows.append(self._current_row)
            self._in_tr = False


def parse_html_table(
    html_str: str,
    cell_box_list: Optional[Sequence[Any]] = None,
    table_id: int = 0,
    table_bbox: Optional[OCRBoundingBox] = None,
) -> OCRTable:
    """Convert pred_html + cell_box_list from PP-StructureV3 into OCRTable."""
    parser = _HTMLTableParser()
    parser.feed(html_str or "")
    parser.close()

    rows = parser.rows
    columns = rows[0] if rows else []

    cells: List[OCRTableCell] = []
    boxes = list(cell_box_list) if cell_box_list is not None else []
    for idx, meta in enumerate(parser.cell_meta):
        cell_bbox = _to_bbox(boxes[idx]) if idx < len(boxes) else None
        cells.append(
            OCRTableCell(
                row_index=meta["row_index"],
                col_index=meta["col_index"],
                row_span=meta["row_span"],
                col_span=meta["col_span"],
                text=meta["text"],
                bbox=cell_bbox,
                confidence=None,
            )
        )

    return OCRTable(
        table_id=table_id,
        bbox=table_bbox,
        rows=rows,
        columns=columns,
        cells=cells,
        html=html_str,
    )


def _group_boxes_reading_order(blocks: List[OCRTextBlock]) -> str:
    """
    Assemble OCRTextBlock items into line-preserving text respecting reading order.
    Items on roughly the same horizontal band (vertical overlap / y-midpoint proximity)
    are joined on one line from left to right.
    """
    if not blocks:
        return ""

    sortable = []
    for idx, b in enumerate(blocks):
        if b.bbox:
            y_mid = (b.bbox.y1 + b.bbox.y2) / 2.0
            height = max(8.0, abs(b.bbox.y2 - b.bbox.y1))
            x1 = b.bbox.x1
        else:
            y_mid = float(idx * 20)
            height = 16.0
            x1 = 0.0
        sortable.append((y_mid, x1, height, b))

    sortable.sort(key=lambda item: (item[0], item[1]))

    lines: List[List[tuple]] = []
    for item in sortable:
        y_mid, x1, height, blk = item
        placed = False
        if lines:
            last_line = lines[-1]
            avg_y = sum(x[0] for x in last_line) / len(last_line)
            avg_h = sum(x[2] for x in last_line) / len(last_line)
            # Same visual row if midpoints are within half the line height
            if abs(y_mid - avg_y) <= max(10.0, avg_h * 0.55):
                last_line.append(item)
                placed = True
        if not placed:
            lines.append([item])

    output_lines: List[str] = []
    for line in lines:
        line.sort(key=lambda x: x[1])
        joined = " ".join(x[3].text.strip() for x in line if x[3].text.strip())
        if joined:
            output_lines.append(joined)

    return "\n".join(output_lines)


def _safe_seq(val: Any) -> list:
    """Safely convert lists or NumPy ndarrays into a Python list without array truthiness errors."""
    if val is None:
        return []
    return list(val)


def _first_not_none(*vals: Any) -> Any:
    for v in vals:
        if v is not None:
            return v
    return None


def normalize_paddleocr_result(
    raw_results: Sequence[Any],
    engine: str = "paddleocr",
    engine_version: str = "PP-OCRv6",
    document_id: Optional[str] = None,
    page_number: int = 1,
    processing_time_ms: float = 0.0,
) -> NormalizedOCRResult:
    """Normalize PaddleOCR 3.x `predict()` output into NormalizedOCRResult."""
    if raw_results is None or len(raw_results) == 0:
        return normalize_empty_or_failed(
            engine=engine,
            engine_version=engine_version,
            document_id=document_id,
            page_number=page_number,
            status="empty_page",
            processing_time_ms=processing_time_ms,
        )

    res = raw_results[0]
    rec_texts = _safe_seq(res.get("rec_texts"))
    rec_scores = _safe_seq(res.get("rec_scores"))
    rec_boxes = _safe_seq(res.get("rec_boxes"))
    dt_polys = _safe_seq(_first_not_none(res.get("dt_polys"), res.get("rec_polys")))

    blocks: List[OCRTextBlock] = []
    bboxes: List[OCRBoundingBox] = []
    scores: List[float] = []

    for idx, text_val in enumerate(rec_texts):
        clean_text = str(text_val).strip()
        if not clean_text:
            continue
        score = float(rec_scores[idx]) if idx < len(rec_scores) else None
        box_like = rec_boxes[idx] if idx < len(rec_boxes) else None
        poly_like = dt_polys[idx] if idx < len(dt_polys) else None
        bbox = _to_bbox(box_like=box_like, poly_like=poly_like)
        if bbox is not None:
            bboxes.append(bbox)
        if score is not None:
            scores.append(score)

        blocks.append(
            OCRTextBlock(
                block_id=len(blocks),
                block_type="text",
                text=clean_text,
                bbox=bbox,
                confidence=round(score, 4) if score is not None else None,
                reading_order=len(blocks),
            )
        )

    if not blocks:
        return normalize_empty_or_failed(
            engine=engine,
            engine_version=engine_version,
            document_id=document_id,
            page_number=page_number,
            status="empty_page",
            processing_time_ms=processing_time_ms,
        )

    page_text = _group_boxes_reading_order(blocks)
    mean_conf = round(sum(scores) / len(scores), 4) if scores else None

    return NormalizedOCRResult(
        document_id=document_id,
        engine=engine,
        engine_version=engine_version,
        page_number=page_number,
        page_text=page_text,
        text_blocks=blocks,
        bounding_boxes=bboxes,
        confidence=mean_conf,
        tables=[],
        rows=[],
        columns=[],
        cell_coordinates=[],
        extraction_status="success",
        error_information=None,
        processing_time_ms=round(processing_time_ms, 2),
        metadata={"line_count": len(blocks)},
    )


def normalize_pp_structurev3_result(
    raw_results: Sequence[Any],
    engine: str = "pp_structurev3",
    engine_version: str = "PP-StructureV3",
    document_id: Optional[str] = None,
    page_number: int = 1,
    processing_time_ms: float = 0.0,
) -> NormalizedOCRResult:
    """Normalize PaddleOCR 3.x `PPStructureV3.predict()` output into NormalizedOCRResult."""
    if raw_results is None or len(raw_results) == 0:
        return normalize_empty_or_failed(
            engine=engine,
            engine_version=engine_version,
            document_id=document_id,
            page_number=page_number,
            status="empty_page",
            processing_time_ms=processing_time_ms,
        )

    res = raw_results[0]
    overall_ocr = res.get("overall_ocr_res")
    if overall_ocr is None:
        overall_ocr = {}
    rec_texts = _safe_seq(overall_ocr.get("rec_texts"))
    rec_scores = _safe_seq(overall_ocr.get("rec_scores"))
    rec_boxes = _safe_seq(overall_ocr.get("rec_boxes"))
    dt_polys = _safe_seq(_first_not_none(overall_ocr.get("dt_polys"), overall_ocr.get("rec_polys")))

    ocr_blocks: List[OCRTextBlock] = []
    bboxes: List[OCRBoundingBox] = []
    scores: List[float] = []

    for idx, text_val in enumerate(rec_texts):
        clean_text = str(text_val).strip()
        if not clean_text:
            continue
        score = float(rec_scores[idx]) if idx < len(rec_scores) else None
        box_like = rec_boxes[idx] if idx < len(rec_boxes) else None
        poly_like = dt_polys[idx] if idx < len(dt_polys) else None
        bbox = _to_bbox(box_like=box_like, poly_like=poly_like)
        if bbox is not None:
            bboxes.append(bbox)
        if score is not None:
            scores.append(score)

        ocr_blocks.append(
            OCRTextBlock(
                block_id=len(ocr_blocks),
                block_type="ocr_line",
                text=clean_text,
                bbox=bbox,
                confidence=round(score, 4) if score is not None else None,
                reading_order=len(ocr_blocks),
            )
        )

    # Extract layout blocks if available
    parsing_blocks = _safe_seq(res.get("parsing_res_list"))
    layout_blocks: List[OCRTextBlock] = []
    for idx, blk in enumerate(parsing_blocks):
        label = _first_not_none(getattr(blk, "label", None), blk.get("block_label") if isinstance(blk, dict) else None, "text")
        content = _first_not_none(getattr(blk, "content", None), blk.get("block_content") if isinstance(blk, dict) else None, "")
        raw_bbox = _first_not_none(getattr(blk, "bbox", None), blk.get("block_bbox") if isinstance(blk, dict) else None)
        bbox = _to_bbox(box_like=raw_bbox)
        clean_c = str(content if content is not None else "").strip()
        if clean_c:
            layout_blocks.append(
                OCRTextBlock(
                    block_id=idx,
                    block_type=str(label),
                    text=clean_c,
                    bbox=bbox,
                    confidence=None,
                    reading_order=idx,
                )
            )

    # Extract structured tables
    tables: List[OCRTable] = []
    all_rows: List[List[str]] = []
    all_columns: List[str] = []
    all_cells: List[OCRTableCell] = []

    raw_tables = _safe_seq(res.get("table_res_list"))
    for t_idx, t_item in enumerate(raw_tables):
        pred_html = t_item.get("pred_html", "") if isinstance(t_item, dict) else ""
        cell_boxes = _safe_seq(t_item.get("cell_box_list")) if isinstance(t_item, dict) else []
        parsed_table = parse_html_table(
            html_str=pred_html,
            cell_box_list=cell_boxes,
            table_id=t_idx,
        )
        tables.append(parsed_table)
        all_rows.extend(parsed_table.rows)
        if not all_columns and parsed_table.columns:
            all_columns = list(parsed_table.columns)
        all_cells.extend(parsed_table.cells)

    # Build clean page_text preserving layout reading order + table rows
    if ocr_blocks:
        page_text = _group_boxes_reading_order(ocr_blocks)
    elif layout_blocks:
        parts = []
        for lb in layout_blocks:
            if lb.block_type == "table":
                continue
            parts.append(lb.text)
        for tbl in tables:
            for r in tbl.rows:
                parts.append(" | ".join(r))
        page_text = "\n".join(parts)
    else:
        page_text = ""

    if not page_text.strip() and not tables:
        return normalize_empty_or_failed(
            engine=engine,
            engine_version=engine_version,
            document_id=document_id,
            page_number=page_number,
            status="empty_page",
            processing_time_ms=processing_time_ms,
        )

    mean_conf = round(sum(scores) / len(scores), 4) if scores else None

    return NormalizedOCRResult(
        document_id=document_id,
        engine=engine,
        engine_version=engine_version,
        page_number=page_number,
        page_text=page_text,
        text_blocks=ocr_blocks if ocr_blocks else layout_blocks,
        bounding_boxes=bboxes,
        confidence=mean_conf,
        tables=tables,
        rows=all_rows,
        columns=all_columns,
        cell_coordinates=all_cells,
        extraction_status="success",
        error_information=None,
        processing_time_ms=round(processing_time_ms, 2),
        metadata={
            "layout_block_count": len(layout_blocks),
            "table_count": len(tables),
            "line_count": len(ocr_blocks),
        },
    )


def normalize_empty_or_failed(
    engine: str,
    engine_version: str,
    document_id: Optional[str] = None,
    page_number: int = 1,
    status: str = "empty_page",
    error_information: Optional[str] = None,
    processing_time_ms: float = 0.0,
) -> NormalizedOCRResult:
    """Return a clean empty or failed NormalizedOCRResult without fabricated text."""
    return NormalizedOCRResult(
        document_id=document_id,
        engine=engine,
        engine_version=engine_version,
        page_number=page_number,
        page_text="",
        text_blocks=[],
        bounding_boxes=[],
        confidence=None,
        tables=[],
        rows=[],
        columns=[],
        cell_coordinates=[],
        extraction_status=status,
        error_information=error_information,
        processing_time_ms=round(processing_time_ms, 2),
    )
