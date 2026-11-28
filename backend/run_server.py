"""
OpenNotebook AI - Backend Server Entrypoint.
Binds to localhost:8765 for desktop shell security.
"""
import sys
import uvicorn
from app.config import settings

def main():
    print(f"Starting {settings.APP_NAME} Backend on http://{settings.APP_HOST}:{settings.APP_PORT}")
    uvicorn.run(
        "app.main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=False,
        log_level="info"
    )

if __name__ == "__main__":
    main()
