"""
Main FastAPI Application for OpenNotebook AI — Production Server Edition.
Configures structured logging, security headers, rate limiting, CORS allowlist,
database/OCR startup initialization, readiness probe, authentication & RBAC, and routers.
"""
import logging
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from typing import Deque, Dict

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import settings
from app.database import init_db, SessionLocal
from app.routes import auth, chat, documents, models, notebooks, ocr, po_comparison
from app.services.auth import require_auth, is_auth_enabled
from app.services.local_llm import local_llm_service
from app.services.logging_config import audit_log, configure_logging
from app.services.ocr.registry import get_ocr_registry

configure_logging()
logger = logging.getLogger("opennotebook")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing OpenNotebook AI production database and persistent storage...")
    init_db()
    if settings.APP_ENV == "production" and not settings.SECRET_KEY_CONFIGURED:
        logger.warning(
            "OPENNOTEBOOK_SECRET_KEY is not set; using ephemeral session signing key. "
            "Configure OPENNOTEBOOK_SECRET_KEY in production .env for persistent tokens across restarts."
        )
    if __import__("os").environ.get("OPENNOTEBOOK_PRELOAD_OCR", "1") == "1":
        try:
            logger.info(
                f"Initializing PaddleOCR 3.x pipelines once at startup "
                f"(threads={settings.OCR_CPU_THREADS}, preload_structure={settings.PRELOAD_STRUCTURE_OCR})..."
            )
            get_ocr_registry().initialize_startup_pipelines(preload_structure=settings.PRELOAD_STRUCTURE_OCR)
        except Exception as ocr_init_err:
            logger.warning(f"OCR startup preload warning: {ocr_init_err}")
    logger.info(
        f"OpenNotebook AI Backend started on {settings.APP_HOST}:{settings.APP_PORT} "
        f"(env={settings.APP_ENV}, auth={'enabled' if is_auth_enabled() else 'disabled'}, cloud_ocr={settings.ALLOW_CLOUD_OCR})"
    )
    yield
    logger.info("OpenNotebook AI Backend shutting down cleanly.")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Company-hosted private document intelligence, OCR, RAG, and PO comparison platform.",
    docs_url="/api/docs" if settings.DEBUG else None,
    redoc_url="/api/redoc" if settings.DEBUG else None,
    openapi_url="/api/openapi.json" if settings.DEBUG else None,
    lifespan=lifespan,
)

# CORS configured from environment allowlist (never wildcard with credentials)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

# Lightweight per-IP sliding-window rate limiter (protects upload/LLM/login endpoints)
_rate_buckets: Dict[str, Deque[float]] = defaultdict(deque)


@app.middleware("http")
async def security_and_rate_limit_middleware(request: Request, call_next):
    path = request.url.path
    limit = max(10, settings.RATE_LIMIT_PER_MINUTE)
    if path not in ("/api/health", "/api/ready"):
        fwd = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
        client_ip = fwd or (request.client.host if request.client else "unknown")
        now = time.monotonic()
        bucket = _rate_buckets[client_ip]
        while bucket and now - bucket[0] > 60.0:
            bucket.popleft()
        if len(bucket) >= limit:
            audit_log("security.rate_limited", actor=client_ip, status="denied", client_ip=client_ip, details={"path": path})
            return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded. Please wait before retrying."})
        bucket.append(now)

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Cache-Control"] = "no-store" if path.startswith("/api/auth") else response.headers.get("Cache-Control", "")
    return response


# Authentication router (handles login/status + admin user management)
app.include_router(auth.router)

# Protected application routers (all require authentication when AUTH_ENABLED=True)
_auth_deps = [Depends(require_auth)]
app.include_router(notebooks.router, dependencies=_auth_deps)
app.include_router(documents.router, dependencies=_auth_deps)
app.include_router(ocr.router, dependencies=_auth_deps)
app.include_router(chat.router, dependencies=_auth_deps)
app.include_router(models.router, dependencies=_auth_deps)
app.include_router(po_comparison.router, dependencies=_auth_deps)


@app.get("/api/health")
def health_check():
    """Container liveness probe."""
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "env": settings.APP_ENV,
        "auth_enabled": is_auth_enabled(),
        "cloud_ocr_allowed": settings.ALLOW_CLOUD_OCR,
    }


@app.get("/api/ready")
async def readiness_check():
    """Readiness probe verifying SQLite WAL connectivity, OCR availability, and Ollama status."""
    db_ok = False
    try:
        db = SessionLocal()
        try:
            db.execute(text("SELECT 1"))
            db_ok = True
        finally:
            db.close()
    except Exception as exc:
        logger.error(f"Readiness DB check failed: {exc}")

    ocr_status = get_ocr_registry().list_engines_status()
    llm_status = await local_llm_service.check_runtime_status(force_refresh=True)

    payload = {
        "status": "ready" if db_ok else "degraded",
        "database": "connected" if db_ok else "error",
        "ocr_engines": ocr_status,
        "ollama": {
            "is_running": llm_status.get("is_running", False),
            "version": llm_status.get("version"),
            "endpoint": settings.OLLAMA_BASE_URL,
        },
        "auth_enabled": is_auth_enabled(),
        "cloud_ocr_allowed": settings.ALLOW_CLOUD_OCR,
    }
    if not db_ok:
        return JSONResponse(status_code=503, content=payload)
    return payload


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": str(exc.errors())})


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error processing {request.method} {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(status_code=500, content={"detail": "An internal server error occurred."})
