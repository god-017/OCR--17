#!/usr/bin/env bash
set -euo pipefail

# Single-Container Supervisor for OpenNotebook AI
# Orchestrates internal Ollama -> FastAPI + PaddleOCR -> Nginx HTTPS Reverse Proxy

mkdir -p /app/data/database /app/data/documents /app/data/thumbnails \
         /app/data/models/paddleocr /app/data/models/ollama /app/data/backups \
         /app/logs /etc/nginx/ssl

# 1. Auto-generate self-signed TLS cert on first boot if none mounted
if [ ! -f /etc/nginx/ssl/server.crt ] || [ ! -f /etc/nginx/ssl/server.key ]; then
    echo "[opennotebook] No TLS certificate mounted; generating internal self-signed cert..."
    openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
        -keyout /etc/nginx/ssl/server.key \
        -out /etc/nginx/ssl/server.crt \
        -subj "/C=IN/O=CompanyInternal/CN=localhost" >/dev/null 2>&1
    chmod 600 /etc/nginx/ssl/server.key
fi

# 2. Internal loopback Ollama configuration (tuned for 16 GB RAM single-container host)
export OLLAMA_HOST="127.0.0.1:11434"
export OLLAMA_MODELS="${OPENNOTEBOOK_MODELS_DIR:-/app/data/models}/ollama"
export OLLAMA_NUM_PARALLEL="${OLLAMA_NUM_PARALLEL:-1}"
export OLLAMA_MAX_LOADED_MODELS="${OLLAMA_MAX_LOADED_MODELS:-1}"
export OLLAMA_KEEP_ALIVE="${OLLAMA_KEEP_ALIVE:-5m}"
export OLLAMA_BASE_URL="${OLLAMA_BASE_URL:-http://127.0.0.1:11434}"
export APP_HOST="127.0.0.1"
export APP_PORT="${APP_PORT:-8765}"

OLLAMA_PID=""
BACKEND_PID=""
NGINX_PID=""

cleanup() {
    echo "[opennotebook] Shutting down single-container services gracefully..."
    [ -n "$NGINX_PID" ] && kill -QUIT "$NGINX_PID" 2>/dev/null || true
    [ -n "$BACKEND_PID" ] && kill -TERM "$BACKEND_PID" 2>/dev/null || true
    [ -n "$OLLAMA_PID" ] && kill -TERM "$OLLAMA_PID" 2>/dev/null || true
    wait 2>/dev/null || true
    exit 0
}
trap cleanup SIGTERM SIGINT

# 3. Start local Ollama daemon on loopback
echo "[opennotebook] Starting internal Ollama runtime (127.0.0.1:11434)..."
ollama serve >/app/logs/ollama.log 2>&1 &
OLLAMA_PID=$!

for i in $(seq 1 30); do
    if curl -fsS http://127.0.0.1:11434/api/version >/dev/null 2>&1; then
        echo "[opennotebook] Ollama is ready."
        break
    fi
    sleep 1
done

# 4. Pull default LLM & embedding models into persistent storage if absent
if [ "${AUTO_PULL_MODELS:-true}" = "true" ] && curl -fsS http://127.0.0.1:11434/api/version >/dev/null 2>&1; then
    CHAT_MODEL="${DEFAULT_CHAT_MODEL:-llama3.2:3b}"
    EMB_MODEL="${DEFAULT_EMBEDDING_MODEL:-all-minilm}"
    INSTALLED=$(ollama list 2>/dev/null || true)
    if ! echo "$INSTALLED" | grep -q "${CHAT_MODEL}"; then
        echo "[opennotebook] Pulling default LLM '${CHAT_MODEL}' into persistent storage..."
        ollama pull "${CHAT_MODEL}" || echo "[opennotebook] Warning: could not pull ${CHAT_MODEL} (offline?)"
    fi
    if ! echo "$INSTALLED" | grep -q "${EMB_MODEL}"; then
        echo "[opennotebook] Pulling embedding model '${EMB_MODEL}' into persistent storage..."
        ollama pull "${EMB_MODEL}" || echo "[opennotebook] Warning: could not pull ${EMB_MODEL} (offline?)"
    fi
fi

# 5. Preload PaddleOCR weights if cache directory is empty & enabled
if [ "${PRELOAD_OCR_ON_BOOT:-false}" = "true" ]; then
    python /app/deploy/scripts/preload_ocr_models.py || true
fi

# 6. Start FastAPI + PaddleOCR single-worker backend on 127.0.0.1:8765
echo "[opennotebook] Starting FastAPI backend on 127.0.0.1:${APP_PORT}..."
python /app/backend/run_server.py &
BACKEND_PID=$!

for i in $(seq 1 60); do
    if curl -fsS "http://127.0.0.1:${APP_PORT}/api/health" >/dev/null 2>&1; then
        echo "[opennotebook] Backend is healthy."
        break
    fi
    sleep 1
done

# 7. Validate & launch Nginx HTTPS edge proxy in foreground
nginx -t
echo "[opennotebook] Launching Nginx HTTPS reverse proxy on ports 80/443..."
nginx -g "daemon off;" &
NGINX_PID=$!

# Supervise critical child processes (exit container if backend or nginx dies so Docker restarts cleanly)
wait -n "$BACKEND_PID" "$NGINX_PID"
STATUS=$?
echo "[opennotebook] Critical process exited with code ${STATUS}; stopping container..."
cleanup
