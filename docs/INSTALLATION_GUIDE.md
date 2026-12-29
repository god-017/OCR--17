# Installation & Deployment Guide — Single-Container OpenNotebook AI

## 1. Prerequisites
- Docker Engine (`24+`) & Docker Compose (`v2+`) (Linux host or Windows 10/11 / Server with Docker Desktop WSL2 Linux backend).
- Minimum **6-core x86_64 CPU + 16 GB RAM** (100 GB free SSD recommended).
- Optional GPU acceleration (`--profile gpu`): NVIDIA Driver + `nvidia-container-toolkit`.

## 2. PowerShell One-Shot Setup (Windows)
```powershell
cd D:\OpenNotebookAI-Production
Copy-Item .env.example .env
notepad .env   # Set OPENNOTEBOOK_SECRET_KEY, OPENNOTEBOOK_ADMIN_PASSWORD, and CORS_ORIGINS
.\deploy\scripts\install.ps1          # CPU mode (default, 6-core/16 GB tuned)
# OR: .\deploy\scripts\install.ps1 -UseGpu
.\deploy\scripts\health-check.ps1
```

## 3. Linux Bash Setup (Compose or Standalone `docker run`)
```bash
cd /opt/OpenNotebookAI-Production
cp .env.example .env
SECRET=$(openssl rand -hex 32)
sed -i "s/REPLACE_WITH_RANDOM_64_CHAR_HEX_SECRET_BEFORE_START/$SECRET/" .env
nano .env   # Set OPENNOTEBOOK_ADMIN_PASSWORD and CORS_ORIGINS

# Build & launch single container (entrypoint auto-generates TLS cert if missing & pulls models)
docker compose --profile cpu up -d --build
docker compose --profile cpu logs -f
```
Once healthy, browse to `https://localhost/` (or `https://<server-hostname>/`) and sign in with your configured admin account.
