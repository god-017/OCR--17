"""
Baidu Quota Tracking and Safety System.
Tracks monthly usage locally. Stops processing when the 2,000 pages free limit
(or user-configured threshold) is reached to prevent unexpected costs.
"""
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database.models import OCRUsage, AppSettings
from app.config import settings

MONTHLY_FREE_QUOTA_DEFAULT = 2000

def get_current_month_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")

def get_monthly_quota_limit(db: Session) -> int:
    """Retrieve configured monthly limit (default 2000 pages)."""
    setting = db.query(AppSettings).filter(AppSettings.key == "baidu_monthly_limit").first()
    if setting and setting.value:
        try:
            return int(setting.value)
        except ValueError:
            pass
    return settings.BAIDU_FREE_QUOTA_PAGES

def set_monthly_quota_limit(db: Session, limit: int) -> None:
    """Set custom monthly quota limit (e.g. 1000 for extra safety)."""
    setting = db.query(AppSettings).filter(AppSettings.key == "baidu_monthly_limit").first()
    if not setting:
        setting = AppSettings(key="baidu_monthly_limit", value=str(limit))
        db.add(setting)
    else:
        setting.value = str(limit)
    db.commit()

def get_monthly_usage_pages(db: Session, month_year: str = None) -> int:
    """Get total pages processed with Baidu OCR in the specified month (locally tracked)."""
    if not month_year:
        month_year = get_current_month_str()
    
    total = db.query(func.coalesce(func.sum(OCRUsage.pages_count), 0))\
        .filter(OCRUsage.engine == "baidu", OCRUsage.month_year == month_year)\
        .scalar()
    return int(total)

def record_ocr_usage(db: Session, engine_type: str, pages_count: int, document_id: str = None, metadata_json: str = None) -> OCRUsage:
    """Record an OCR transaction in local database."""
    usage = OCRUsage(
        engine=engine_type,
        pages_count=pages_count,
        document_id=document_id,
        month_year=get_current_month_str(),
        metadata_json=metadata_json
    )
    db.add(usage)
    db.commit()
    db.refresh(usage)
    return usage

def check_baidu_quota_safety(db: Session, incoming_pages: int = 1) -> tuple[bool, str, dict]:
    """
    Check if requested pages can be processed safely under free quota.
    Returns: (is_allowed, reason, quota_stats)
    """
    limit = get_monthly_quota_limit(db)
    current_used = get_monthly_usage_pages(db)
    remaining = max(0, limit - current_used)

    stats = {
        "monthly_limit": limit,
        "current_month_used": current_used,
        "remaining_pages": remaining,
        "requested_pages": incoming_pages,
        "month": get_current_month_str(),
        "is_exhausted": current_used >= limit,
        "disclaimer": "Locally tracked usage. Free quota of 2,000 pages/month is subject to Baidu account eligibility."
    }

    if current_used + incoming_pages > limit:
        reason = (
            f"Baidu OCR quota protection triggered: Processing {incoming_pages} page(s) "
            f"would exceed monthly safe limit ({current_used}/{limit} used). "
            f"Switched to Local OCR to prevent unexpected costs."
        )
        return False, reason, stats

    return True, "Within quota", stats
