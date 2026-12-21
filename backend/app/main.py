"""
Main FastAPI Application for OpenNotebook AI.
Configures CORS, lifespan initialization, route inclusion, and error handling.
"""
import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import init_db
from app.routes import notebooks, documents, ocr, chat, models, po_comparison
from app.services.ocr.registry import get_ocr_registry

# Setup logging
logging.basicConfig(
    level=logging.INFO if settings.DEBUG else logging.WARNING,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("opennotebook")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Ensure database tables, FTS5 virtual tables and storage folders exist
    logger.info("Initializing OpenNotebook AI database and storage...")
    init_db()
    if os.environ.get("OPENNOTEBOOK_PRELOAD_OCR", "1") == "1":
        try:
            logger.info("Initializing PaddleOCR 3.x (PP-OCRv6 & PP-StructureV3) pipelines once at startup...")
            get_ocr_registry().initialize_startup_pipelines(preload_structure=True)
        except Exception as ocr_init_err:
            logger.warning(f"OCR startup preload warning (fallback preserved): {ocr_init_err}")
    logger.info("OpenNotebook AI Backend started successfully on 127.0.0.1:8765.")
    yield
    logger.info("OpenNotebook AI Backend shutting down.")

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Privacy-focused document intelligence platform with local OCR and local LLM inference.",
    lifespan=lifespan
)

# Desktop Security: CORS configured strictly for localhost and Tauri app origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8765",
        "http://127.0.0.1:8765",
        "tauri://localhost",
        "https://tauri.localhost"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount thumbnails directory for secure local preview
app.mount("/static/thumbnails", StaticFiles(directory=str(settings.THUMBNAILS_DIR)), name="thumbnails")

# Register API routers
app.include_router(notebooks.router)
app.include_router(documents.router)
app.include_router(ocr.router)
app.include_router(chat.router)
app.include_router(models.router)
app.include_router(po_comparison.router)

@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "data_dir": str(settings.DATA_DIR)
    }

from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.exceptions import RequestValidationError

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail}
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"detail": str(exc.errors())}
    )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error processing {request.method} {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": f"An internal server error occurred: {str(exc)}"}
    )
