"""
Modular Document Processing Pipeline.
Handles:
1. File validation & SHA-256 deduplication
2. File format parsers (PDF, DOCX, PPTX, XLSX, TXT, MD, Images)
3. Scanned page detection
4. Local or Baidu OCR invocation on scanned pages
5. Page thumbnail rendering for instant UI preview
6. Page-preserving text chunking (NEVER loses page references)
7. In-memory embedding generation (never holds DB transaction while calling embeddings)
8. Fast, atomic SQLite storage and FTS5 indexing with safe rollback & retry
"""
import os
import io
import json
import hashlib
import logging
from pathlib import Path
from typing import List, Tuple, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import text
from PIL import Image

from app.config import settings
from app.database.models import Document, DocumentPage, DocumentChunk
from app.database.session import safe_commit
from app.services.ocr_engine import OCREngineRouter
from app.services.ocr.registry import get_ocr_registry, is_reliable_digital_pdf_text
from app.services.embeddings import embedding_service

logger = logging.getLogger(__name__)

def calculate_sha256(file_path: Path) -> str:
    sha = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            sha.update(chunk)
    return sha.hexdigest()

def chunk_text_by_page(
    page_text: str,
    page_number: int,
    doc_id: str,
    source_filename: str,
    target_chunk_size: int = 500,
    overlap: int = 80
) -> List[Dict[str, Any]]:
    """
    Splits page text into chunks strictly within page boundaries.
    Never crosses page lines, preserving 100% page-accurate citations.
    """
    clean_text = page_text.strip()
    if not clean_text:
        return []

    # If small enough, keep as single chunk
    if len(clean_text) <= target_chunk_size:
        return [{
            "document_id": doc_id,
            "page_number": page_number,
            "chunk_index": 0,
            "extracted_text": clean_text,
            "char_start": 0,
            "char_end": len(clean_text),
            "source_filename": source_filename
        }]

    chunks = []
    start = 0
    chunk_idx = 0
    text_len = len(clean_text)

    while start < text_len:
        end = min(start + target_chunk_size, text_len)
        
        # Try to break on whitespace or punctuation if not at the end
        if end < text_len:
            space_pos = clean_text.rfind(" ", start, end)
            newline_pos = clean_text.rfind("\n", start, end)
            break_pt = max(space_pos, newline_pos)
            if break_pt > start + (target_chunk_size // 2):
                end = break_pt

        chunk_str = clean_text[start:end].strip()
        if chunk_str:
            chunks.append({
                "document_id": doc_id,
                "page_number": page_number,
                "chunk_index": chunk_idx,
                "extracted_text": chunk_str,
                "char_start": start,
                "char_end": end,
                "source_filename": source_filename
            })
            chunk_idx += 1

        if end >= text_len:
            break
        start = end - overlap

    return chunks

class DocumentProcessor:
    def __init__(self, db: Session):
        self.db = db

    async def process_document(self, document_id: str) -> bool:
        """
        Execute full end-to-end processing pipeline for a document.
        Keeps DB write transactions brief to avoid holding locks during OCR/Embeddings.
        """
        # Step 1: Read doc metadata and update status to processing
        doc = self.db.query(Document).filter(Document.id == document_id).first()
        if not doc:
            logger.error(f"Document {document_id} not found in database.")
            return False

        file_path = Path(doc.storage_path)
        if not file_path.exists():
            doc.processing_status = "failed"
            doc.error_message = f"File not found on disk: {file_path}"
            safe_commit(self.db)
            return False

        doc.processing_status = "processing"
        doc.error_message = None
        safe_commit(self.db)

        try:
            ext = file_path.suffix.lower()
            ocr_engine_requested = doc.ocr_engine
            doc_filename = doc.filename

            # Step 2: Parse document, render thumbnails, and run OCR
            # NOTE: Done completely outside any active database write transaction!
            if ext == ".pdf":
                pages_data = await self._process_pdf(file_path, document_id, ocr_engine_requested)
            elif ext in [".png", ".jpg", ".jpeg", ".tiff", ".tif"]:
                pages_data = await self._process_image(file_path, document_id, ocr_engine_requested)
            elif ext == ".docx":
                pages_data = self._process_docx(file_path, document_id)
            elif ext == ".pptx":
                pages_data = self._process_pptx(file_path, document_id)
            elif ext == ".xlsx":
                pages_data = self._process_xlsx(file_path, document_id)
            elif ext in [".txt", ".md"]:
                pages_data = self._process_text_file(file_path, document_id)
            else:
                pages_data = self._process_text_file(file_path, document_id)

            # Step 3: Generate page chunks
            all_chunks = []
            for p in pages_data:
                p_chunks = chunk_text_by_page(
                    page_text=p["text"],
                    page_number=p["page_number"],
                    doc_id=document_id,
                    source_filename=doc_filename
                )
                all_chunks.extend(p_chunks)

            # Step 4: Compute all vector embeddings IN MEMORY before opening DB write transaction
            chunk_embeddings = []
            for chunk_data in all_chunks:
                vec = await embedding_service.get_embedding(chunk_data["extracted_text"])
                chunk_embeddings.append(json.dumps(vec))

            # Step 5: Fast Atomic Database Write
            # Clean up existing pages/chunks for this document if reprocessing
            self.db.query(DocumentChunk).filter(DocumentChunk.document_id == document_id).delete()
            self.db.query(DocumentPage).filter(DocumentPage.document_id == document_id).delete()
            self.db.execute(
                text("DELETE FROM chunks_fts WHERE document_id = :doc_id"),
                {"doc_id": document_id}
            )

            # Re-fetch doc in session
            doc = self.db.query(Document).filter(Document.id == document_id).first()
            if doc:
                doc.page_count = len(pages_data)

            # Add Document Pages
            for p in pages_data:
                db_page = DocumentPage(
                    document_id=document_id,
                    page_number=p["page_number"],
                    extracted_text=p["text"],
                    is_scanned=p["is_scanned"],
                    ocr_applied=p["ocr_applied"],
                    ocr_engine=p.get("ocr_engine"),
                    ocr_metadata_json=p.get("ocr_metadata_json"),
                    thumbnail_path=p.get("thumbnail_path")
                )
                self.db.add(db_page)

            # Add Document Chunks and FTS5 records
            fts_inserts = []
            for chunk_data, vec_json in zip(all_chunks, chunk_embeddings):
                db_chunk = DocumentChunk(
                    document_id=chunk_data["document_id"],
                    page_number=chunk_data["page_number"],
                    chunk_index=chunk_data["chunk_index"],
                    extracted_text=chunk_data["extracted_text"],
                    char_start=chunk_data["char_start"],
                    char_end=chunk_data["char_end"],
                    source_filename=chunk_data["source_filename"],
                    embedding_json=vec_json
                )
                self.db.add(db_chunk)
                fts_inserts.append((
                    db_chunk.id,
                    chunk_data["document_id"],
                    chunk_data["page_number"],
                    chunk_data["source_filename"],
                    chunk_data["extracted_text"]
                ))

            # Flush once to materialize chunk IDs
            self.db.flush()

            for item in fts_inserts:
                self.db.execute(
                    text("""
                        INSERT INTO chunks_fts (chunk_id, document_id, page_number, source_filename, extracted_text)
                        VALUES (:chunk_id, :doc_id, :page_num, :fname, :text)
                    """),
                    {
                        "chunk_id": item[0],
                        "doc_id": item[1],
                        "page_num": item[2],
                        "fname": item[3],
                        "text": item[4]
                    }
                )

            if doc:
                doc.processing_status = "completed"
                doc.error_message = None

            safe_commit(self.db)
            logger.info(f"Successfully processed document {document_id}: {len(pages_data)} pages, {len(all_chunks)} chunks.")
            return True

        except Exception as e:
            logger.exception(f"Error processing document {document_id}: {e}")
            self.db.rollback()
            try:
                doc = self.db.query(Document).filter(Document.id == document_id).first()
                if doc:
                    doc.processing_status = "failed"
                    doc.error_message = str(e)
                    safe_commit(self.db)
            except Exception:
                self.db.rollback()
            return False

    async def _process_pdf(self, file_path: Path, doc_id: str, ocr_engine: str) -> List[Dict[str, Any]]:
        import fitz  # PyMuPDF
        pdf_doc = fitz.open(str(file_path))
        pages_out = []

        for p_idx in range(len(pdf_doc)):
            page_num = p_idx + 1
            page = pdf_doc[p_idx]
            text = page.get_text("text").strip()
            
            # Scanned page detection
            is_scanned = False
            ocr_applied = False
            engine_used = None

            # Render thumbnail
            pix = page.get_pixmap(dpi=150)
            thumb_path = settings.THUMBNAILS_DIR / f"{doc_id}_p{page_num}.png"
            pix.save(str(thumb_path))

            # Smart Routing: use native PDF text when reliable; invoke OCR only on scanned/sparse pages
            ocr_metadata_json = None
            images = page.get_images()
            if not is_reliable_digital_pdf_text(text) and len(images) > 0:
                is_scanned = True
                img_bytes = None
                # Try extracting highest-resolution embedded image directly from PDF
                try:
                    for img_ref in images:
                        extracted = pdf_doc.extract_image(img_ref[0])
                        if extracted and extracted.get("image"):
                            # Prefer images of substantial size (>= 400px in either dimension)
                            w, h = extracted.get("width", 0), extracted.get("height", 0)
                            if w >= 400 or h >= 400:
                                img_bytes = extracted["image"]
                                break
                    if not img_bytes and images:
                        extracted = pdf_doc.extract_image(images[0][0])
                        if extracted and extracted.get("image"):
                            img_bytes = extracted["image"]
                except Exception as extract_err:
                    logger.debug(f"Direct image extraction failed: {extract_err}")

                # If no embedded image could be extracted, render at 200 DPI (optimal CPU speed vs crispness)
                if not img_bytes:
                    ocr_pix = page.get_pixmap(dpi=200)
                    img_bytes = ocr_pix.tobytes("png")
                
                norm_res, engine_used, _ = await OCREngineRouter.process_page_ocr_normalized(
                    image_bytes=img_bytes,
                    requested_engine=ocr_engine,
                    db_session=self.db,
                    document_id=doc_id,
                    page_number=page_num,
                )
                ocr_metadata_json = norm_res.model_dump_json()
                if norm_res.page_text.strip():
                    text = norm_res.page_text.strip()
                    ocr_applied = True
                elif norm_res.extraction_status == "empty_page":
                    text = ""
                    ocr_applied = True
            elif is_reliable_digital_pdf_text(text):
                native_norm = get_ocr_registry().route_digital_text_page(
                    digital_text=text,
                    document_id=doc_id,
                    page_number=page_num,
                )
                ocr_metadata_json = native_norm.model_dump_json()
                engine_used = "pymupdf_native"

            pages_out.append({
                "page_number": page_num,
                "text": text,
                "is_scanned": is_scanned,
                "ocr_applied": ocr_applied,
                "ocr_engine": engine_used,
                "ocr_metadata_json": ocr_metadata_json,
                "thumbnail_path": str(thumb_path)
            })

        pdf_doc.close()
        return pages_out

    async def _process_image(self, file_path: Path, doc_id: str, ocr_engine: str) -> List[Dict[str, Any]]:
        with open(file_path, "rb") as f:
            img_bytes = f.read()

        # Save thumbnail
        img = Image.open(io.BytesIO(img_bytes))
        thumb_path = settings.THUMBNAILS_DIR / f"{doc_id}_p1.png"
        img.copy().save(str(thumb_path), format="PNG")

        norm_res, engine_used, _ = await OCREngineRouter.process_page_ocr_normalized(
            image_bytes=img_bytes,
            requested_engine=ocr_engine,
            db_session=self.db,
            document_id=doc_id,
            page_number=1,
        )
        ocr_text = norm_res.page_text.strip()

        return [{
            "page_number": 1,
            "text": ocr_text,
            "is_scanned": True,
            "ocr_applied": True,
            "ocr_engine": engine_used,
            "ocr_metadata_json": norm_res.model_dump_json(),
            "thumbnail_path": str(thumb_path)
        }]

    def _process_docx(self, file_path: Path, doc_id: str) -> List[Dict[str, Any]]:
        import docx
        doc_obj = docx.Document(str(file_path))
        paragraphs = [p.text for p in doc_obj.paragraphs if p.text.strip()]
        full_text = "\n\n".join(paragraphs)
        return self._segment_virtual_pages(full_text, doc_id)

    def _process_pptx(self, file_path: Path, doc_id: str) -> List[Dict[str, Any]]:
        from pptx import Presentation
        prs = Presentation(str(file_path))
        pages = []
        for idx, slide in enumerate(prs.slides, start=1):
            slide_texts = []
            for shape in slide.shapes:
                if shape.has_text_frame:
                    slide_texts.append(shape.text_frame.text)
            pages.append({
                "page_number": idx,
                "text": "\n".join(slide_texts),
                "is_scanned": False,
                "ocr_applied": False,
                "ocr_engine": None,
                "thumbnail_path": None
            })
        return pages or [{"page_number": 1, "text": "", "is_scanned": False, "ocr_applied": False}]

    def _process_xlsx(self, file_path: Path, doc_id: str) -> List[Dict[str, Any]]:
        import openpyxl
        wb = openpyxl.load_workbook(str(file_path), data_only=True)
        pages = []
        for idx, sheet_name in enumerate(wb.sheetnames, start=1):
            sheet = wb[sheet_name]
            lines = [f"--- Sheet: {sheet_name} ---"]
            for row in sheet.iter_rows(values_only=True):
                non_empty = [str(cell) for cell in row if cell is not None]
                if non_empty:
                    lines.append(" | ".join(non_empty))
            pages.append({
                "page_number": idx,
                "text": "\n".join(lines),
                "is_scanned": False,
                "ocr_applied": False,
                "ocr_engine": None,
                "thumbnail_path": None
            })
        return pages

    def _process_text_file(self, file_path: Path, doc_id: str) -> List[Dict[str, Any]]:
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
        return self._segment_virtual_pages(content, doc_id)

    def _segment_virtual_pages(self, content: str, doc_id: str, page_len: int = 2000) -> List[Dict[str, Any]]:
        if not content.strip():
            return [{"page_number": 1, "text": "", "is_scanned": False, "ocr_applied": False, "thumbnail_path": None}]

        pages = []
        chunks = [content[i:i+page_len] for i in range(0, len(content), page_len)]
        for idx, p_text in enumerate(chunks, start=1):
            pages.append({
                "page_number": idx,
                "text": p_text.strip(),
                "is_scanned": False,
                "ocr_applied": False,
                "ocr_engine": None,
                "thumbnail_path": None
            })
        return pages
