from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db, AppSettings
from app.services.credential_manager import (
    set_baidu_credentials, has_baidu_credentials, clear_baidu_credentials
)
from app.services.quota_tracker import (
    get_monthly_quota_limit, set_monthly_quota_limit, get_monthly_usage_pages,
    get_current_month_str, MONTHLY_FREE_QUOTA_DEFAULT
)
from app.services.baidu_ocr import BaiduOCRClient
from app.services.ocr_engine import OCREngineRouter
from app.schemas.schemas import (
    OCREngineInfo, OCRSettingsResponse, OCRSettingsUpdate,
    BaiduCredentialInput, BaiduValidateResponse, OCRUsageResponse
)
from app.services.auth import AuthenticatedUser, require_admin
from app.services.logging_config import audit_log
from app.config import settings

router = APIRouter(prefix="/api/ocr", tags=["ocr"])

@router.get("/engines", response_model=List[OCREngineInfo])
def get_available_engines():
    """List available local and cloud OCR engines."""
    return OCREngineRouter.get_available_engines()

@router.get("/settings", response_model=OCRSettingsResponse)
def get_ocr_settings(db: Session = Depends(get_db)):
    """Retrieve current OCR configurations, quota tracking, and cloud consent status."""
    engine_setting = db.query(AppSettings).filter(AppSettings.key == "ocr_engine").first()
    current_engine = engine_setting.value if engine_setting else settings.DEFAULT_OCR_ENGINE

    consent_setting = db.query(AppSettings).filter(AppSettings.key == "baidu_cloud_consent").first()
    consent = (consent_setting.value.lower() == "true") if consent_setting else False

    limit = get_monthly_quota_limit(db)
    used = get_monthly_usage_pages(db)
    remaining = max(0, limit - used)

    return OCRSettingsResponse(
        current_engine=current_engine,
        has_baidu_credentials=has_baidu_credentials(),
        baidu_monthly_limit=limit,
        baidu_current_month_used=used,
        baidu_remaining_pages=remaining,
        baidu_free_quota=MONTHLY_FREE_QUOTA_DEFAULT,
        cloud_consent_given=consent
    )

@router.post("/settings", response_model=OCRSettingsResponse)
def update_ocr_settings(
    payload: OCRSettingsUpdate,
    current_user: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Update active OCR engine, custom quota limits, and cloud consent."""
    if payload.engine is not None:
        if payload.engine not in ["local", "paddleocr", "pp_structurev3", "baidu"]:
            raise HTTPException(
                status_code=400,
                detail="Invalid engine. Must be 'local', 'paddleocr', 'pp_structurev3', or 'baidu'",
            )
        if payload.engine == "baidu" and not settings.ALLOW_CLOUD_OCR:
            raise HTTPException(
                status_code=403,
                detail="Cloud OCR (Baidu) is disabled by company server security policy (ALLOW_CLOUD_OCR=False).",
            )
        
        # If switching to Baidu, verify credentials exist
        if payload.engine == "baidu" and not has_baidu_credentials():
            raise HTTPException(
                status_code=400,
                detail="Cannot switch to Baidu OCR: Please configure and validate your Baidu API credentials first."
            )

        setting = db.query(AppSettings).filter(AppSettings.key == "ocr_engine").first()
        if not setting:
            setting = AppSettings(key="ocr_engine", value=payload.engine)
            db.add(setting)
        else:
            setting.value = payload.engine

    if payload.baidu_monthly_limit is not None:
        if payload.baidu_monthly_limit < 1:
            raise HTTPException(status_code=400, detail="Monthly limit must be at least 1 page")
        set_monthly_quota_limit(db, payload.baidu_monthly_limit)

    if payload.cloud_consent_given is not None:
        c_setting = db.query(AppSettings).filter(AppSettings.key == "baidu_cloud_consent").first()
        val_str = "true" if payload.cloud_consent_given else "false"
        if not c_setting:
            c_setting = AppSettings(key="baidu_cloud_consent", value=val_str)
            db.add(c_setting)
        else:
            c_setting.value = val_str

    db.commit()
    audit_log("ocr.settings_updated", actor=current_user.username, details={"engine": payload.engine})
    return get_ocr_settings(db)

@router.post("/baidu/credentials")
def save_baidu_credentials(
    payload: BaiduCredentialInput,
    current_user: AuthenticatedUser = Depends(require_admin),
):
    """Store Baidu API credentials (only when ALLOW_CLOUD_OCR=True)."""
    if not settings.ALLOW_CLOUD_OCR:
        raise HTTPException(status_code=403, detail="Cloud OCR credentials are disabled by company security policy.")
    if not payload.api_key.strip() or not payload.secret_key.strip():
        raise HTTPException(status_code=400, detail="API Key and Secret Key cannot be blank")

    success = set_baidu_credentials(payload.api_key, payload.secret_key)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to securely store credentials")

    audit_log("ocr.baidu_credentials_saved", actor=current_user.username)
    return {"status": "saved", "message": "Baidu API credentials securely stored"}

@router.delete("/baidu/credentials")
def remove_baidu_credentials(db: Session = Depends(get_db)):
    """Remove stored Baidu credentials and reset engine to Local OCR."""
    clear_baidu_credentials()

    # Revert engine to local
    setting = db.query(AppSettings).filter(AppSettings.key == "ocr_engine").first()
    if setting:
        setting.value = "local"
        db.commit()

    return {"status": "removed", "message": "Baidu API credentials removed. Reverted to Local OCR."}

@router.post("/baidu/validate", response_model=BaiduValidateResponse)
async def validate_baidu_credentials(payload: Optional[BaiduCredentialInput] = None):
    """Validate Baidu credentials using the official OAuth and test recognition endpoint."""
    client = BaiduOCRClient(
        api_key=payload.api_key if payload else None,
        secret_key=payload.secret_key if payload else None
    )
    res = await client.validate_credentials()
    return BaiduValidateResponse(
        is_valid=res["is_valid"],
        message=res["message"],
        access_token_obtained=res["access_token_obtained"],
        sample_ocr_tested=res["sample_ocr_tested"]
    )

@router.get("/usage", response_model=OCRUsageResponse)
def get_ocr_usage(db: Session = Depends(get_db)):
    """Retrieve locally tracked OCR usage details."""
    month = get_current_month_str()
    baidu_used = get_monthly_usage_pages(db, month)
    limit = get_monthly_quota_limit(db)

    # Local usage count
    from app.database.models import OCRUsage
    from sqlalchemy import func
    local_used = db.query(func.coalesce(func.sum(OCRUsage.pages_count), 0))\
        .filter(OCRUsage.engine.like("local%"), OCRUsage.month_year == month)\
        .scalar()

    return OCRUsageResponse(
        current_month=month,
        baidu_used=int(baidu_used),
        baidu_limit=int(limit),
        local_used=int(local_used),
        disclaimer="Locally tracked usage. The 2,000 pages free quota is subject to Baidu account eligibility."
    )
