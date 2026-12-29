"""
OpenNotebook AI — Production Server Configuration.
Supports container volume paths, local fallback paths, environment-based security controls,
persistent PaddleOCR model caches, CORS allowlists, and strict cloud-OCR policy flags.
"""
import os
import secrets
from pathlib import Path
from typing import List, Optional

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict
    _HAS_SETTINGS_CONFIG_DICT = True
except ImportError:
    from pydantic import BaseSettings
    SettingsConfigDict = None
    _HAS_SETTINGS_CONFIG_DICT = False


def _default_data_dir() -> Path:
    env_dir = os.environ.get("OPENNOTEBOOK_DATA_DIR")
    if env_dir:
        return Path(env_dir)
    if os.name == "nt" and "APPDATA" in os.environ:
        return Path(os.environ["APPDATA"]) / "OpenNotebookAI"
    return Path.cwd() / "data"


class Settings(BaseSettings):
    APP_NAME: str = "OpenNotebook AI"
    APP_VERSION: str = "1.0.0-prod"
    APP_ENV: str = os.environ.get("APP_ENV", "production")
    APP_HOST: str = os.environ.get("APP_HOST", "0.0.0.0")
    APP_PORT: int = int(os.environ.get("APP_PORT", "8765"))
    DEBUG: bool = os.environ.get("DEBUG", "False").lower() in ("1", "true", "yes")

    # Root Storage Paths
    BASE_DIR: Path = Path(__file__).resolve().parent.parent
    DATA_DIR: Path = _default_data_dir()

    # Persistent Subdirectories (individually overridable via environment)
    DOCUMENTS_DIR: Path = Path(os.environ.get("OPENNOTEBOOK_DOCUMENTS_DIR", str(DATA_DIR / "documents")))
    THUMBNAILS_DIR: Path = Path(os.environ.get("OPENNOTEBOOK_THUMBNAILS_DIR", str(DATA_DIR / "thumbnails")))
    DB_PATH: Path = Path(os.environ.get("OPENNOTEBOOK_DB_PATH", str(DATA_DIR / "database" / "opennotebook.db")))
    LOGS_DIR: Path = Path(os.environ.get("OPENNOTEBOOK_LOGS_DIR", str(DATA_DIR / "logs")))
    MODELS_DIR: Path = Path(os.environ.get("OPENNOTEBOOK_MODELS_DIR", str(DATA_DIR / "models")))
    BACKUPS_DIR: Path = Path(os.environ.get("OPENNOTEBOOK_BACKUPS_DIR", str(DATA_DIR / "backups")))

    # Uploads & File Safety
    MAX_UPLOAD_SIZE_MB: int = int(os.environ.get("MAX_UPLOAD_SIZE_MB", "100"))
    ALLOWED_EXTENSIONS: set[str] = {
        ".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".tif",
        ".docx", ".pptx", ".xlsx", ".txt", ".md"
    }

    # OCR Policy & Defaults (tuned for 6-core 16 GB single-container hosts)
    DEFAULT_OCR_ENGINE: str = os.environ.get("DEFAULT_OCR_ENGINE", "local")
    ALLOW_CLOUD_OCR: bool = os.environ.get("ALLOW_CLOUD_OCR", "False").lower() in ("1", "true", "yes")
    OCR_CPU_THREADS: int = max(2, int(os.environ.get("OCR_CPU_THREADS", "6")))
    OCR_REC_BATCH_SIZE: int = max(4, int(os.environ.get("OCR_REC_BATCH_SIZE", "12")))
    PRELOAD_STRUCTURE_OCR: bool = os.environ.get("OPENNOTEBOOK_PRELOAD_STRUCTURE", "0").lower() in ("1", "true", "yes")
    BAIDU_FREE_QUOTA_PAGES: int = 2000

    # Ollama / Local LLM Runtime (single-container loopback default)
    OLLAMA_BASE_URL: str = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    DEFAULT_CHAT_MODEL: str = os.environ.get("DEFAULT_CHAT_MODEL", "llama3.2:3b")
    DEFAULT_EMBEDDING_MODEL: str = os.environ.get("DEFAULT_EMBEDDING_MODEL", "all-minilm")

    # Security & Auth
    AUTH_ENABLED: bool = os.environ.get("OPENNOTEBOOK_AUTH_ENABLED", "True").lower() in ("1", "true", "yes")
    SECRET_KEY: str = os.environ.get("OPENNOTEBOOK_SECRET_KEY", "") or secrets.token_urlsafe(32)
    SECRET_KEY_CONFIGURED: bool = bool(os.environ.get("OPENNOTEBOOK_SECRET_KEY"))
    TOKEN_TTL_MINUTES: int = int(os.environ.get("OPENNOTEBOOK_TOKEN_TTL_MINUTES", "480"))
    CORS_ORIGINS: str = os.environ.get(
        "CORS_ORIGINS",
        "https://localhost,http://localhost,http://localhost:5173,http://127.0.0.1:5173"
    )
    RATE_LIMIT_PER_MINUTE: int = int(os.environ.get("RATE_LIMIT_PER_MINUTE", "180"))

    # Bootstrap Admin Account (optional env seed on empty users table)
    BOOTSTRAP_ADMIN_USERNAME: str = os.environ.get("OPENNOTEBOOK_ADMIN_USERNAME", "admin")
    BOOTSTRAP_ADMIN_PASSWORD: Optional[str] = os.environ.get("OPENNOTEBOOK_ADMIN_PASSWORD")
    BOOTSTRAP_ADMIN_PASSWORD_HASH: Optional[str] = os.environ.get("OPENNOTEBOOK_ADMIN_PASSWORD_HASH")

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    if _HAS_SETTINGS_CONFIG_DICT:
        model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    else:
        class Config:
            env_file = ".env"
            extra = "ignore"


settings = Settings()

# Ensure persistent runtime directories exist cleanly
for _d in (
    settings.DATA_DIR,
    settings.DB_PATH.parent,
    settings.DOCUMENTS_DIR,
    settings.THUMBNAILS_DIR,
    settings.LOGS_DIR,
    settings.MODELS_DIR,
    settings.MODELS_DIR / "paddleocr",
    settings.BACKUPS_DIR,
):
    _d.mkdir(parents=True, exist_ok=True)

# Pin PaddleOCR / PaddleX caches into persistent server storage (no ephemeral container downloads)
_paddle_cache = str(settings.MODELS_DIR / "paddleocr")
os.environ.setdefault("PADDLEX_HOME", _paddle_cache)
os.environ.setdefault("PADDLE_HOME", _paddle_cache)
os.environ.setdefault("HF_HOME", _paddle_cache)
