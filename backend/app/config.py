import os
from pathlib import Path

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict
    _HAS_SETTINGS_CONFIG_DICT = True
except ImportError:
    try:
        from pydantic import BaseSettings
        SettingsConfigDict = None
        _HAS_SETTINGS_CONFIG_DICT = False
    except ImportError:
        raise ImportError(
            "Pydantic is required by OpenNotebook AI backend. "
            "Please run with the configured virtual environment: .venv\\Scripts\\python"
        )

class Settings(BaseSettings):
    APP_NAME: str = "OpenNotebook AI"
    APP_VERSION: str = "0.1.0"
    APP_HOST: str = "127.0.0.1"
    APP_PORT: int = 8765
    DEBUG: bool = True

    # Storage Paths
    BASE_DIR: Path = Path(__file__).resolve().parent.parent
    DATA_DIR: Path = Path(os.environ.get(
        "OPENNOTEBOOK_DATA_DIR",
        str(Path(os.environ.get("APPDATA", str(Path.home()))) / "OpenNotebookAI")
    ))
    
    # Subdirectories
    DOCUMENTS_DIR: Path = DATA_DIR / "documents"
    THUMBNAILS_DIR: Path = DATA_DIR / "thumbnails"
    DB_PATH: Path = DATA_DIR / "opennotebook.db"

    # Uploads
    MAX_UPLOAD_SIZE_MB: int = 100
    ALLOWED_EXTENSIONS: set[str] = {
        ".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".tif",
        ".docx", ".pptx", ".xlsx", ".txt", ".md"
    }

    # OCR Defaults
    DEFAULT_OCR_ENGINE: str = "local"  # "local" or "baidu"
    BAIDU_FREE_QUOTA_PAGES: int = 2000
    
    # Ollama / Local LLM
    OLLAMA_BASE_URL: str = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    DEFAULT_CHAT_MODEL: str = "llama3.2:3b"
    DEFAULT_EMBEDDING_MODEL: str = "all-minilm"

    if _HAS_SETTINGS_CONFIG_DICT:
        model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    else:
        class Config:
            env_file = ".env"
            extra = "ignore"

settings = Settings()

# Ensure directories exist
settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
settings.DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)
settings.THUMBNAILS_DIR.mkdir(parents=True, exist_ok=True)
