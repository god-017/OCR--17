"""
OpenNotebook AI — Production Backend Server Entrypoint.
Note: Enforces single Uvicorn worker (`workers=1`) so SQLite WAL writes and in-memory PO report state stay consistent.
"""
import uvicorn
from app.config import settings


def main():
    print(f"Starting {settings.APP_NAME} Production Server on http://{settings.APP_HOST}:{settings.APP_PORT}")
    uvicorn.run(
        "app.main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        workers=1,
        reload=False,
        proxy_headers=True,
        forwarded_allow_ips="*",
        log_level="debug" if settings.DEBUG else "info",
    )


if __name__ == "__main__":
    main()
