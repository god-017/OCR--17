import os
import shutil
import asyncio
import logging
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.config import settings
from app.database import get_db, Document, DocumentPage, DocumentChunk, AppSettings
from app.database.session import safe_commit
from app.schemas.schemas import DocumentResponse, DocumentDetailResponse, DocumentPageResponse
from app.services.auth import AuthenticatedUser, require_analyst_or_admin
from app.services.document_processor import DocumentProcessor, calculate_sha256
from app.services.logging_config import audit_log

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/documents", tags=["documents"])

async def background_process(doc_id: str):
    """Run document processing in background."""
    from app.database.session import SessionLocal
    db = SessionLocal()
    try:
        processor = DocumentProcessor(db)
        await processor.process_document(doc_id)
    except Exception as e:
        logger.error(f"Background processing failed for {doc_id}: {e}", exc_info=True)
        try:
            db.rollback()
        except Exception:
            pass
    finally:
        db.close()

@router.post("/upload", response_model=List[DocumentResponse], status_code=status.HTTP_201_CREATED)
async def upload_documents(
    files: List[UploadFile] = File(...),
    notebook_id: Optional[str] = Form(None),
    ocr_engine: Optional[str] = Form(None),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    current_user: AuthenticatedUser = Depends(require_analyst_or_admin),
    db: Session = Depends(get_db)
):
    if not files:
        raise HTTPException(status_code=400, detail="No files provided for upload")

    # Determine default OCR engine from settings if not supplied
    if not ocr_engine:
        setting = db.query(AppSettings).filter(AppSettings.key == "ocr_engine").first()
        ocr_engine = setting.value if setting and setting.value else settings.DEFAULT_OCR_ENGINE
    if ocr_engine == "baidu" and not settings.ALLOW_CLOUD_OCR:
        raise HTTPException(status_code=403, detail="Cloud OCR is disabled by company security policy.")

    created_docs = []

    for file in files:
        safe_filename = Path(file.filename or "document.bin").name
        file_ext = Path(safe_filename).suffix.lower()
        if file_ext not in settings.ALLOWED_EXTENSIONS:
            continue

        # Save to temporary storage to compute sha256 and validate size
        temp_id = Path(safe_filename).stem
        temp_dest = (settings.DOCUMENTS_DIR / f"temp_{temp_id}_{safe_filename}").resolve()
        if not temp_dest.is_relative_to(settings.DOCUMENTS_DIR.resolve()):
            raise HTTPException(status_code=400, detail="Invalid filename path.")
        with open(temp_dest, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        file_size = temp_dest.stat().st_size
        max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        if file_size > max_bytes:
            temp_dest.unlink(missing_ok=True)
            continue

        sha256_hash = calculate_sha256(temp_dest)

        # Duplicate detection check
        existing = db.query(Document).filter(
            Document.sha256 == sha256_hash,
            Document.notebook_id == notebook_id
        ).first()

        if existing:
            temp_dest.unlink(missing_ok=True)
            created_docs.append(existing)
            continue

        # Permanent destination (sanitized against path traversal)
        permanent_dest = (settings.DOCUMENTS_DIR / f"{sha256_hash[:16]}_{safe_filename}").resolve()
        if not permanent_dest.is_relative_to(settings.DOCUMENTS_DIR.resolve()):
            temp_dest.unlink(missing_ok=True)
            raise HTTPException(status_code=400, detail="Invalid destination storage path.")
        shutil.move(temp_dest, permanent_dest)

        doc = Document(
            notebook_id=notebook_id,
            filename=safe_filename,
            file_type=file_ext.lstrip("."),
            file_size=file_size,
            sha256=sha256_hash,
            storage_path=str(permanent_dest),
            page_count=0,
            ocr_engine=ocr_engine,
            processing_status="pending"
        )
        db.add(doc)
        try:
            safe_commit(db)
            db.refresh(doc)
        except Exception as e:
            logger.error(f"Failed to commit new document: {e}")
            db.rollback()
            continue

        created_docs.append(doc)
        audit_log("document.uploaded", actor=current_user.username, details={"document_id": doc.id, "filename": safe_filename})
        # Schedule background parsing & chunking & indexing
        background_tasks.add_task(background_process, doc.id)

    return created_docs

@router.get("", response_model=List[DocumentResponse])
def list_documents(notebook_id: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(Document)
    if notebook_id:
        query = query.filter(Document.notebook_id == notebook_id)
    return query.order_by(Document.created_at.desc()).all()

@router.get("/{document_id}", response_model=DocumentDetailResponse)
def get_document(document_id: str, db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    
    pages = db.query(DocumentPage).filter(DocumentPage.document_id == doc.id).order_by(DocumentPage.page_number).all()
    return DocumentDetailResponse(
        id=doc.id,
        notebook_id=doc.notebook_id,
        filename=doc.filename,
        file_type=doc.file_type,
        file_size=doc.file_size,
        sha256=doc.sha256,
        page_count=doc.page_count,
        ocr_engine=doc.ocr_engine,
        processing_status=doc.processing_status,
        error_message=doc.error_message,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
        pages=[DocumentPageResponse.model_validate(p) for p in pages]
    )

@router.get("/{document_id}/pages/{page_number}")
def get_page_preview(document_id: str, page_number: int, db: Session = Depends(get_db)):
    page = db.query(DocumentPage).filter(
        DocumentPage.document_id == document_id,
        DocumentPage.page_number == page_number
    ).first()
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")

    return {
        "page_number": page.page_number,
        "extracted_text": page.extracted_text,
        "is_scanned": page.is_scanned,
        "ocr_applied": page.ocr_applied,
        "ocr_engine": page.ocr_engine,
        "thumbnail_available": bool(page.thumbnail_path and Path(page.thumbnail_path).exists())
    }

@router.get("/{document_id}/pages/{page_number}/thumbnail")
def get_page_thumbnail_image(document_id: str, page_number: int, db: Session = Depends(get_db)):
    page = db.query(DocumentPage).filter(
        DocumentPage.document_id == document_id,
        DocumentPage.page_number == page_number
    ).first()
    if not page or not page.thumbnail_path:
        raise HTTPException(status_code=404, detail="Thumbnail not available")

    thumb_path = Path(page.thumbnail_path).resolve()
    if not thumb_path.is_relative_to(settings.THUMBNAILS_DIR.resolve()) or not thumb_path.exists():
        raise HTTPException(status_code=404, detail="Thumbnail not available")

    return FileResponse(str(thumb_path), media_type="image/png")

@router.post("/{document_id}/reprocess", response_model=DocumentResponse)
def reprocess_document(
    document_id: str,
    ocr_engine: Optional[str] = None,
    background_tasks: BackgroundTasks = BackgroundTasks(),
    current_user: AuthenticatedUser = Depends(require_analyst_or_admin),
    db: Session = Depends(get_db)
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if ocr_engine:
        doc.ocr_engine = ocr_engine
    doc.processing_status = "pending"
    doc.error_message = None
    try:
        safe_commit(db)
    except Exception as e:
        logger.error(f"Failed to update document for reprocess: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail="Database busy during reprocess request")

    background_tasks.add_task(background_process, doc.id)
    return doc

@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: str,
    current_user: AuthenticatedUser = Depends(require_analyst_or_admin),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Clean up disk file safely within DOCUMENTS_DIR
    try:
        doc_path = Path(doc.storage_path).resolve()
        if doc_path.is_relative_to(settings.DOCUMENTS_DIR.resolve()):
            doc_path.unlink(missing_ok=True)
    except Exception:
        pass

    # Clean up thumbnails safely within THUMBNAILS_DIR
    pages = db.query(DocumentPage).filter(DocumentPage.document_id == doc.id).all()
    for p in pages:
        if p.thumbnail_path:
            try:
                tp = Path(p.thumbnail_path).resolve()
                if tp.is_relative_to(settings.THUMBNAILS_DIR.resolve()):
                    tp.unlink(missing_ok=True)
            except Exception:
                pass

    # Remove FTS5 records
    try:
        db.execute(text("DELETE FROM chunks_fts WHERE document_id = :doc_id"), {"doc_id": doc.id})
        db.delete(doc)
        safe_commit(db)
        audit_log("document.deleted", actor=current_user.username, details={"document_id": document_id, "filename": doc.filename})
    except Exception as e:
        logger.error(f"Failed to delete document {document_id}: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail="Database busy during delete request")
    return None
