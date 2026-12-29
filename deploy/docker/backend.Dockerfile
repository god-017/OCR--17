# Backend Dockerfile — OpenNotebook AI Production Server (Python 3.11 + PaddleOCR 3.x + FastAPI)
FROM python:3.11-slim-bookworm AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True \
    PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT=False

# System libraries required by PyMuPDF, OpenCV, Pillow, and PaddleOCR
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    libgl1 \
    libglib2.0-0 \
    libgomp1 \
    libsm6 \
    libxext6 \
    libxrender1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --upgrade pip && \
    pip install -r /app/backend/requirements.txt

COPY backend/app /app/backend/app
COPY backend/run_server.py /app/backend/run_server.py
COPY deploy/scripts/preload_ocr_models.py /app/deploy/scripts/preload_ocr_models.py

# Create non-root runtime user and persistent directory mount targets
RUN useradd --create-home --uid 1000 opennotebook && \
    mkdir -p /app/data/database /app/data/documents /app/data/thumbnails /app/data/models/paddleocr /app/data/backups /app/logs && \
    chown -R opennotebook:opennotebook /app

USER opennotebook

ENV PYTHONPATH=/app/backend \
    APP_HOST=0.0.0.0 \
    APP_PORT=8765 \
    OPENNOTEBOOK_DATA_DIR=/app/data \
    PADDLEX_HOME=/app/data/models/paddleocr \
    PADDLE_HOME=/app/data/models/paddleocr \
    HF_HOME=/app/data/models/paddleocr

EXPOSE 8765

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8765/api/health || exit 1

# Single Uvicorn worker enforces SQLite WAL write serialization
CMD ["python", "/app/backend/run_server.py"]
