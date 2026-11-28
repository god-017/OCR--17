import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
import httpx

from app.database import get_db, AppSettings
from app.database.session import safe_commit
from app.services.local_llm import local_llm_service, RECOMMENDED_MODELS, WINDOWS_OLLAMA_SETUP_GUIDE
from app.schemas.schemas import ModelsOverviewResponse, ModelInfo, ModelSelectRequest
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/models", tags=["models"])

@router.get("", response_model=ModelsOverviewResponse)
async def get_models(refresh: bool = Query(False), db: Session = Depends(get_db)):
    """List available local models, Ollama connection status, and recommended weights."""
    status = await local_llm_service.check_runtime_status(force_refresh=refresh)
    models_list = await local_llm_service.list_models()

    current_model = settings.DEFAULT_CHAT_MODEL
    try:
        setting = db.query(AppSettings).filter(AppSettings.key == "selected_chat_model").first()
        if setting and setting.value:
            current_model = setting.value
    except Exception as e:
        logger.error(f"Error reading selected model setting: {e}")
        db.rollback()

    return ModelsOverviewResponse(
        runtime_installed=status["is_running"],
        runtime_version=status.get("version"),
        current_model=current_model,
        available_models=[ModelInfo(**m) for m in models_list],
        error=status.get("error")
    )

@router.get("/status")
async def get_model_status(refresh: bool = Query(True)):
    """Detailed diagnostic status endpoint for Ollama local runtime."""
    status = await local_llm_service.check_runtime_status(force_refresh=refresh)
    return {
        **status,
        "recommended_models": RECOMMENDED_MODELS,
        "hardware_recommendation": "Intel i5 + 24GB RAM + RTX 3050 (6GB VRAM) optimized for 3B/4B models"
    }

@router.post("/select")
def select_model(payload: ModelSelectRequest, db: Session = Depends(get_db)):
    """Change the active local chat model."""
    try:
        setting = db.query(AppSettings).filter(AppSettings.key == "selected_chat_model").first()
        if not setting:
            setting = AppSettings(key="selected_chat_model", value=payload.model_name)
            db.add(setting)
        else:
            setting.value = payload.model_name
        safe_commit(db)
        return {"status": "success", "selected_model": payload.model_name}
    except Exception as e:
        logger.error(f"Failed to select model: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error selecting model: {str(e)}")

@router.post("/pull")
async def pull_model(payload: ModelSelectRequest):
    """Trigger background model download via local Ollama daemon."""
    status = await local_llm_service.check_runtime_status(force_refresh=True)
    if not status["is_running"]:
        raise HTTPException(
            status_code=503,
            detail=(
                "Ollama runtime is not reachable at http://127.0.0.1:11434. "
                "Please download and start Ollama on your Windows computer first. "
                "Setup guide: https://ollama.com/download/windows"
            )
        )

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.post(
                f"{settings.OLLAMA_BASE_URL}/api/pull",
                json={"name": payload.model_name, "stream": False}
            )
            return {"status": "initiated", "model": payload.model_name, "response": res.json()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to initiate model pull: {str(e)}")
