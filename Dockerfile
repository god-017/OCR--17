# ==============================================================================
# OpenNotebook AI — Single All-in-One Production Container Dockerfile
# Bundles: Nginx HTTPS Reverse Proxy + Built React Frontend + FastAPI Backend
#          + PaddleOCR 3.x (PP-OCRv6 & PP-StructureV3) + Ollama Runtime
# Tuned for 6-core 11th Gen Intel i5 / 16 GB RAM hosts & standard Linux servers.
# ==============================================================================

FROM ollama/ollama:0.5.7 AS ollama-bin

FROM node:20-alpine AS frontend-build
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
ARG VITE_API_BASE_URL=/api
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
RUN npm run build

FROM python:3.11-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True \
    PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT=False \
    PYTHONPATH=/app/backend \
    OPENNOTEBOOK_DATA_DIR=/app/data \
    PADDLEX_HOME=/app/data/models/paddleocr \
    PADDLE_HOME=/app/data/models/paddleocr \
    HF_HOME=/app/data/models/paddleocr \
    OCR_CPU_THREADS=6 \
    OCR_REC_BATCH_SIZE=12 \
    OPENNOTEBOOK_PRELOAD_STRUCTURE=0

# Install system dependencies for Nginx HTTPS, OpenSSL, PyMuPDF, OpenCV, and PaddleOCR
RUN apt-get update && apt-get install -y --no-install-recommends \
    nginx \
    openssl \
    curl \
    ca-certificates \
    libgl1 \
    libglib2.0-0 \
    libgomp1 \
    libsm6 \
    libxext6 \
    libxrender1 \
    && rm -rf /var/lib/apt/lists/* \
    && rm -f /etc/nginx/sites-enabled/default /etc/nginx/conf.d/default.conf

# Bundle pinned Ollama runtime binary & shared libs inside single container
COPY --from=ollama-bin /bin/ollama /usr/local/bin/ollama
COPY --from=ollama-bin /usr/lib/ollama /usr/lib/ollama

WORKDIR /app

# Install Python backend dependencies
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --upgrade pip && \
    pip install -r /app/backend/requirements.txt

# Copy backend application & preloader
COPY backend/app /app/backend/app
COPY backend/run_server.py /app/backend/run_server.py
COPY deploy/scripts/preload_ocr_models.py /app/deploy/scripts/preload_ocr_models.py

# Copy compiled frontend SPA assets and Nginx single-container config
COPY --from=frontend-build /app/frontend/dist /usr/share/nginx/html
COPY deploy/nginx/nginx.single.conf /etc/nginx/nginx.conf

# Copy supervisor entrypoint (normalize LF line endings for Windows-created builds)
COPY deploy/docker/entrypoint.sh /app/entrypoint.sh
RUN sed -i 's/\r$//' /app/entrypoint.sh && \
    chmod +x /app/entrypoint.sh && \
    mkdir -p /app/data/database /app/data/documents /app/data/thumbnails \
             /app/data/models/paddleocr /app/data/models/ollama /app/data/backups \
             /app/logs /etc/nginx/ssl

# Expose ONLY HTTPS/HTTP reverse-proxy ports (FastAPI 8765 & Ollama 11434 stay internal)
EXPOSE 80 443

HEALTHCHECK --interval=30s --timeout=10s --start-period=90s --retries=3 \
    CMD curl -kfsS https://127.0.0.1/api/health || exit 1

ENTRYPOINT ["/app/entrypoint.sh"]
