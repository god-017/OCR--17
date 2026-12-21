"""
Phase 7 — Reproducible OCR Benchmark Suite (PaddleOCR PP-OCRv6 vs PP-StructureV3).
Creates a reproducible synthetic benchmark dataset with verified ground truth under
`backend/tests/benchmark_dataset/` and measures:
- Character Error Rate (CER)
- Word Error Rate (WER)
- Table cell accuracy
- PO field extraction accuracy
- Page processing time (ms) & Total document processing time (ms)
- Peak RAM (MB) & Peak VRAM (MB)
- Failed page count
Outputs:
- OCR_BENCHMARK_RESULTS.csv
- OCR_BENCHMARK_REPORT.md
"""
import csv
import io
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import fitz  # PyMuPDF
import numpy as np
import psutil
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
os.environ.setdefault("PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT", "False")

from app.services.ocr.registry import get_ocr_registry  # noqa: E402
from app.schemas.ocr_schemas import NormalizedOCRResult  # noqa: E402

DATASET_DIR = Path(__file__).resolve().parent / "backend" / "tests" / "benchmark_dataset"
DATASET_DIR.mkdir(parents=True, exist_ok=True)


def levenshtein_distance(seq1: List[str], seq2: List[str]) -> int:
    n, m = len(seq1), len(seq2)
    if n == 0:
        return m
    if m == 0:
        return n
    prev = list(range(m + 1))
    for i in range(1, n + 1):
        curr = [i] + [0] * m
        for j in range(1, m + 1):
            cost = 0 if seq1[i - 1] == seq2[j - 1] else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return prev[m]


def compute_cer(reference: str, hypothesis: str) -> float:
    ref_norm = " ".join(reference.strip().lower().split())
    hyp_norm = " ".join(hypothesis.strip().lower().split())
    if not ref_norm:
        return 0.0 if not hyp_norm else 1.0
    dist = levenshtein_distance(list(ref_norm), list(hyp_norm))
    return round(min(1.0, dist / float(len(ref_norm))), 4)


def compute_wer(reference: str, hypothesis: str) -> float:
    ref_words = re.findall(r"\S+", reference.strip().lower())
    hyp_words = re.findall(r"\S+", hypothesis.strip().lower())
    if not ref_words:
        return 0.0 if not hyp_words else 1.0
    dist = levenshtein_distance(ref_words, hyp_words)
    return round(min(1.0, dist / float(len(ref_words))), 4)


def get_nvidia_vram_mb() -> float:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2,
        )
        vals = [float(x.strip()) for x in out.splitlines() if x.strip()]
        return max(vals) if vals else 0.0
    except Exception:
        return 0.0


def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(name, size)
    except Exception:
        return ImageFont.load_default()


def render_po_image(
    items: List[Dict[str, str]],
    po_num: str = "PO-2026-8812",
    date_str: str = "2026-12-15",
    vendor: str = "Apex Engineering Solutions Pvt Ltd",
    currency: str = "INR",
    page_label: str = "Page 1 of 1",
    font_name: str = "arial.ttf",
    bold_font_name: str = "arialbd.ttf",
) -> Tuple[Image.Image, str, List[List[str]], List[str]]:
    f_title = _font(bold_font_name, 26)
    f_hdr = _font(bold_font_name, 20)
    f_bold = _font(bold_font_name, 17)
    f_reg = _font(font_name, 17)

    width = 1280
    height = max(1200, 420 + len(items) * 55)
    img = Image.new("RGB", (width, height), (255, 255, 255))
    d = ImageDraw.Draw(img)

    d.rectangle([(40, 40), (width - 40, height - 40)], outline=(0, 0, 0), width=2)
    d.text((60, 60), "PURCHASE ORDER", fill=(0, 0, 0), font=f_title)
    d.text((width - 200, 65), page_label, fill=(0, 0, 0), font=f_reg)
    d.text((60, 105), f"PO Number: {po_num}", fill=(0, 0, 0), font=f_hdr)
    d.text((60, 140), f"Date: {date_str} | Currency: {currency}", fill=(0, 0, 0), font=f_reg)
    d.text((60, 170), f"Vendor: {vendor}", fill=(0, 0, 0), font=f_reg)

    # Table
    y = 230
    headers = ["Item Description", "Specification", "Quantity", "Unit Rate", "Delivery Date"]
    col_x = [60, 420, 660, 820, 1000, width - 60]
    d.rectangle([(col_x[0], y), (col_x[-1], y + 44)], fill=(235, 235, 235), outline=(0, 0, 0), width=1)
    for c_i, h_txt in enumerate(headers):
        d.text((col_x[c_i] + 10, y + 12), h_txt, fill=(0, 0, 0), font=f_bold)
        if c_i > 0:
            d.line([(col_x[c_i], y), (col_x[c_i], y + 44)], fill=(0, 0, 0), width=1)

    table_rows: List[List[str]] = [headers]
    expected_fields: List[str] = [po_num]
    y += 44
    for it in items:
        d.rectangle([(col_x[0], y), (col_x[-1], y + 48)], outline=(0, 0, 0), width=1)
        row_vals = [it["item"], it["spec"], it["qty"], it["rate"], it["date"]]
        for c_i, val in enumerate(row_vals):
            d.text((col_x[c_i] + 10, y + 14), val, fill=(0, 0, 0), font=f_reg)
            if c_i > 0:
                d.line([(col_x[c_i], y), (col_x[c_i], y + 48)], fill=(0, 0, 0), width=1)
        table_rows.append(row_vals)
        expected_fields.extend([it["item"], it["qty"], it["rate"], it["date"]])
        y += 48

    y += 35
    d.text((60, y), "Terms: Net 30 Days. Delivery to Warehouse Sector 4.", fill=(0, 0, 0), font=f_reg)

    ref_lines = [
        f"PURCHASE ORDER {page_label}",
        f"PO Number: {po_num}",
        f"Date: {date_str} | Currency: {currency}",
        f"Vendor: {vendor}",
        " ".join(headers),
    ] + [" ".join(r) for r in table_rows[1:]] + ["Terms: Net 30 Days. Delivery to Warehouse Sector 4."]

    return img, "\n".join(ref_lines), table_rows, expected_fields


def build_benchmark_dataset() -> List[Dict[str, Any]]:
    base_items = [
        {"item": "Industrial Centrifugal Pump", "spec": "5 HP 3 Phase", "qty": "25", "rate": "45000", "date": "2026-12-15"},
        {"item": "Stainless Steel Gate Valve", "spec": "2 Inch SS316", "qty": "100", "rate": "3200", "date": "2026-12-20"},
    ]
    dense_items = [
        {"item": "Industrial Centrifugal Pump", "spec": "5 HP 3 Phase", "qty": "25", "rate": "45000", "date": "2026-12-15"},
        {"item": "Stainless Steel Gate Valve", "spec": "2 Inch SS316", "qty": "100", "rate": "3200", "date": "2026-12-20"},
        {"item": "High Pressure Hydraulic Hose", "spec": "5000 PSI 10m", "qty": "200", "rate": "1500", "date": "2026-12-10"},
        {"item": "Digital Pressure Transmitter", "spec": "0-100 Bar 4-20mA", "qty": "30", "rate": "18500", "date": "2026-12-25"},
        {"item": "Cast Iron Check Valve", "spec": "4 Inch Flanged", "qty": "40", "rate": "5600", "date": "2026-12-18"},
        {"item": "Rotary Air Compressor", "spec": "15 HP 10 Bar", "qty": "5", "rate": "125000", "date": "2026-12-28"},
    ]

    cases: List[Dict[str, Any]] = []

    # 1. Digital PDF (text layer)
    p1_digital = DATASET_DIR / "01_digital_po.pdf"
    doc = fitz.open()
    pg = doc.new_page(width=595, height=842)
    digital_text_lines = [
        "PURCHASE ORDER",
        "PO Number: PO-2026-8812 | Date: 2026-12-15 | Currency: INR",
        "Vendor: Apex Engineering Solutions Pvt Ltd",
        "Item Description | Specification | Quantity | Unit Rate | Delivery Date",
        "Industrial Centrifugal Pump | 5 HP 3 Phase | 25 | 45000 | 2026-12-15",
        "Stainless Steel Gate Valve | 2 Inch SS316 | 100 | 3200 | 2026-12-20",
        "Terms: Net 30 Days. Delivery to Warehouse Sector 4.",
    ]
    y_pt = 60
    for ln in digital_text_lines:
        pg.insert_text(fitz.Point(40, y_pt), ln, fontsize=10)
        y_pt += 20
    doc.save(str(p1_digital))
    doc.close()
    cases.append({
        "case_id": "digital_pdf",
        "category": "Digital PDF (Rasterized Page OCR Check)",
        "file": p1_digital,
        "type": "pdf",
        "reference_text": "\n".join(digital_text_lines),
        "expected_fields": ["PO-2026-8812", "Industrial Centrifugal Pump", "25", "45000", "2026-12-15", "Stainless Steel Gate Valve", "100", "3200"],
        "table_rows": [],
    })

    # 2. Scanned PDF
    img_clear, ref_clear, tbl_clear, fields_clear = render_po_image(base_items)
    p2_scanned = DATASET_DIR / "02_scanned_po.pdf"
    doc = fitz.open()
    buf = io.BytesIO()
    img_clear.save(buf, format="PNG")
    pg = doc.new_page(width=img_clear.width * 72 / 150, height=img_clear.height * 72 / 150)
    pg.insert_image(pg.rect, stream=buf.getvalue())
    doc.save(str(p2_scanned))
    doc.close()
    cases.append({
        "case_id": "scanned_pdf",
        "category": "Scanned PDF",
        "file": p2_scanned,
        "type": "pdf",
        "reference_text": ref_clear,
        "expected_fields": fields_clear,
        "table_rows": tbl_clear,
    })

    # 3. Mobile-photographed PO (tilt 2.0 deg + uneven illumination gradient + blur + JPEG)
    arr = np.array(img_clear.rotate(2.0, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=(245, 245, 245)), dtype=np.float32)
    grad = np.linspace(0.78, 1.0, arr.shape[1])
    arr = np.clip(arr * grad[np.newaxis, :, np.newaxis], 0, 255).astype(np.uint8)
    img_mobile = Image.fromarray(arr).filter(ImageFilter.GaussianBlur(radius=0.5))
    p3_mobile = DATASET_DIR / "03_mobile_photo_po.jpg"
    img_mobile.save(str(p3_mobile), "JPEG", quality=82)
    cases.append({
        "case_id": "mobile_photo",
        "category": "Mobile-Photographed PO",
        "file": p3_mobile,
        "type": "image",
        "reference_text": ref_clear,
        "expected_fields": fields_clear,
        "table_rows": tbl_clear,
    })

    # 4. Multipage Scanned PDF (2 pages)
    img_mp1, ref_mp1, tbl_mp1, fields_mp1 = render_po_image([base_items[0]], page_label="Page 1 of 2")
    img_mp2, ref_mp2, tbl_mp2, fields_mp2 = render_po_image([base_items[1]], page_label="Page 2 of 2")
    p4_multi = DATASET_DIR / "04_multipage_po.pdf"
    doc = fitz.open()
    for im in (img_mp1, img_mp2):
        b = io.BytesIO()
        im.save(b, format="PNG")
        pg = doc.new_page(width=im.width * 72 / 150, height=im.height * 72 / 150)
        pg.insert_image(pg.rect, stream=b.getvalue())
    doc.save(str(p4_multi))
    doc.close()
    cases.append({
        "case_id": "multipage_pdf",
        "category": "Multipage Document (2 Pages)",
        "file": p4_multi,
        "type": "pdf",
        "reference_text": ref_mp1 + "\n" + ref_mp2,
        "expected_fields": list(set(fields_mp1 + fields_mp2)),
        "table_rows": tbl_mp1 + tbl_mp2[1:],
    })

    # 5. Rotated Page (+6.5 deg)
    img_rot = img_clear.rotate(6.5, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=(255, 255, 255))
    p5_rot = DATASET_DIR / "05_rotated_po.png"
    img_rot.save(str(p5_rot), "PNG")
    cases.append({
        "case_id": "rotated_page",
        "category": "Rotated Page (+6.5 deg)",
        "file": p5_rot,
        "type": "image",
        "reference_text": ref_clear,
        "expected_fields": fields_clear,
        "table_rows": tbl_clear,
    })

    # 6. Low-Resolution Scan (downsampled 3x -> ~426x400px)
    w, h = img_clear.size
    img_low = img_clear.resize((w // 3, h // 3), resample=Image.Resampling.BILINEAR)
    p6_low = DATASET_DIR / "06_low_res_po.png"
    img_low.save(str(p6_low), "PNG")
    cases.append({
        "case_id": "low_res",
        "category": "Low-Resolution Scan (~72 DPI)",
        "file": p6_low,
        "type": "image",
        "reference_text": ref_clear,
        "expected_fields": fields_clear,
        "table_rows": tbl_clear,
    })

    # 7. Dense Table (6 rows x 5 cols)
    img_dense, ref_dense, tbl_dense, fields_dense = render_po_image(dense_items, po_num="PO-2026-9901")
    p7_dense = DATASET_DIR / "07_dense_table_po.png"
    img_dense.save(str(p7_dense), "PNG")
    cases.append({
        "case_id": "dense_table",
        "category": "Dense Table (6 Rows x 5 Cols)",
        "file": p7_dense,
        "type": "image",
        "reference_text": ref_dense,
        "expected_fields": fields_dense,
        "table_rows": tbl_dense,
    })

    # 8. Mixed-Language Document (English + European Latin accents supported by PP-OCRv6)
    mixed_items = [
        {"item": "Pompe Centrifuge Industrielle", "spec": "5 HP 3 Phase", "qty": "15", "rate": "480", "date": "2026-12-18"},
        {"item": "Vanne Acier Inoxydable", "spec": "50 mm DN50", "qty": "60", "rate": "85", "date": "2026-12-22"},
    ]
    img_mix, ref_mix, tbl_mix, fields_mix = render_po_image(
        mixed_items,
        po_num="PO-EU-2026-104",
        vendor="Société Générale Équipement München",
        currency="EUR",
    )
    p8_mix = DATASET_DIR / "08_mixed_lang_po.png"
    img_mix.save(str(p8_mix), "PNG")
    cases.append({
        "case_id": "mixed_language",
        "category": "Mixed-Language (EN + French/German Latin)",
        "file": p8_mix,
        "type": "image",
        "reference_text": ref_mix,
        "expected_fields": fields_mix + ["Société", "München"],
        "table_rows": tbl_mix,
    })

    # 9. Experimental Handwritten Bill (Segoe Script font simulation)
    hw_items = [
        {"item": "Hydraulic Pump Seal", "spec": "Standard NBR", "qty": "12", "rate": "450", "date": "2026-12-14"},
        {"item": "Copper Gasket Ring", "spec": "2 Inch", "qty": "30", "rate": "120", "date": "2026-12-14"},
    ]
    img_hw, ref_hw, tbl_hw, fields_hw = render_po_image(
        hw_items,
        po_num="BILL-2026-44",
        vendor="Kiran Hardware Store",
        font_name="segoesc.ttf",
        bold_font_name="segoescb.ttf",
    )
    p9_hw = DATASET_DIR / "09_handwritten_bill_exp.png"
    img_hw.save(str(p9_hw), "PNG")
    cases.append({
        "case_id": "handwritten_experimental",
        "category": "Handwritten Bill (Experimental Cursive)",
        "file": p9_hw,
        "type": "image",
        "reference_text": ref_hw,
        "expected_fields": fields_hw,
        "table_rows": tbl_hw,
    })

    # Persist ground truth metadata
    gt_meta = [
        {k: (str(v) if isinstance(v, Path) else v) for k, v in c.items()}
        for c in cases
    ]
    (DATASET_DIR / "ground_truth.json").write_text(json.dumps(gt_meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return cases


def evaluate_table_cell_accuracy(expected_rows: List[List[str]], norm_pages: List[NormalizedOCRResult], full_text: str) -> float:
    if not expected_rows:
        return 0.0
    flat_cells = [c.strip().lower() for row in expected_rows for c in row if c.strip()]
    if not flat_cells:
        return 0.0

    # If structured tables exist, match against extracted table cells; otherwise check presence in page text
    extracted_cells_text = []
    for p in norm_pages:
        for t in p.tables:
            for r in t.rows:
                extracted_cells_text.extend([c.strip().lower() for c in r if c.strip()])

    haystack = " ".join(extracted_cells_text) if extracted_cells_text else full_text.lower()
    matched = sum(1 for cell in flat_cells if cell in haystack)
    return round(100.0 * matched / len(flat_cells), 1)


def run_benchmark():
    registry = get_ocr_registry()
    registry.initialize_startup_pipelines(preload_structure=True)
    cases = build_benchmark_dataset()
    proc = psutil.Process(os.getpid())

    engines_to_test = [
        ("paddleocr", "PaddleOCR 3.7.0 (PP-OCRv6)"),
        ("pp_structurev3", "PaddleOCR 3.7.0 (PP-StructureV3)"),
    ]

    records: List[Dict[str, Any]] = []
    cold_latencies: Dict[str, float] = {}

    # Measure true cold inference (first call after singleton init) on 02_scanned_po.pdf
    scanned_case = next(c for c in cases if c["case_id"] == "scanned_pdf")
    _doc = fitz.open(str(scanned_case["file"]))
    _cold_png = _doc[0].get_pixmap(dpi=200).tobytes("png")
    _doc.close()
    for eng_id, _eng_label in engines_to_test:
        cold_norm = registry.run_local_ocr(
            image_bytes=_cold_png,
            preferred_engine=eng_id,
            document_id="cold_probe",
            page_number=1,
            preprocess=True,
        )
        cold_latencies[eng_id] = round(cold_norm.processing_time_ms, 1)
        print(f"[COLD PROBE] [{eng_id:<14}] cold_page_ms={cold_latencies[eng_id]:.1f}ms")

    for case in cases:
        file_path: Path = case["file"]
        # Render PDF pages at 200 DPI once so both engines process identical image bytes
        page_images: List[Tuple[int, bytes]] = []
        if case["type"] == "pdf":
            doc = fitz.open(str(file_path))
            for idx in range(len(doc)):
                pix = doc[idx].get_pixmap(dpi=200)
                page_images.append((idx + 1, pix.tobytes("png")))
            doc.close()
        else:
            page_images.append((1, file_path.read_bytes()))

        for eng_id, eng_label in engines_to_test:
            ram_before = proc.memory_info().rss / (1024 ** 2)
            peak_ram = ram_before
            peak_vram = get_nvidia_vram_mb()
            psutil.cpu_percent(interval=None)

            t_start = time.perf_counter()
            page_norms: List[NormalizedOCRResult] = []
            page_times: List[float] = []
            failed_pages = 0

            for p_num, img_bytes in page_images:
                norm = registry.run_local_ocr(
                    image_bytes=img_bytes,
                    preferred_engine=eng_id,
                    document_id=case["case_id"],
                    page_number=p_num,
                    preprocess=True,
                )
                page_norms.append(norm)
                page_times.append(norm.processing_time_ms)
                if norm.extraction_status == "failed":
                    failed_pages += 1
                cur_ram = proc.memory_info().rss / (1024 ** 2)
                if cur_ram > peak_ram:
                    peak_ram = cur_ram
                cur_vram = get_nvidia_vram_mb()
                if cur_vram > peak_vram:
                    peak_vram = cur_vram

            total_ms = (time.perf_counter() - t_start) * 1000.0
            cpu_pct = psutil.cpu_percent(interval=None)
            avg_page_ms = sum(page_times) / max(1, len(page_times))
            combined_text = "\n".join(p.page_text for p in page_norms if p.page_text)

            cer = compute_cer(case["reference_text"], combined_text)
            wer = compute_wer(case["reference_text"], combined_text)

            exp_fields = case["expected_fields"]
            fields_hit = sum(1 for f in exp_fields if f.lower() in combined_text.lower())
            po_field_acc = round(100.0 * fields_hit / max(1, len(exp_fields)), 1)

            tbl_acc = evaluate_table_cell_accuracy(case["table_rows"], page_norms, combined_text)

            rec = {
                "case_id": case["case_id"],
                "category": case["category"],
                "engine_id": eng_id,
                "engine_label": eng_label,
                "pages": len(page_images),
                "cer": cer,
                "wer": wer,
                "table_cell_accuracy_pct": tbl_acc if case["table_rows"] else "N/A",
                "po_field_accuracy_pct": po_field_acc,
                "cold_page_ms": cold_latencies[eng_id],
                "warm_page_ms": round(avg_page_ms, 1),
                "total_doc_ms": round(total_ms, 1),
                "cpu_pct": round(cpu_pct, 1),
                "peak_ram_mb": round(peak_ram, 1),
                "vram_mb": round(peak_vram, 1),
                "failed_pages": failed_pages,
            }
            records.append(rec)
            print(
                f"[{case['case_id']:<24}] [{eng_id:<14}] CER={cer:.4f} WER={wer:.4f} "
                f"PO_Acc={po_field_acc:>5}% Tbl_Acc={str(rec['table_cell_accuracy_pct']):>5} "
                f"Warm={avg_page_ms:>7.1f}ms CPU={cpu_pct:>5.1f}% RAM={peak_ram:>6.1f}MB"
            )

    # Save CSV
    csv_path = Path("OCR_FINAL_BENCHMARK_RESULTS.csv")
    fieldnames = list(records[0].keys())
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)

    # Load concurrent Ollama metrics if measured
    conc_json = Path("concurrent_resource_metrics.json")
    conc_data = json.loads(conc_json.read_text(encoding="utf-8")) if conc_json.exists() else {}

    # Generate OCR_FINAL_BENCHMARK_REPORT.md comparing against baseline
    baseline_latency = {"paddleocr": 28317.9, "pp_structurev3": 72625.6}
    md_lines = [
        "# OCR FINAL BENCHMARK REPORT (POST-OPTIMIZATION)",
        "**Benchmark Date**: 2026-12-03  ",
        "**Hardware**: Windows 11 x64, Intel i5-13450HX (10C/16T), 23.71 GB RAM, RTX 3050 6GB (reserved for Ollama)  ",
        "**Dataset**: `backend/tests/benchmark_dataset/` (identical 9 categories + `ground_truth.json`)  ",
        "**CSV Data**: [`OCR_FINAL_BENCHMARK_RESULTS.csv`](file:///D:/ocrllm/OCR_FINAL_BENCHMARK_RESULTS.csv)",
        "",
        "---",
        "",
        "## 1. Per-Document Measured Results (Post-Optimization)",
        "",
        "| Category | Engine | Pages | CER ↓ | WER ↓ | Table Cell Acc ↑ | PO Field Acc ↑ | Cold (ms) | Warm Page (ms) | Total (ms) | CPU % | Peak RAM (MB) | VRAM (MB) | Failed |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in records:
        tbl_str = f"{r['table_cell_accuracy_pct']}%" if r["table_cell_accuracy_pct"] != "N/A" else "N/A"
        md_lines.append(
            f"| {r['category']} | `{r['engine_label']}` | {r['pages']} | {r['cer']:.4f} | {r['wer']:.4f} | "
            f"{tbl_str} | {r['po_field_accuracy_pct']}% | {r['cold_page_ms']:.1f} | {r['warm_page_ms']:.1f} | "
            f"{r['total_doc_ms']:.1f} | {r['cpu_pct']:.1f}% | {r['peak_ram_mb']:.1f} | {r['vram_mb']:.1f} | {r['failed_pages']} |"
        )

    md_lines.extend([
        "",
        "---",
        "",
        "## 2. Aggregate Before vs. After Optimization Comparison (8 Standard Categories)",
        "",
        "| Engine | Baseline Page Latency | Optimized Cold Latency | Optimized Warm Page Latency | Speedup | Mean CER | Mean WER | Mean PO Field Acc | Mean Table Acc (Table Cases) | Peak RAM (MB) | Experimental Handwriting PO Acc |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for eng_id, eng_label in engines_to_test:
        std_recs = [r for r in records if r["engine_id"] == eng_id and r["case_id"] != "handwritten_experimental"]
        tbl_recs = [r for r in std_recs if r["table_cell_accuracy_pct"] != "N/A"]
        hw_recs = [r for r in records if r["engine_id"] == eng_id and r["case_id"] == "handwritten_experimental"]
        mean_cer = sum(r["cer"] for r in std_recs) / len(std_recs)
        mean_wer = sum(r["wer"] for r in std_recs) / len(std_recs)
        mean_po = sum(r["po_field_accuracy_pct"] for r in std_recs) / len(std_recs)
        mean_tbl = sum(float(r["table_cell_accuracy_pct"]) for r in tbl_recs) / max(1, len(tbl_recs))
        mean_warm = sum(r["warm_page_ms"] for r in std_recs) / len(std_recs)
        base_ms = baseline_latency[eng_id]
        speedup = base_ms / max(1.0, mean_warm)
        max_ram = max(r["peak_ram_mb"] for r in records if r["engine_id"] == eng_id)
        hw_acc = hw_recs[0]["po_field_accuracy_pct"] if hw_recs else 0.0
        md_lines.append(
            f"| `{eng_label}` | {base_ms:.1f} ms | {cold_latencies[eng_id]:.1f} ms | **{mean_warm:.1f} ms** | **{speedup:.2f}x** | "
            f"{mean_cer:.4f} | {mean_wer:.4f} | {mean_po:.1f}% | {mean_tbl:.1f}% | {max_ram:.1f} | {hw_acc}% |"
        )

    if conc_data:
        md_lines.extend([
            "",
            "---",
            "",
            "## 3. Concurrent Ollama + OCR Latency Summary",
            "",
            "| Scenario | Ollama LLM Latency (ms) | Ollama Embed Latency (ms) | System CPU % | Process RAM (MB) | GPU VRAM (MB) |",
            "|---|---:|---:|---:|---:|---:|",
        ])
        for k, v in conc_data.items():
            md_lines.append(
                f"| `{k}` | {v.get('llm_ms', 'N/A')} | {v.get('embed_ms', 'N/A')} | {v.get('system_cpu_pct', 'N/A')}% | {v.get('process_ram_mb', 'N/A')} | {v.get('gpu_vram_mb', 'N/A')} |"
            )

    Path("OCR_FINAL_BENCHMARK_REPORT.md").write_text("\n".join(md_lines), encoding="utf-8")
    print("\nSaved OCR_FINAL_BENCHMARK_RESULTS.csv and OCR_FINAL_BENCHMARK_REPORT.md")


if __name__ == "__main__":
    run_benchmark()
