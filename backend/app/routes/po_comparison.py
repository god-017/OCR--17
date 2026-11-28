"""
FastAPI Routes for Purchase Order Comparison Module.
Enforces 100% on-device processing and company data privacy.
"""
import io
import json
import logging
from typing import Optional, Dict
from fastapi import APIRouter, UploadFile, File, HTTPException, Response, status
from fastapi.responses import StreamingResponse

from app.schemas.po_schemas import POComparisonReport, PODocumentData
from app.services.po_extractor import POExtractor
from app.services.po_comparator import POComparator
from app.services.po_exporter import POExporter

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
    po_file: UploadFile = File(..., description="Purchase Order Document (PDF, Image, or DOCX)")
):
    """
    Upload and compare a Requirement Document and Purchase Order.
    Processes documents 100% locally using Tesseract OCR, PyMuPDF, and Llama 3.2.
    """
    try:
        req_bytes = await requirement_file.read()
        po_bytes = await po_file.read()

        if not req_bytes:
            raise HTTPException(status_code=400, detail="Requirement document file is empty.")
        if not po_bytes:
            raise HTTPException(status_code=400, detail="Purchase order file is empty.")

        # Extract structured data from both documents strictly locally
        req_data = await POExtractor.extract_document(
            file_bytes=req_bytes,
            filename=requirement_file.filename,
            document_type="requirement_document"
        )

        po_data = await POExtractor.extract_document(
            file_bytes=po_bytes,
            filename=po_file.filename,
            document_type="purchase_order"
        )

        # Run intelligent comparison engine
        report = POComparator.compare(req_data, po_data)

        # Cache report for download
        _report_cache[report.comparison_id] = report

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
