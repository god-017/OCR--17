"""
FastAPI Routes for Purchase Order Comparison Module.
Enforces 100% on-device processing and company data privacy.
"""
import io
import json
import logging
from pathlib import Path
from typing import Optional, Dict
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, Response, status
from fastapi.responses import StreamingResponse

from app.config import settings
from app.schemas.po_schemas import (
    POComparisonReport, PODocumentData, POChatRequest, POChatResponse
)
from app.services.auth import AuthenticatedUser, require_analyst_or_admin
from app.services.logging_config import audit_log
from app.services.po_extractor import POExtractor
from app.services.po_comparator import POComparator
from app.services.po_exporter import POExporter
from app.services.local_llm import local_llm_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/po-comparison", tags=["Purchase Order Comparison"])

# In-memory storage for active session reports (keyed by comparison_id)
_report_cache: Dict[str, POComparisonReport] = {}

@router.get("/privacy-status")
def get_privacy_status():
    """Verify local privacy status for company document workflows."""
    return {
        "status": "LOCAL_PROCESSING_ACTIVE",
        "notice": "LOCAL PROCESSING — COMPANY DOCUMENTS STAY ON THIS DEVICE",
        "cloud_ocr_permitted": False,
        "external_network_calls": False,
        "supported_formats": ["PDF (Text & Scanned)", "PNG", "JPG", "JPEG", "TIFF", "DOCX"]
    }

@router.post("/compare-files", response_model=POComparisonReport)
async def compare_purchase_order_files(
    requirement_file: UploadFile = File(..., description="Requirement Document (PDF, Image, or DOCX)"),
    po_file: UploadFile = File(..., description="Purchase Order Document (PDF, Image, or DOCX)"),
    current_user: AuthenticatedUser = Depends(require_analyst_or_admin),
):
    """
    Upload and compare a Requirement Document and Purchase Order.
    Processes documents 100% locally using PaddleOCR (PP-OCRv6 & PP-StructureV3), PyMuPDF, and Llama 3.2.
    """
    try:
        req_bytes = await requirement_file.read()
        po_bytes = await po_file.read()
        max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024

        if not req_bytes:
            raise HTTPException(status_code=400, detail="Requirement document file is empty.")
        if not po_bytes:
            raise HTTPException(status_code=400, detail="Purchase order file is empty.")
        if len(req_bytes) > max_bytes or len(po_bytes) > max_bytes:
            raise HTTPException(status_code=413, detail=f"Uploaded file exceeds maximum {settings.MAX_UPLOAD_SIZE_MB} MB limit.")

        req_name = Path(requirement_file.filename or "document_a.pdf").name
        po_name = Path(po_file.filename or "document_b.pdf").name

        # Extract structured data from both documents strictly locally
        req_data = await POExtractor.extract_document(
            file_bytes=req_bytes,
            filename=req_name,
            document_type="requirement_document",
            upload_label="Requirement / Reference Upload Slot",
        )

        po_data = await POExtractor.extract_document(
            file_bytes=po_bytes,
            filename=po_name,
            document_type="purchase_order",
            upload_label="Purchase Order Upload Slot",
        )

        # Run intelligent comparison engine (hybrid local Ollama semantic mapping + Python validation)
        report = await POComparator.compare_async(req_data, po_data)

        # Cache report for download
        _report_cache[report.comparison_id] = report
        audit_log(
            "po.compared",
            actor=current_user.username,
            details={"comparison_id": report.comparison_id, "doc_a": req_name, "doc_b": po_name, "status": report.overall_status},
        )

        return report

    except ValueError as ve:
        logger.error(f"Validation or privacy error during comparison: {ve}")
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        logger.exception(f"Unexpected error in PO comparison: {e}")
        raise HTTPException(status_code=500, detail=f"Comparison error: {str(e)}")

@router.get("/reports/{comparison_id}/export/{export_format}")
def export_comparison_report(comparison_id: str, export_format: str):
    """
    Download comparison report in PDF, CSV, or JSON format.
    """
    report = _report_cache.get(comparison_id)
    if not report:
        raise HTTPException(status_code=404, detail="Comparison report not found or session expired.")

    fmt = export_format.lower()
    if fmt == "pdf":
        pdf_bytes = POExporter.export_pdf(report)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=PO_Comparison_{comparison_id}.pdf"}
        )
    elif fmt == "csv":
        csv_str = POExporter.export_csv(report)
        return Response(
            content=csv_str,
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=PO_Comparison_{comparison_id}.csv"}
        )
    elif fmt == "json":
        json_str = POExporter.export_json(report)
        return Response(
            content=json_str,
            media_type="application/json",
            headers={"Content-Disposition": f"attachment; filename=PO_Comparison_{comparison_id}.json"}
        )
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported export format '{export_format}'. Use pdf, csv, or json.")


def _format_report_for_chat(report: POComparisonReport) -> str:
    """Serialize a POComparisonReport (5-section HumanComparisonReport + findings) for local LLM grounding."""
    sr = report.structured_report
    d1_type = report.doc1_classification.detected_type if report.doc1_classification else report.requirement_data.document_type
    d2_type = report.doc2_classification.detected_type if report.doc2_classification else report.po_data.document_type

    if sr is not None:
        lines = [
            f"Report Title: {sr.title}",
            f"Comparison ID: {report.comparison_id}",
            f"Document A: {sr.document_a.document_name} | Type: {sr.document_a.detected_type} | No: {sr.document_a.document_number} | Date: {sr.document_a.document_date} | Pages: {sr.document_a.page_count or '-'}",
            f"Document B: {sr.document_b.document_name} | Type: {sr.document_b.detected_type} | No: {sr.document_b.document_number} | Date: {sr.document_b.document_date} | Pages: {sr.document_b.page_count or '-'}",
            f"Overall Status: {report.overall_status} | Status Counts: {report.status_counts}",
            "",
            "SECTION 1 — TECHNICAL AND ITEM COMPARISON:",
        ]
        for r in sr.technical_comparison:
            lines.append(
                f"- {r.comparison_field}: DocA(p.{r.doc_a_page or '-'})='{r.doc_a_value[:110]}' | DocB(p.{r.doc_b_page or '-'})='{r.doc_b_value[:110]}' | Result={r.status} | {r.explanation[:120]}"
            )
        lines.append("\nSECTION 2 — IMPORTANT COMMERCIAL DIFFERENCES:")
        for r in sr.commercial_differences:
            lines.append(
                f"- {r.comparison_field}: DocA(p.{r.doc_a_page or '-'})='{r.doc_a_value[:110]}' | DocB(p.{r.doc_b_page or '-'})='{r.doc_b_value[:110]}' | Finding={r.status} | {r.explanation[:120]}"
            )
        lines.append("\nSECTION 3 — ADDITIONAL CONTRACTUAL DIFFERENCES:")
        for idx, c in enumerate(sr.contractual_differences, start=1):
            lines.append(
                f"{idx}. {c.clause_title} [Finding={c.finding}]: DocA(p.{c.doc_a_page or '-'})={c.doc_a_summary[:100]} | DocB(p.{c.doc_b_page or '-'})={c.doc_b_summary[:100]} | {c.explanation[:100]}"
            )
        lines.append("\nSECTION 4 — INFORMATION THAT CANNOT YET BE VERIFIED:")
        for u in sr.unverified_information:
            lines.append(
                f"- [{u.status}] {u.topic} ({u.affected_document}, p.{u.page_number or '-'}): {u.reason[:100]}"
            )
        lines.extend([
            "\nSECTION 5 — OVERALL INITIAL STATUS:",
            f"- Technical Scope: {sr.overall_initial_status.technical_scope_assessment}",
            f"- Commercial Terms: {sr.overall_initial_status.commercial_terms_assessment}",
            f"- Pending Verification: {sr.overall_initial_status.pending_verification_assessment}",
            f"- Overall Conclusion: {sr.overall_initial_status.overall_conclusion}",
        ])
        return "\n".join(lines)

    lines = [
        f"Comparison ID: {report.comparison_id}",
        f"Document 1: {report.requirement_doc_name} (Detected Type: {d1_type}, Ref: {report.requirement_data.document_number}, Vendor: {report.requirement_data.vendor_name})",
        f"Document 2: {report.po_doc_name} (Detected Type: {d2_type}, PO#: {report.po_data.document_number}, Buyer: {report.po_data.company_name})",
        f"Overall Status: {report.overall_status} | Summary: {report.executive_summary.get('overall_assessment', '')}",
        f"Status Breakdown: {report.status_counts}",
        "",
        "Categorized Comparison Findings:",
    ]
    for idx, f in enumerate(report.findings, start=1):
        lines.append(
            f"{idx}. [{f.category}] {f.aspect} — STATUS: {f.status} (Confidence: {f.confidence:.0%})"
            + (" [NEEDS REVIEW]" if f.needs_review else "")
        )
        lines.append(f"   - Doc 1 (p.{f.req_page or '-'}): {f.req_or_offer_value}")
        lines.append(f"   - PO (p.{f.po_page or '-'}): {f.po_value}")
        lines.append(f"   - Explanation: {f.comparison_explanation}")
    return "\n".join(lines)


@router.post("/chat", response_model=POChatResponse)
async def chat_about_po_comparison(payload: POChatRequest):
    """
    100% local Ollama chat for Purchase Order Comparison.
    When an active comparison report is available, grounds responses in the extracted RD vs PO report.
    """
    question = (payload.message or "").strip()
    if not question:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    chosen_model = payload.model_name or settings.DEFAULT_CHAT_MODEL
    report: Optional[POComparisonReport] = None
    if payload.comparison_id and payload.comparison_id in _report_cache:
        report = _report_cache[payload.comparison_id]
    elif payload.report_context is not None:
        report = payload.report_context

    if report is not None:
        context_text = _format_report_for_chat(report)
        system_prompt = (
            "You are OpenNotebook AI Procurement Analyst running 100% offline on the user's device.\n"
            "Answer the user's question strictly using the Purchase Order vs Requirement Document comparison report below.\n"
            "Do NOT invent item prices, quantities, dates, or vendor terms that are not in the report. "
            "Cite page numbers (p.X) and exact field differences where relevant.\n\n"
            f"=== COMPARISON REPORT DATA ===\n{context_text}\n=== END REPORT ==="
        )
        temperature = 0.2
        grounded = True
    else:
        system_prompt = (
            "You are OpenNotebook AI Procurement Assistant running 100% locally via Ollama.\n"
            "No Purchase Order and Requirement Document comparison report is currently loaded. "
            "Help the user with procurement review questions, PO comparison workflows, or general queries, "
            "and let them know they can upload a Requirement Document (RD) and Purchase Order (PO) above "
            "and click 'Compare Purchase Order' for item-by-item mismatch analysis."
        )
        temperature = 0.5
        grounded = False

    history = [{"role": t.role, "content": t.content} for t in payload.history[-8:]]
    res = await local_llm_service.generate_general_chat(
        question=question,
        chat_history=history,
        model_name=chosen_model,
        system_prompt_override=system_prompt,
        temperature=temperature,
    )

    return POChatResponse(
        answer=res["answer"],
        grounded_in_report=grounded,
        comparison_id=report.comparison_id if report else payload.comparison_id,
        model_name=chosen_model,
    )
