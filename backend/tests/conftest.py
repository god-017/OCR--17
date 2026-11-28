"""Test configuration and fixtures."""
import os
import pytest
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Set test environment
os.environ["OPENNOTEBOOK_DATA_DIR"] = str(Path(__file__).parent / "test_data")

from app.database.models import Base
from app.database.session import init_fts5
import sqlite3

TEST_DB_PATH = Path(__file__).parent / "test_data" / "test.db"

@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    from app.database import init_db
    init_db()

    yield

    # Cleanup after tests
    try:
        import shutil
        shutil.rmtree(str(TEST_DB_PATH.parent), ignore_errors=True)
    except Exception:
        pass

@pytest.fixture
def db_session():
    from app.database.session import SessionLocal
    session = SessionLocal()
    
    # Clean tables before each test for complete isolation
    try:
        from sqlalchemy import text
        for table in reversed(Base.metadata.sorted_tables):
            session.execute(table.delete())
        try:
            session.execute(text("DELETE FROM chunks_fts"))
        except Exception:
            pass
        session.commit()
    except Exception:
        session.rollback()

    try:
        yield session
    finally:
        session.close()
