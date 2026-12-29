import logging
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db, Notebook, Document
from app.database.session import safe_commit
from app.schemas.schemas import NotebookCreate, NotebookUpdate, NotebookResponse
from app.services.auth import AuthenticatedUser, require_analyst_or_admin
from app.services.logging_config import audit_log

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/notebooks", tags=["notebooks"])

@router.post("", response_model=NotebookResponse, status_code=status.HTTP_201_CREATED)
def create_notebook(
    payload: NotebookCreate,
    current_user: AuthenticatedUser = Depends(require_analyst_or_admin),
    db: Session = Depends(get_db),
):
    try:
        notebook = Notebook(name=payload.name, description=payload.description)
        db.add(notebook)
        safe_commit(db)
        db.refresh(notebook)
        audit_log("notebook.created", actor=current_user.username, details={"notebook_id": notebook.id})
        return NotebookResponse(
            id=notebook.id,
            name=notebook.name,
            description=notebook.description,
            created_at=notebook.created_at,
            updated_at=notebook.updated_at,
            document_count=0
        )
    except Exception as e:
        logger.error(f"Failed to create notebook: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error creating notebook: {str(e)}")

@router.get("", response_model=List[NotebookResponse])
def list_notebooks(db: Session = Depends(get_db)):
    try:
        notebooks = db.query(Notebook).order_by(Notebook.updated_at.desc()).all()
        results = []
        for nb in notebooks:
            doc_count = db.query(func.count(Document.id)).filter(Document.notebook_id == nb.id).scalar() or 0
            results.append(NotebookResponse(
                id=nb.id,
                name=nb.name,
                description=nb.description,
                created_at=nb.created_at,
                updated_at=nb.updated_at,
                document_count=doc_count
            ))
        return results
    except Exception as e:
        logger.error(f"Failed to list notebooks: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error listing notebooks: {str(e)}")

@router.get("/{notebook_id}", response_model=NotebookResponse)
def get_notebook(notebook_id: str, db: Session = Depends(get_db)):
    try:
        nb = db.query(Notebook).filter(Notebook.id == notebook_id).first()
        if not nb:
            raise HTTPException(status_code=404, detail="Notebook not found")
        doc_count = db.query(func.count(Document.id)).filter(Document.notebook_id == nb.id).scalar() or 0
        return NotebookResponse(
            id=nb.id,
            name=nb.name,
            description=nb.description,
            created_at=nb.created_at,
            updated_at=nb.updated_at,
            document_count=doc_count
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get notebook {notebook_id}: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

@router.put("/{notebook_id}", response_model=NotebookResponse)
def update_notebook(notebook_id: str, payload: NotebookUpdate, db: Session = Depends(get_db)):
    try:
        nb = db.query(Notebook).filter(Notebook.id == notebook_id).first()
        if not nb:
            raise HTTPException(status_code=404, detail="Notebook not found")
        if payload.name is not None:
            nb.name = payload.name
        if payload.description is not None:
            nb.description = payload.description
        safe_commit(db)
        db.refresh(nb)
        doc_count = db.query(func.count(Document.id)).filter(Document.notebook_id == nb.id).scalar() or 0
        return NotebookResponse(
            id=nb.id,
            name=nb.name,
            description=nb.description,
            created_at=nb.created_at,
            updated_at=nb.updated_at,
            document_count=doc_count
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update notebook {notebook_id}: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

@router.delete("/{notebook_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_notebook(
    notebook_id: str,
    current_user: AuthenticatedUser = Depends(require_analyst_or_admin),
    db: Session = Depends(get_db),
):
    try:
        nb = db.query(Notebook).filter(Notebook.id == notebook_id).first()
        if not nb:
            raise HTTPException(status_code=404, detail="Notebook not found")
        db.delete(nb)
        safe_commit(db)
        audit_log("notebook.deleted", actor=current_user.username, details={"notebook_id": notebook_id})
        return None
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete notebook {notebook_id}: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
