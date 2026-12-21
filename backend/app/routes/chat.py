import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import (
    get_db, Notebook, Conversation, Message, Citation, DocumentChunk, Document, AppSettings
)
from app.database.session import safe_commit
from app.services.hybrid_retrieval import search_hybrid
from app.services.local_llm import local_llm_service
from app.schemas.schemas import (
    ChatRequest, ChatResponse, CitationItem, ConversationResponse, ChatMessage, ConversationModeUpdate
)
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chat", tags=["chat"])

@router.post("", response_model=ChatResponse)
async def chat_with_documents(payload: ChatRequest, db: Session = Depends(get_db)):
    """
    Unified Chat endpoint supporting:
    - RAG Mode ON: Hybrid document retrieval (FTS5 + Vector), grounded citations.
    - RAG Mode OFF: Direct local General AI conversation with chat history, no document retrieval.
    """
    prompt_text = (payload.message or payload.question or "").strip()
    if not prompt_text:
        raise HTTPException(status_code=400, detail="Question or message cannot be empty")

    conv_id = None
    # --- Transaction 1: Create or resolve conversation & record user message ---
    try:
        conv = None
        if payload.conversation_id:
            conv = db.query(Conversation).filter(Conversation.id == payload.conversation_id).first()

        if not conv:
            # Defensive check: ensure notebook_id actually exists in database to avoid foreign key failures
            actual_notebook_id = None
            if payload.notebook_id:
                nb = db.query(Notebook).filter(Notebook.id == payload.notebook_id).first()
                if nb:
                    actual_notebook_id = nb.id

            conv_title = prompt_text[:40] + ("..." if len(prompt_text) > 40 else "")
            conv = Conversation(
                notebook_id=actual_notebook_id,
                title=conv_title,
                rag_enabled=payload.rag_enabled
            )
            db.add(conv)
            safe_commit(db)
            db.refresh(conv)
        else:
            # Sync mode setting if passed explicitly
            if conv.rag_enabled != payload.rag_enabled:
                conv.rag_enabled = payload.rag_enabled
                safe_commit(db)
                db.refresh(conv)

        conv_id = conv.id

        # Record User Message
        user_msg = Message(
            conversation_id=conv_id,
            role="user",
            content=prompt_text
        )
        db.add(user_msg)
        safe_commit(db)
        db.refresh(user_msg)
    except Exception as e:
        logger.error(f"Error persisting conversation/user message: {e}", exc_info=True)
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Database error while saving message. SQLite was busy or locked: {str(e)}"
        )

    # Resolve local LLM model name
    model_name = payload.model_name
    if not model_name:
        try:
            setting = db.query(AppSettings).filter(AppSettings.key == "selected_chat_model").first()
            model_name = setting.value if setting and setting.value else settings.DEFAULT_CHAT_MODEL
        except Exception:
            model_name = settings.DEFAULT_CHAT_MODEL

    # Branch between Document RAG Chat and Direct General AI Chat
    if payload.rag_enabled:
        # --- Mode 1: Document RAG Chat (Hybrid Search + Local LLM Grounding) ---
        try:
            retrieved = await search_hybrid(
                db=db,
                query=prompt_text,
                notebook_id=payload.notebook_id,
                top_k=6
            )
        except Exception as e:
            logger.error(f"Search retrieval error: {e}", exc_info=True)
            retrieved = []

        llm_result = await local_llm_service.generate_answer(
            question=prompt_text,
            retrieved_chunks=retrieved,
            model_name=model_name
        )
    else:
        # --- Mode 2: General AI Chat (Pure Local LLM Inference, No Retrieval, No Citations) ---
        history_msgs = []
        try:
            past_messages = (
                db.query(Message)
                .filter(Message.conversation_id == conv_id, Message.id != user_msg.id)
                .order_by(Message.created_at.desc())
                .limit(10)
                .all()
            )
            for m in reversed(past_messages):
                if m.role in ("user", "assistant") and m.content:
                    history_msgs.append({"role": m.role, "content": m.content})
        except Exception as e:
            logger.warning(f"Error reading conversation history: {e}")
            history_msgs = []

        llm_result = await local_llm_service.generate_general_chat(
            question=prompt_text,
            chat_history=history_msgs,
            model_name=model_name
        )

    # --- Transaction 2: Record Assistant Message and Citations ---
    try:
        assistant_msg = Message(
            conversation_id=conv_id,
            role="assistant",
            content=llm_result["answer"]
        )
        db.add(assistant_msg)
        safe_commit(db)
        db.refresh(assistant_msg)

        saved_citations = []
        if payload.rag_enabled and llm_result.get("citations"):
            for c in llm_result["citations"]:
                citation_rec = Citation(
                    message_id=assistant_msg.id,
                    document_id=c["document_id"],
                    page_number=c["page_number"],
                    citation_index=c["citation_index"],
                    snippet=c["snippet"],
                    filename=c["filename"]
                )
                db.add(citation_rec)
                saved_citations.append(CitationItem(
                    citation_index=c["citation_index"],
                    document_id=c["document_id"],
                    filename=c["filename"],
                    page_number=c["page_number"],
                    snippet=c["snippet"]
                ))
            safe_commit(db)

        return ChatResponse(
            conversation_id=conv_id,
            message_id=assistant_msg.id,
            answer=llm_result["answer"],
            citations=saved_citations,
            grounded=llm_result["grounded"],
            rag_enabled=payload.rag_enabled
        )
    except Exception as e:
        logger.error(f"Error persisting assistant message/citations: {e}", exc_info=True)
        db.rollback()
        # Even if storing the assistant message fails, return the generated answer to user
        return ChatResponse(
            conversation_id=conv_id,
            message_id="transient_id",
            answer=llm_result["answer"],
            citations=[CitationItem(**c) for c in llm_result.get("citations", [])],
            grounded=llm_result["grounded"],
            rag_enabled=payload.rag_enabled
        )

@router.get("/conversations", response_model=List[ConversationResponse])
def list_conversations(notebook_id: Optional[str] = None, db: Session = Depends(get_db)):
    """List conversation histories."""
    try:
        query = db.query(Conversation)
        if notebook_id:
            query = query.filter(Conversation.notebook_id == notebook_id)
        convs = query.order_by(Conversation.updated_at.desc()).all()

        result = []
        for c in convs:
            msgs = []
            for m in c.messages:
                cits = [
                    CitationItem(
                        citation_index=cit.citation_index,
                        document_id=cit.document_id,
                        filename=cit.filename,
                        page_number=cit.page_number,
                        snippet=cit.snippet
                    )
                    for cit in m.citations
                ]
                msgs.append(ChatMessage(
                    role=m.role,
                    content=m.content,
                    citations=cits if cits else None,
                    created_at=m.created_at
                ))
            result.append(ConversationResponse(
                id=c.id,
                notebook_id=c.notebook_id,
                title=c.title,
                rag_enabled=getattr(c, 'rag_enabled', True),
                created_at=c.created_at,
                updated_at=c.updated_at,
                messages=msgs
            ))
        return result
    except Exception as e:
        logger.error(f"Error listing conversations: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

@router.get("/conversations/{conversation_id}", response_model=ConversationResponse)
def get_conversation(conversation_id: str, db: Session = Depends(get_db)):
    try:
        conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")

        msgs = []
        for m in conv.messages:
            cits = [
                CitationItem(
                    citation_index=cit.citation_index,
                    document_id=cit.document_id,
                    filename=cit.filename,
                    page_number=cit.page_number,
                    snippet=cit.snippet
                )
                for cit in m.citations
            ]
            msgs.append(ChatMessage(
                role=m.role,
                content=m.content,
                citations=cits if cits else None,
                created_at=m.created_at
            ))

        return ConversationResponse(
            id=conv.id,
            notebook_id=conv.notebook_id,
            title=conv.title,
            rag_enabled=getattr(conv, 'rag_enabled', True),
            created_at=conv.created_at,
            updated_at=conv.updated_at,
            messages=msgs
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting conversation {conversation_id}: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

@router.patch("/conversations/{conversation_id}/mode", response_model=ConversationResponse)
def update_conversation_mode(conversation_id: str, payload: ConversationModeUpdate, db: Session = Depends(get_db)):
    """Update RAG mode (ON/OFF) for an existing conversation."""
    try:
        conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")
        conv.rag_enabled = payload.rag_enabled
        safe_commit(db)
        db.refresh(conv)

        msgs = []
        for m in conv.messages:
            cits = [
                CitationItem(
                    citation_index=cit.citation_index,
                    document_id=cit.document_id,
                    filename=cit.filename,
                    page_number=cit.page_number,
                    snippet=cit.snippet
                )
                for cit in m.citations
            ]
            msgs.append(ChatMessage(
                role=m.role,
                content=m.content,
                citations=cits if cits else None,
                created_at=m.created_at
            ))

        return ConversationResponse(
            id=conv.id,
            notebook_id=conv.notebook_id,
            title=conv.title,
            rag_enabled=conv.rag_enabled,
            created_at=conv.created_at,
            updated_at=conv.updated_at,
            messages=msgs
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating conversation mode {conversation_id}: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(conversation_id: str, db: Session = Depends(get_db)):
    try:
        conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")
        db.delete(conv)
        safe_commit(db)
        return None
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting conversation {conversation_id}: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
