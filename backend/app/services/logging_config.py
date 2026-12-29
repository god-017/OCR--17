"""
Structured Application & Security Audit Logging Configuration.
Writes rotating logs to settings.LOGS_DIR/opennotebook.log and audit events to settings.LOGS_DIR/audit.log.
Never logs sensitive document text or raw authentication secrets.
"""
import json
import logging
from logging.handlers import RotatingFileHandler
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from app.config import settings


def configure_logging() -> None:
    """Configure root/application loggers + dedicated rotating security audit logger."""
    log_level = logging.DEBUG if settings.DEBUG else logging.INFO
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%SZ",
    )

    root = logging.getLogger("opennotebook")
    root.setLevel(log_level)
    if not root.handlers:
        stream_h = logging.StreamHandler()
        stream_h.setFormatter(formatter)
        root.addHandler(stream_h)

        app_log_path = settings.LOGS_DIR / "opennotebook.log"
        file_h = RotatingFileHandler(
            str(app_log_path),
            maxBytes=10 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        file_h.setFormatter(formatter)
        root.addHandler(file_h)

    audit_logger = logging.getLogger("opennotebook.audit")
    audit_logger.setLevel(logging.INFO)
    audit_logger.propagate = False
    if not audit_logger.handlers:
        audit_path = settings.LOGS_DIR / "audit.log"
        audit_h = RotatingFileHandler(
            str(audit_path),
            maxBytes=10 * 1024 * 1024,
            backupCount=10,
            encoding="utf-8",
        )
        audit_h.setFormatter(logging.Formatter("%(message)s"))
        audit_logger.addHandler(audit_h)


def audit_log(
    event: str,
    actor: str = "system",
    status: str = "success",
    client_ip: str = "",
    details: Optional[Dict[str, Any]] = None,
) -> None:
    """Emit structured JSON audit record for sensitive operations (without confidential file content)."""
    audit_logger = logging.getLogger("opennotebook.audit")
    if not audit_logger.handlers:
        configure_logging()
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": event,
        "actor": actor,
        "status": status,
        "client_ip": client_ip,
        "details": details or {},
    }
    audit_logger.info(json.dumps(record, ensure_ascii=False))
