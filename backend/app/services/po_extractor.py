"""
Structure-Aware Purchase Order & Commercial Document Extractor.
Executes 100% on-device using PyMuPDF (native tables + spatial word layout),
PaddleOCR 3.x (PP-StructureV3 for scanned PDFs/images), deterministic clause/paragraph
segmentation, and local Llama 3.2 3B enrichment when available.
"""
import io
import re
import json
import hashlib
import logging
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional
import fitz  # PyMuPDF
import httpx

from app.services.ocr_engine import OCREngineRouter
from app.services.ocr.registry import is_reliable_digital_pdf_text
from app.services.local_llm import local_llm_service
from app.services.doc_understanding import (
    RawPageData,
    extract_digital_pdf_page,
    reconstruct_paragraphs_and_segments,
    classify_document,
)
from app.schemas.ocr_schemas import OCRTable
from app.schemas.po_schemas import (
    PODocumentData,
    POExtractedItem,
    DocumentSegment,
)

logger = logging.getLogger(__name__)


class POExtractor:
    @staticmethod
    async def extract_document(
        file_bytes: bytes,
        filename: str,
        document_type: str = "purchase_order",
        upload_label: str = "",
        use_ollama: bool = True,
    ) -> PODocumentData:
        """
        Extract classified, segmented, and evidence-backed document data strictly locally.
        Preserves upload_label while detecting actual document_type from content.
        """
        ext = Path(filename).suffix.lower()
        raw_pages: List[RawPageData] = []
        effective_label = upload_label or (
            "Upload Slot 1 (RD)" if "req" in document_type.lower() else "Upload Slot 2 (PO)"
        )

        # 1. Ingest pages (Digital tables + spatial prose OR PP-StructureV3 scanned OCR)
        if ext == ".pdf":
            doc = fitz.open(stream=file_bytes, filetype="pdf")
            for p_idx in range(len(doc)):
                page_num = p_idx + 1
                page = doc[p_idx]
                raw_txt = (page.get_text("text") or "").strip()

                if is_reliable_digital_pdf_text(raw_txt):
                    raw_pages.append(extract_digital_pdf_page(page, page_num))
                else:
                    pix = page.get_pixmap(dpi=200)
                    norm = OCREngineRouter.run_local_ocr_normalized(
                        image_bytes=pix.tobytes("png"),
                        preferred_engine="pp_structurev3",
                        page_number=page_num,
                        preprocess=True,
                        has_tables_hint=True,
                    )
                    raw_pages.append(
                        RawPageData(
                            page_number=page_num,
                            raw_text=norm.page_text.strip(),
                            tables=list(norm.tables or []),
                            table_bboxes=[],
                            prose_blocks=[],
                            confidence=norm.confidence if norm.confidence is not None else 0.90,
                            is_scanned=True,
                        )
                    )
            doc.close()

        elif ext in [".png", ".jpg", ".jpeg", ".tiff", ".tif"]:
            norm = OCREngineRouter.run_local_ocr_normalized(
                image_bytes=file_bytes,
                preferred_engine="pp_structurev3",
                page_number=1,
                preprocess=True,
                has_tables_hint=True,
            )
            raw_pages.append(
                RawPageData(
                    page_number=1,
                    raw_text=norm.page_text.strip(),
                    tables=list(norm.tables or []),
                    table_bboxes=[],
                    prose_blocks=[],
                    confidence=norm.confidence if norm.confidence is not None else 0.90,
                    is_scanned=True,
                )
            )

        elif ext == ".docx":
            import docx
            doc_obj = docx.Document(io.BytesIO(file_bytes))
            para_texts = [p.text for p in doc_obj.paragraphs if p.text.strip()]
            docx_tables: List[OCRTable] = []
            for t_idx, table in enumerate(doc_obj.tables):
                rows = [
                    [c.text.strip() for c in row.cells]
                    for row in table.rows
                    if any(c.text.strip() for c in row.cells)
                ]
                if rows:
                    docx_tables.append(OCRTable(table_id=t_idx, rows=rows, columns=rows[0], cells=[]))
            raw_pages.append(
                RawPageData(
                    page_number=1,
                    raw_text="\n".join(para_texts),
                    tables=docx_tables,
                    confidence=1.0,
                    is_scanned=False,
                )
            )

        else:
            raw_pages.append(
                RawPageData(
                    page_number=1,
                    raw_text=file_bytes.decode("utf-8", errors="replace"),
                    confidence=1.0,
                    is_scanned=False,
                )
            )

        full_text = "\n\n".join(f"[Page {rp.page_number}]\n{rp.raw_text}" for rp in raw_pages)

        # 2. Content-based Document Classification
        classification = await classify_document(
            full_text=full_text,
            filename=filename,
            upload_label=effective_label,
            use_ollama=use_ollama,
        )

        # 3. Structure-Aware Paragraph, Clause & Heading Segmentation
        segments = reconstruct_paragraphs_and_segments(raw_pages)

        # 4. Separate Technical Specs Tables vs Procurement Line-Item Tables
        extracted_items, technical_specs = POExtractor._extract_from_tables_across_pages(raw_pages)

        # If no formal tables yielded line items (e.g. legacy single-line PDF / TXT / plain receipt),
        # scan ONLY non-contractual/non-exclusion prose lines (and never treat clause numbers or durations as qty)
        if not extracted_items:
            extracted_items = await POExtractor._extract_items_from_clean_prose(
                raw_pages=raw_pages,
                segments=segments,
                use_ollama=use_ollama,
            )

        # Also add TECHNICAL_LINE_ITEM segments for traceability
        for it_idx, it in enumerate(extracted_items, start=1):
            segments.append(
                DocumentSegment(
                    segment_id=f"item_{it_idx}",
                    category="TECHNICAL_LINE_ITEM",
                    section_heading="Scope / Equipment Table",
                    clause_number=str(it_idx),
                    text=it.evidence or it.item,
                    source_page=it.source_page,
                    confidence=it.confidence,
                    structured_fields={
                        "item": it.item,
                        "quantity": it.quantity,
                        "unit": it.unit,
                        "rate": it.rate,
                        "specifications": it.specifications,
                        "delivery_date": it.delivery_date,
                        "item_role": it.item_role,
                    },
                )
            )

        # 5. Extract Header / Metadata & Structured Domain Facts (Commercial, Delivery, Warranty, Installation, Contractual)
        source_doc_id = hashlib.sha256(file_bytes).hexdigest()[:12]
        page_count = max(1, len(raw_pages))
        header_meta = POExtractor._extract_header_metadata(raw_pages, full_text, classification.detected_type)
        commercial_facts = POExtractor._extract_commercial_facts(raw_pages, segments, full_text)
        delivery_facts = POExtractor._extract_delivery_facts(raw_pages, segments, full_text, header_meta.get("document_date"))
        warranty_facts = POExtractor._extract_warranty_facts(segments, full_text)
        installation_facts = POExtractor._extract_installation_facts(segments, full_text, extracted_items)
        contractual_facts = POExtractor._extract_contractual_facts(segments)
        scope_exclusions = [s for s in segments if s.category == "SCOPE_OF_SUPPLY"]
        referenced_docs = POExtractor._extract_referenced_documents(raw_pages)

        return PODocumentData(
            document_type=classification.detected_type,
            document_name=filename,
            source_doc_id=source_doc_id,
            page_count=page_count,
            upload_label=effective_label,
            classification=classification,
            document_number=header_meta["document_number"],
            vendor_name=header_meta["vendor_name"],
            company_name=header_meta["company_name"],
            reference_number=header_meta["reference_number"],
            document_date=header_meta["document_date"],
            currency=header_meta["currency"],
            total_amount=commercial_facts.get("total_amount", "Not found"),
            payment_terms=commercial_facts.get("payment_terms_summary", "Not found"),
            delivery_basis=delivery_facts.get("delivery_basis", "Not found"),
            items=extracted_items,
            segments=segments,
            technical_specs=technical_specs,
            commercial_facts=commercial_facts,
            delivery_facts=delivery_facts,
            warranty_facts=warranty_facts,
            installation_facts=installation_facts,
            contractual_facts=contractual_facts,
            scope_exclusions=scope_exclusions,
            referenced_documents=referenced_docs,
        )

    @staticmethod
    def _extract_from_tables_across_pages(
        raw_pages: List[RawPageData],
    ) -> Tuple[List[POExtractedItem], Dict[str, str]]:
        """
        Parse native / PP-StructureV3 tables cleanly:
        - Distinguishes key-value Machine Spec tables ('Moulding Machine Specifications')
          into `technical_specs`.
        - Supports multi-page continuation item tables (carrying column mapping onto next page).
        """
        items: List[POExtractedItem] = []
        technical_specs: Dict[str, str] = {}
        last_item_col_map: Optional[Dict[str, int]] = None
        last_item_col_count: int = 0

        for page_data in raw_pages:
            conf = page_data.confidence
            engine_tag = "pp_structurev3" if page_data.is_scanned else "pymupdf_table"

            for table in page_data.tables:
                if not table.rows:
                    continue

                first_row_low = [c.lower().strip() for c in table.rows[0]]

                # Case A: 2-column Technical / Customer Specification Key-Value Table
                if (
                    len(first_row_low) == 2
                    and any(k in first_row_low[0] for k in ("specification", "parameter", "machine"))
                ):
                    for r in table.rows[1:]:
                        if len(r) >= 2 and r[0].strip() and r[1].strip():
                            technical_specs[r[0].strip()] = r[1].strip()
                    last_item_col_map = None
                    continue

                # Case B: Detect Item Table Header Row (possibly spanning row 0 or row 1 if merged subheaders)
                col_map: Dict[str, int] = {}
                start_row_idx = 0

                for h_row_idx in range(min(2, len(table.rows))):
                    cand_map: Dict[str, int] = {}
                    for c_idx, cell in enumerate(table.rows[h_row_idx]):
                        h = cell.lower().strip()
                        if not h:
                            continue
                        if any(k in h for k in ("sl.", "s.no", "sno")) and "sno" not in cand_map:
                            cand_map["sno"] = c_idx
                        elif any(k in h for k in ("item", "description", "material", "product", "particular")) and "item" not in cand_map:
                            cand_map["item"] = c_idx
                        elif any(k in h for k in ("rate", "price", "cost", "unit rate", "unit price")) and "rate" not in cand_map:
                            cand_map["rate"] = c_idx
                        elif (h in ("uom", "unit", "units") or "uom" in h) and "unit" not in cand_map:
                            cand_map["unit"] = c_idx
                        elif any(k in h for k in ("spec", "grade", "technical")) and "spec" not in cand_map:
                            cand_map["spec"] = c_idx
                        elif ("dly" in h or "delivery" in h or "due" in h or "committed" in h or "required" in h) and ("qty" not in h or "date" in h):
                            if "date" not in cand_map:
                                cand_map["date"] = c_idx
                        elif any(k in h for k in ("qty", "quantity")) and "qty" not in cand_map:
                            cand_map["qty"] = c_idx

                    if "item" in cand_map:
                        col_map = cand_map
                        start_row_idx = h_row_idx + 1
                        break

                # Check if this table is a multi-page continuation of the previous page's item table
                # (e.g., Offer Page 3 Table 0 starts with ['5', 'Hard copy...', '1', ''] without repeating headers)
                if not col_map and last_item_col_map and len(table.rows[0]) == last_item_col_count:
                    first_cell = table.rows[0][last_item_col_map.get("sno", 0)].strip()
                    if first_cell.isdigit() and int(first_cell) > len(items):
                        col_map = dict(last_item_col_map)
                        start_row_idx = 0

                if "item" not in col_map:
                    continue

                last_item_col_map = dict(col_map)
                last_item_col_count = len(table.rows[0])

                for row in table.rows[start_row_idx:]:
                    if not row or all(not c.strip() for c in row):
                        continue

                    def _cell(key: str) -> str:
                        c_idx = col_map.get(key)
                        if c_idx is not None and c_idx < len(row):
                            val = row[c_idx].strip()
                            return val if val else "Not found"
                        return "Not found"

                    raw_item = _cell("item")
                    if raw_item == "Not found" or raw_item.lower() in ("total", "grand total", "subtotal", "value total :", "dly qty", "dly date"):
                        continue

                    # Strip SAP / accounting prefix like "A-P and M-OPR,HSN/SAC Code-84748030 " cleanly while retaining full text in evidence
                    clean_item = re.sub(
                        r"^(?:A-P\s+and\s+M-OPR\s*,?\s*)?(?:HSN/SAC\s*Code[-\s]*\d+\s*)?",
                        "",
                        raw_item,
                        flags=re.IGNORECASE,
                    ).strip(" ,-") or raw_item

                    raw_qty = _cell("qty")
                    raw_unit = _cell("unit")
                    raw_spec = _cell("spec")
                    raw_rate = _cell("rate")
                    raw_date = _cell("date")

                    included_flag: Optional[bool] = None
                    if raw_rate != "Not found":
                        if "included" in raw_rate.lower():
                            included_flag = True
                            raw_rate = "Included"
                        else:
                            rate_m = re.search(r"([0-9,]+(?:\.[0-9]{1,2})?)", raw_rate)
                            if rate_m:
                                raw_rate = rate_m.group(1).replace(",", "")

                    unit_val = raw_unit if raw_unit != "Not found" else "Nos"
                    if raw_qty != "Not found":
                        qty_m = re.match(r"^([0-9,]+(?:\.[0-9]+)?)\s*([A-Za-z]+)?$", raw_qty)
                        if qty_m:
                            raw_qty = qty_m.group(1).replace(",", "")
                            if qty_m.group(2):
                                unit_val = qty_m.group(2)

                    # Classify item role (equipment vs manual/training vs accessory)
                    low_it = clean_item.lower()
                    item_role = "equipment"
                    if "manual book" in low_it or ("training" in low_it and "system" not in low_it):
                        item_role = "manual_training"
                    elif low_it.startswith("drawing") or low_it.startswith("layout"):
                        item_role = "engineering_deliverable"

                    # Separate inline technical spec cleanly when explicit spec markers exist
                    item_name = clean_item
                    if raw_spec == "Not found":
                        spec_start = re.search(
                            r"\b(?:Spec:|Precision|\d+\s*(?:hp|inch|in|mm|phase|psi|bar|kva)\b|SS\d+|nitrile)",
                            clean_item,
                            re.IGNORECASE,
                        )
                        if spec_start and spec_start.start() > 12:
                            item_name = clean_item[:spec_start.start()].strip(" ,|-:")
                            raw_spec = clean_item[spec_start.start():].strip(" ,|-:") or "Not found"

                    items.append(
                        POExtractedItem(
                            item=item_name,
                            quantity=raw_qty,
                            specifications=raw_spec,
                            rate=raw_rate,
                            unit=unit_val,
                            delivery_date=raw_date,
                            source_page=page_data.page_number,
                            evidence=" | ".join(c.strip() for c in row if c.strip()),
                            confidence=round(float(conf), 4),
                            extraction_method=engine_tag,
                            item_role=item_role,
                            included_in_basic=included_flag,
                        )
                    )

        return items, technical_specs

    @staticmethod
    async def _extract_items_from_clean_prose(
        raw_pages: List[RawPageData],
        segments: List[DocumentSegment],
        use_ollama: bool = True,
    ) -> List[POExtractedItem]:
        """
        Safely extract line items ONLY when a document had no structured tables
        (e.g. legacy single-line PDFs/TXT receipts), explicitly excluding
        Warranty, Commercial, Delivery, Contractual, and Exclusion segments, and never
        treating clause numbers or contractual durations as quantities!
        """
        items: List[POExtractedItem] = []

        # Track lines belonging strictly to non-item legal/commercial/exclusion segments so we skip them
        excluded_texts = set()
        for seg in segments:
            if seg.category in (
                "WARRANTY_TERMS",
                "COMMERCIAL_TERMS",
                "DELIVERY_TERMS",
                "INSTALLATION_COMMISSIONING",
                "CONTRACTUAL_CLAUSES",
                "SCOPE_OF_SUPPLY",
            ):
                excluded_texts.add(re.sub(r"\W+", "", seg.text.lower())[:120])

        ignore_prefixes = (
            "project:", "delivery address:", "issued to:", "terms:", "payment terms:",
            "authorized", "requirement ref:", "po number:", "item description",
            "date:", "vendor ref:", "company procurement", "gst no", "order no",
        )

        # Strict whole-word equipment terms + numeric quantity/rate evidence required!
        equip_re = re.compile(
            r"\b(pump|valve|hose|transmitter|motor|sensor|cable|pipe|bearing|compressor|"
            r"gauge|transformer|cylinder|actuator|machine|system|unit|panel|equipment|switchgear)\b",
            re.I,
        )
        clause_or_duration_re = re.compile(
            r"(?:^\s*\d{1,2}\s*[\.\)]|\(\d+\)\s*days|\b\d+\s*(?:days|weeks|months|years)\b)",
            re.I,
        )

        for rp in raw_pages:
            for line in rp.raw_text.splitlines():
                line_str = " ".join(line.split()).strip()
                if len(line_str) < 12:
                    continue
                low = line_str.lower()
                if any(low.startswith(p) for p in ignore_prefixes):
                    continue
                # Structured pipe/labeled prose item check (works across any procurement domain)
                has_explicit_item_labels = bool(
                    re.search(r"\bQty\s*[:#-]\s*\d+", line_str, re.I)
                    or (re.search(r"\bRate\s*[:#-]\s*\d+", line_str, re.I) and "|" in line_str)
                )
                norm_l = re.sub(r"\W+", "", low)[:120]
                if not has_explicit_item_labels and any(norm_l in ex or ex in norm_l for ex in excluded_texts if ex):
                    continue
                # Never treat clause-prefixed prose sentences or contractual durations as equipment lines
                if not has_explicit_item_labels and clause_or_duration_re.search(line_str):
                    continue

                qty_match = re.search(r"(?:\bQty\s*[:#-]?\s*)?(\d+)\s*(?:nos|units|pcs|pieces|number|sets|ea)\b|\bQty\s*[:#-]\s*(\d+)\b", line_str, re.IGNORECASE)
                qty_val = (qty_match.group(1) or qty_match.group(2)) if qty_match else "Not found"

                rate_match = re.search(
                    r"(?:\bRate\s*[:#-]\s*(?:INR|USD|EUR|GBP|Rs\.?|₹|\$)?\s*|(?:inr|rs\.?|₹|\$|usd|eur|gbp)\s*)(\d+(?:,\d{3})*(?:\.\d+)?)",
                    line_str,
                    re.IGNORECASE,
                )
                rate_val = rate_match.group(1).replace(",", "") if rate_match else "Not found"

                if not has_explicit_item_labels and not equip_re.search(low) and qty_val == "Not found":
                    continue

                date_match = re.search(r"(\d{4}-\d{2}-\d{2}|\d{1,2}[/-][A-Za-z0-9]{2,3}[/-]\d{2,4})", line_str)
                date_val = date_match.group(1) if date_match else "Not found"

                if "|" in line_str and has_explicit_item_labels:
                    parts = [p.strip() for p in line_str.split("|") if p.strip()]
                    item_name = re.sub(r"^\d+\s*[\.\)]\s*", "", parts[0]).strip()
                    spec_part = next((re.sub(r"^Spec(?:ifications?)?\s*[:#-]\s*", "", p, flags=re.I) for p in parts if re.match(r"^Spec", p, re.I)), "Not found")
                    unit_part_m = re.search(r"\b\d+\s*(nos|units|pcs|pieces|number|sets|ea)\b", line_str, re.I)
                    items.append(
                        POExtractedItem(
                            item=item_name,
                            quantity=qty_val,
                            unit=unit_part_m.group(1) if unit_part_m else "Nos",
                            specifications=spec_part or "Not found",
                            rate=rate_val,
                            delivery_date=date_val,
                            source_page=rp.page_number,
                            evidence=line_str,
                            confidence=0.92,
                            extraction_method="local_paddleocr_structured_prose",
                        )
                    )
                    continue

                clean_str = line_str
                if date_val != "Not found":
                    clean_str = clean_str.replace(date_val, "")
                if qty_val != "Not found":
                    clean_str = re.sub(rf"\b{qty_val}\s*(?:nos|units|pcs|pieces|number|sets|ea)?\b", "", clean_str, flags=re.IGNORECASE)
                if rate_val != "Not found":
                    clean_str = re.sub(rf"(?:inr|usd|eur|rs\.?|₹|\$)?\s*\b{rate_val}\b", "", clean_str, flags=re.IGNORECASE)
                clean_str = re.sub(r"^\d+\s*[\.\)]?\s+", "", clean_str).strip(" ,|-")

                spec_start = re.search(r"\b(?:\d+\s*(?:hp|inch|in|mm|phase|psi|bar|m|output|kg)|ss\d+|nitrile|cast|mild|grade)\b", clean_str, re.IGNORECASE)
                if spec_start and spec_start.start() > 5:
                    item_name = clean_str[:spec_start.start()].strip(" ,|-")
                    spec_val = clean_str[spec_start.start():].strip(" ,|-")
                else:
                    item_name = clean_str
                    spec_val = "Not found"

                items.append(
                    POExtractedItem(
                        item=item_name or clean_str[:40],
                        quantity=qty_val,
                        specifications=spec_val or "Not found",
                        rate=rate_val,
                        delivery_date=date_val,
                        source_page=rp.page_number,
                        evidence=line_str,
                        confidence=0.90,
                        extraction_method="local_paddleocr_structured_prose",
                    )
                )

        if use_ollama and len(items) == 0:
            try:
                status = await local_llm_service.check_runtime_status()
                if status.get("is_running"):
                    combined = "\n".join(f"[Page {rp.page_number}] {rp.raw_text[:800]}" for rp in raw_pages[:3])
                    llm_prompt = (
                        "Extract ONLY actual procured equipment/material line items (NEVER warranty, legal clauses, or exclusions) as a JSON array.\n"
                        "Fields: item, quantity, specifications, rate, delivery_date, source_page, evidence. "
                        "Use 'Not found' if absent. Return JSON array inside ```json ... ```.\n\n"
                        f"TEXT:\n{combined}"
                    )
                    async with httpx.AsyncClient(timeout=25.0) as client:
                        resp = await client.post(
                            f"{local_llm_service.base_url}/api/generate",
                            json={"model": "llama3.2:3b", "prompt": llm_prompt, "stream": False, "options": {"temperature": 0.0}},
                        )
                        if resp.status_code == 200:
                            raw_llm = resp.json().get("response", "")
                            jm = re.search(r"```json\s*(\[.*?\])\s*```", raw_llm, re.DOTALL) or re.search(r"(\[.*?\])", raw_llm, re.DOTALL)
                            if jm:
                                for obj in json.loads(jm.group(1)):
                                    items.append(
                                        POExtractedItem(
                                            item=str(obj.get("item", "Unknown Item")),
                                            quantity=obj.get("quantity", "Not found"),
                                            specifications=str(obj.get("specifications", "Not found")),
                                            rate=obj.get("rate", "Not found"),
                                            delivery_date=str(obj.get("delivery_date", "Not found")),
                                            source_page=int(obj.get("source_page", 1)),
                                            evidence=str(obj.get("evidence", "Ollama extracted")),
                                            confidence=0.88,
                                            extraction_method="local_llama3.2_structured",
                                        )
                                    )
            except Exception as exc:
                logger.debug(f"LLM prose extraction fallback note: {exc}")

        return items

    @staticmethod
    def _extract_header_metadata(
        raw_pages: List[RawPageData], full_text: str, detected_type: str
    ) -> Dict[str, str]:
        p1 = raw_pages[0].raw_text if raw_pages else full_text
        p2 = raw_pages[1].raw_text if len(raw_pages) > 1 else ""

        # General document number patterns across POs, Quotations, Invoices, PRs, Offers
        doc_no = "Not found"
        for pat in (
            r"(?:ORDER\s*NO\.?|Purchase\s*Order\s*(?:No\.?|Number|#)|PO\s*(?:No\.?|Number|#))\s*[:#-]?\s*([A-Za-z0-9/_-]*\d[A-Za-z0-9/_-]*)",
            r"(?:Quotation\s*(?:No\.?|Ref\.?)|Offer\s*(?:No\.?|Ref\.?)|Proposal\s*(?:No\.?|Ref\.?)|Invoice\s*(?:No\.?|#)|Requirement\s*Ref|PR\s*No\.?)\s*[:#-]?\s*([A-Za-z0-9/:_-]*\d[A-Za-z0-9/:_-]*)",
            r"^([A-Z]{2,8}\s*:\s*[A-Z0-9\s-]{2,20}\s*:\s*\d{4}(?:\s*[–-]\s*\d{4})?)\s*$",
        ):
            m = re.search(pat, p1, re.I | re.M)
            if m:
                doc_no = " ".join(m.group(1).split())
                break

        ref_no = "Not found"
        m_ref = re.search(
            r"(?:Ref(?:\s*Num\.?|\s*No\.?)?)\s*[:#-]\s*([A-Za-z0-9/:_-]*\d[A-Za-z0-9/:_-]*(?:\s+DTD\s+[0-9./-]+)?)",
            p1,
            re.I,
        )
        if m_ref:
            ref_no = " ".join(m_ref.group(1).split())
        elif doc_no != "Not found":
            ref_no = doc_no

        # General Document Date
        doc_date = "Not found"
        m_dt = re.search(
            r"(?:Dt\.?|Date|Offer\s*Date|PO\s*Date)\s*[:#-]?\s*(\d{1,2}[-./](?:[A-Za-z]{3,9}|\d{1,2})[-./]\d{2,4}|\d{4}-\d{2}-\d{2})",
            p1,
            re.I,
        )
        if not m_dt:
            m_dt = re.search(r"\b(\d{2}\.\d{2}\.\d{4}|\d{2}-[A-Za-z]{3}-\d{4}|\d{4}-\d{2}-\d{2})\b", p1)
        if m_dt:
            doc_date = m_dt.group(1).strip()

        # Vendor / Issuer Name (general)
        vendor = "Not found"
        for pat in (
            r"(?:Vendor\s*Name\s*(?:&\s*Address)?|Supplier(?:\s*Name)?|Issued\s*To)\s*[:#-]?\s*\n?\s*([A-Z0-9][^\n\r,]{3,80})",
            r"(?:For|Yours\s*Faithfully\s*,?\s*\n\s*For)\s+([A-Z][A-Za-z0-9\s&.]+(?:COMPANY|PVT\.?\s*LTD\.?|LIMITED|INC\.?|CORP\.?|LLP|GMBH|ENTERPRISES))",
        ):
            m_v = re.search(pat, p1, re.I)
            if m_v:
                vendor = " ".join(m_v.group(1).split()).rstrip(".,")
                break

        # Buyer / Customer / Company Name (general)
        company = "Not found"
        for src in (p1, p2):
            for pat in (
                r"(?:Customer\s*Name|Buyer\s*Name|Bill\s*To|Company\s*Name)\s*[:#-]?\s*([A-Z0-9][^\n\r]{3,80})",
                r"^(M/S\.?\s*[A-Z][A-Za-z0-9\s&.,-]{3,75}(?:LIMITED|LTD\.?|PVT\.?\s*LTD\.?|INC\.?|CORP\.?))\s*$",
                r"^([A-Z][A-Za-z\s&.,-]{3,65}(?:Industries\s+Limited|Limited|Corporation|Inc\.|LLP|GmbH))\s*$",
            ):
                m_c = re.search(pat, src, re.I | re.M)
                if m_c:
                    cand_c = " ".join(m_c.group(1).split()).rstrip(".,")
                    if vendor == "Not found" or cand_c.lower() != vendor.lower():
                        company = cand_c
                        break
            if company != "Not found":
                break

        # General Currency Detection (never assume INR without text evidence)
        currency = "Not found"
        m_cur = re.search(r"Currency\s*[:#-]?\s*(INR|USD|EUR|GBP|JPY|AUD|CAD|SGD)", p1, re.I)
        if m_cur:
            currency = m_cur.group(1).upper()
        elif re.search(r"(?:\bINR\b|₹|\bRs\.?\b)", full_text, re.I):
            currency = "INR"
        elif re.search(r"(?:\bUSD\b|\$)", full_text, re.I):
            currency = "USD"
        elif re.search(r"(?:\bEUR\b|€)", full_text, re.I):
            currency = "EUR"

        return {
            "document_number": doc_no,
            "reference_number": ref_no,
            "document_date": doc_date,
            "vendor_name": vendor,
            "company_name": company,
            "currency": currency,
        }

    @staticmethod
    def _extract_referenced_documents(raw_pages: List[RawPageData]) -> List[Dict[str, Any]]:
        """Detect referenced external documents (e.g., LOI, Layout Drawings, Annexures) without inventing contents."""
        refs: List[Dict[str, Any]] = []
        seen = set()
        pat = re.compile(
            r"((?:TERMS\s+)?AS\s+PER\s+(?:[A-Z0-9][A-Za-z0-9\s/_-]{1,28}(?:LOI|LAYOUT|DRAWING|DRG|ANNEXURE|SCHEDULE|QUOTE|OFFER|ORDER|REF)|LOI)\b|"
            r"AS\s+Per\s+our\s+Layout\s+[A-Za-z0-9\s/_-]{3,35}|"
            r"Refer\s+(?:to\s+)?(?:the\s+)?[A-Za-z0-9\s/_-]{3,35}(?:annexure|schedule|loi|drawing|layout|manual))",
            re.I,
        )
        noise_terms = ("government", "environmental", "safety", "or other", "standard")
        for rp in raw_pages:
            for m in pat.finditer(rp.raw_text):
                phrase = " ".join(m.group(1).split()).strip(" .,)(")
                low = phrase.lower()
                if any(n in low for n in noise_terms):
                    continue
                if "for general terms" in low and len(raw_pages) > 1:
                    continue
                if low not in seen and len(phrase) >= 6:
                    seen.add(low)
                    refs.append({"reference": phrase, "page": rp.page_number})
        return refs

    @staticmethod
    def _extract_commercial_facts(
        raw_pages: List[RawPageData], segments: List[DocumentSegment], full_text: str
    ) -> Dict[str, Any]:
        facts: Dict[str, Any] = {}
        p1 = raw_pages[0].raw_text if raw_pages else ""

        # Payment terms & individual milestone breakdown
        for seg in segments:
            low = seg.text.lower()
            if seg.category == "COMMERCIAL_TERMS" and (
                "payment" in low or "abg" in low or "bank guarantee" in low or "prof" in low or "advance" in low
            ):
                if "payment_terms_summary" not in facts:
                    cleaned = re.sub(r"^(?:Terms\s+of\s+Payment|Payment\s+Terms?)\s*[:#-]?\s*", "", seg.text, flags=re.I)
                    facts["payment_terms_summary"] = cleaned[:400]
                    facts["payment_page"] = seg.source_page
                    facts["payment_evidence"] = seg.text[:450]

                    # Split milestone sentence cleanly (before overdue/interest clauses)
                    milestone_head = re.split(r"\.\s+(?:Timely|Should|The\s+customer)", cleaned)[0]
                    facts["payment_milestones_text"] = milestone_head.strip()
                    facts["payment_percentages"] = re.findall(r"(\d+(?:\.\d+)?)\s*%", milestone_head)

                    # Extract Advance vs Before Delivery vs Completion/PBG milestones dynamically
                    adv_m = re.search(r"(\d+(?:\.\d+)?%\s*(?:against\s+Advance|Adv(?:ance)?\s*(?:ABG|BG|Payment)?[^,.;]*))", milestone_head, re.I)
                    if adv_m:
                        facts["advance_milestone"] = adv_m.group(1).strip()
                    disp_m = re.search(r"(\d+(?:\.\d+)?%\s*(?:before\s+delivery[^.;]*|Prof(?:orma)?\s*Inv[^,.;]*|against\s+dispatch[^,.;]*))", milestone_head, re.I)
                    if disp_m:
                        facts["before_delivery_milestone"] = disp_m.group(1).strip()
                    pbg_m = re.search(r"(\d+(?:\.\d+)?%\s*(?:Compl[^,.;]*|on\s+completion[^,.;]*|against\s+PBG[^,.;]*|retention[^,.;]*))", milestone_head, re.I)
                    if pbg_m:
                        facts["completion_milestone"] = pbg_m.group(1).strip()

                    ovd_m = re.search(r"(interest[^.;]*\d+%[^.;]*|storage\s+charges[^.;]*\d+%[^.;]*)", cleaned, re.I)
                    if ovd_m:
                        facts["overdue_interest"] = ovd_m.group(1).strip()

        if "payment_terms_summary" not in facts:
            m_pay = re.search(r"(\d+%\s*(?:against|Adv)[^\n\r]+(?:ABG|Bank Guarantee|PBG|Proforma Invoice|Net\s*\d+)[^\n\r]*)", full_text, re.I)
            if m_pay:
                facts["payment_terms_summary"] = " ".join(m_pay.group(1).split())
                facts["payment_milestones_text"] = facts["payment_terms_summary"]
                facts["payment_page"] = 1
                facts["payment_evidence"] = facts["payment_terms_summary"]
                facts["payment_percentages"] = re.findall(r"(\d+(?:\.\d+)?)\s*%", facts["payment_terms_summary"])

        # Packing terms
        for seg in segments:
            if seg.category == "COMMERCIAL_TERMS" and "packing" in seg.text.lower() and "hazardous" not in seg.text.lower():
                facts["packing_terms"] = seg.text[:350]
                facts["packing_page"] = seg.source_page
                if "extra" in seg.text.lower():
                    break
        if "packing_terms" not in facts:
            m_pk = re.search(r"(Packing\s+\d+%\s+Extra[^\n\r]*|No\s+charges\s+will\s+be\s+allowed\s+for\s+carriage\s+or\s+packing[^\n\r]*)", full_text, re.I)
            if m_pk:
                facts["packing_terms"] = " ".join(m_pk.group(1).split())
                facts["packing_page"] = 1

        # Price variation / escalation
        for seg in segments:
            low = seg.text.lower()
            if any(k in low for k in ("fluctuation", "no variation in prices", "price variation", "escalation")):
                facts["price_variation"] = seg.text[:400]
                facts["price_variation_page"] = seg.source_page
                break

        # Taxes / IGST / GST / VAT
        m_igst = re.search(r"\b((?:IGST|CGST|SGST|GST|VAT)\s*\d+(?:\.\d+)?%)", p1, re.I)
        if m_igst:
            facts["taxes"] = " ".join(m_igst.group(1).split()).upper()
            facts["taxes_page"] = 1
        else:
            for seg in segments:
                if seg.structured_fields.get("topic") == "taxes" and "gst returns" not in seg.text.lower():
                    facts["taxes"] = seg.text[:300]
                    facts["taxes_page"] = seg.source_page
                    break

        # Validity & Discount
        for seg in segments:
            low = seg.text.lower()
            if seg.structured_fields.get("topic") == "validity" or "valid for a period of" in low:
                facts["validity"] = seg.text[:300]
                facts["validity_page"] = seg.source_page
            if "discount" in low and seg.category == "COMMERCIAL_TERMS":
                facts["discount"] = seg.text[:250]
                facts["discount_page"] = seg.source_page

        # Total amount (strictly real printed numbers only)
        m_tot = re.search(r"(?:Total\s+Amount|Grand\s+Total|Total\s+Value)\s*[:#-]?\s*(?:INR|USD|EUR|Rs\.?|₹|\$)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)", full_text, re.I)
        facts["total_amount"] = m_tot.group(1) if m_tot else "Not found"

        return facts

    @staticmethod
    def _extract_delivery_facts(
        raw_pages: List[RawPageData], segments: List[DocumentSegment], full_text: str, doc_date: Optional[str]
    ) -> Dict[str, Any]:
        facts: Dict[str, Any] = {}
        p1 = raw_pages[0].raw_text if raw_pages else ""

        # Incoterms / Delivery Basis (general: FOB / Ex-Works / CIF / DDP / Site)
        m_fob = re.search(r"(?:FOB|Incoterms|Delivery\s*Basis)\s*[:#-]\s*([^\n\r]+)", p1, re.I)
        if m_fob and len(m_fob.group(1).strip()) >= 3:
            facts["delivery_basis"] = " ".join(m_fob.group(1).split())
            facts["delivery_basis_page"] = 1
            facts["delivery_basis_evidence"] = f"Delivery/FOB: {facts['delivery_basis']}"
        else:
            for seg in segments:
                if seg.structured_fields.get("delivery_basis") or "ex-works" in seg.text.lower():
                    facts["delivery_basis"] = seg.structured_fields.get("delivery_basis", seg.text[:80])
                    facts["delivery_basis_page"] = seg.source_page
                    facts["delivery_basis_evidence"] = seg.text[:350]
                    break

        # Delivery time / weeks or days
        for seg in segments:
            if seg.category == "DELIVERY_TERMS" and re.search(r"\d+\s+(?:weeks?|days?)", seg.text, re.I) and "penalty" not in seg.text.lower():
                facts["delivery_schedule"] = seg.text[:350]
                if seg.structured_fields.get("duration_weeks"):
                    facts["delivery_weeks"] = seg.structured_fields["duration_weeks"]
                if seg.structured_fields.get("duration_days"):
                    facts["delivery_days"] = seg.structured_fields["duration_days"]
                facts["delivery_schedule_page"] = seg.source_page
                break

        # Transport & Carrier & Freight & Insurance
        m_car = re.search(r"Carrier\s*[:#-]\s*([^\n\r]+)", p1, re.I)
        if m_car and m_car.group(1).strip():
            facts["transport_carrier"] = " ".join(m_car.group(1).split())
            facts["transport_page"] = 1
        else:
            for seg in segments:
                if "transportation" in seg.text.lower() or "dispatch details" in seg.text.lower():
                    facts["transport_carrier"] = seg.text[:250]
                    facts["transport_page"] = seg.source_page
                    break

        m_frt = re.search(r"Freight\s*[:#-]\s*([^\n\r]+)", p1, re.I)
        if m_frt and m_frt.group(1).strip():
            facts["freight"] = m_frt.group(1).strip()

        for seg in segments:
            low = seg.text.lower()
            if "transit insurance" in low or ("insurance" in low and seg.category == "DELIVERY_TERMS"):
                facts["insurance"] = seg.text[:300]
                facts["insurance_page"] = seg.source_page
            if "penalty at the rate" in low or "delayed delivery" in low or "liquidated damages" in low:
                facts["delay_penalty"] = seg.text[:350]
                facts["delay_penalty_page"] = seg.source_page

        return facts

    @staticmethod
    def _extract_warranty_facts(segments: List[DocumentSegment], full_text: str) -> Dict[str, Any]:
        facts: Dict[str, Any] = {}
        exclusions: List[str] = []

        m_w = re.search(r"WARRANTY\s*[:#-]\s*([^\n\r]+(?:\n[^\n\r]+)?)", full_text, re.I)
        if m_w and "months" in m_w.group(1).lower():
            facts["summary"] = " ".join(m_w.group(1).split())
            m_num = re.search(r"(\d+)\s*months?", facts["summary"], re.I)
            facts["duration_months"] = int(m_num.group(1)) if m_num else 12
            facts["warranty_page"] = 1

        for seg in segments:
            if seg.category == "WARRANTY_TERMS":
                low = seg.text.lower()
                if "not valid for" in low or "null & void" in low or "null and void" in low or "consequential loss" in low or "excludes" in low:
                    exclusions.append(seg.text)
                    facts.setdefault("exclusions_page", seg.source_page)
                elif "months" in low or "standard warranty" in low:
                    if "summary" not in facts:
                        facts["summary"] = seg.text[:380]
                        facts["warranty_page"] = seg.source_page
                    if seg.structured_fields.get("duration_months") and "duration_months" not in facts:
                        facts["duration_months"] = seg.structured_fields["duration_months"]

        if exclusions:
            facts["exclusions"] = " ".join(exclusions)[:700]
        return facts

    @staticmethod
    def _extract_installation_facts(
        segments: List[DocumentSegment], full_text: str, items: List[POExtractedItem]
    ) -> Dict[str, Any]:
        facts: Dict[str, Any] = {}
        m_inst = re.search(r"Note\s+to\s+Vendor\s*[:#-]\s*([^\n\r]+)", full_text, re.I)
        if m_inst and "installation" in m_inst.group(1).lower():
            facts["installation_summary"] = " ".join(m_inst.group(1).split()).split("WARRANTY")[0].strip(" .")
            facts["installation_page"] = 1
        elif "installation and training is included" in full_text.lower():
            facts["installation_summary"] = "Installation and Training Included in Basic"
            facts["installation_page"] = 1

        for seg in segments:
            low = seg.text.lower()
            if "erection charge" in low or "boarding and lodging" in low or ("installation" in low and seg.category == "INSTALLATION_COMMISSIONING"):
                facts.setdefault("erection_terms", seg.text[:350])
                facts.setdefault("erection_page", seg.source_page)
            elif ("erection" in low or "commissioning" in low) and seg.category == "SCOPE_OF_SUPPLY":
                facts.setdefault("erection_exclusion", seg.text[:350])
                facts.setdefault("erection_exclusion_page", seg.source_page)

        for it in items:
            if "training" in it.item.lower():
                facts["training_item"] = f"{it.item} (Qty: {it.quantity})"
                facts["training_page"] = it.source_page
        return facts

    @staticmethod
    def _extract_contractual_facts(segments: List[DocumentSegment]) -> Dict[str, Any]:
        """Extract all contractual clauses generically without company/city hardcoding."""
        facts: Dict[str, Any] = {}
        clauses_summary: List[str] = []
        for seg in segments:
            if seg.category in ("CONTRACTUAL_CLAUSES", "INSTALLATION_COMMISSIONING", "COMMERCIAL_TERMS"):
                low = seg.text.lower()
                if "arbitration" in low and "dispute_resolution" not in facts:
                    facts["dispute_resolution"] = seg.text[:400]
                    facts["dispute_page"] = seg.source_page
                    facts["dispute_city"] = seg.structured_fields.get("jurisdiction_city")
                elif "jurisdiction" in low and "court" in low and "jurisdiction" not in facts:
                    facts["jurisdiction"] = seg.text[:400]
                    facts["jurisdiction_page"] = seg.source_page
                    facts["jurisdiction_city"] = seg.structured_fields.get("jurisdiction_city")
                elif ("force majeure" in low or seg.structured_fields.get("contractual_duration_days")) and "force_majeure" not in facts:
                    facts["force_majeure"] = seg.text[:400]
                    facts["force_majeure_page"] = seg.source_page
                    facts["force_majeure_days"] = seg.structured_fields.get("contractual_duration_days")
                elif ("inspection" in low or "acceptance" in low) and "acceptance" in low and "inspection_acceptance" not in facts:
                    facts["inspection_acceptance"] = seg.text[:400]
                    facts["inspection_page"] = seg.source_page
                elif ("cancellation" in low or "forfeiture" in low or "terminate" in low or "cancel order" in low) and "cancellation" not in facts:
                    facts["cancellation"] = seg.text[:400]
                    facts["cancellation_page"] = seg.source_page
                elif ("intellectual property" in low or "confidential" in low or "drawings and specifications supplied" in low) and "ip_confidentiality" not in facts:
                    facts["ip_confidentiality"] = seg.text[:400]
                    facts["ip_page"] = seg.source_page
                elif ("consequential loss" in low or "indemnify" in low or "liability" in low) and "liability_indemnity" not in facts:
                    facts["liability_indemnity"] = seg.text[:400]
                    facts["liability_page"] = seg.source_page

            if seg.category == "CONTRACTUAL_CLAUSES":
                clauses_summary.append(seg.text[:140])

        facts["total_contractual_clauses"] = len([s for s in segments if s.category == "CONTRACTUAL_CLAUSES"])
        facts["sample_clauses"] = clauses_summary[:8]
        return facts
