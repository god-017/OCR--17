import sqlite3
import time
import random
import logging
from typing import Generator, Callable, TypeVar, Any
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.exc import OperationalError, DBAPIError
from app.config import settings
from .models import Base

logger = logging.getLogger(__name__)

T = TypeVar("T")

# Create SQLite Engine with 15-second connect timeout
engine = create_engine(
    f"sqlite:///{settings.DB_PATH}",
    connect_args={
        "check_same_thread": False,
        "timeout": 15.0  # Python sqlite3 driver busy wait timeout
    },
    pool_pre_ping=True,
    echo=False
)

# Enable SQLite foreign keys, WAL mode, synchronous NORMAL, and busy_timeout=10000
@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.execute("PRAGMA journal_mode = WAL")
    cursor.execute("PRAGMA busy_timeout = 10000")  # 10,000 ms (10 seconds)
    cursor.execute("PRAGMA synchronous = NORMAL")
    cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def is_transient_db_lock_error(exc: Exception) -> bool:
    """Check if exception represents a transient SQLite lock/busy error."""
    msg = str(exc).lower()
    return "database is locked" in msg or "database table is locked" in msg or "busy" in msg

def execute_with_retry(
    action: Callable[[], T],
    session: Session = None,
    max_retries: int = 5,
    initial_delay: float = 0.05,
    backoff_factor: float = 2.0
) -> T:
    """
    Execute a database action with bounded exponential backoff for transient SQLite lock errors.
    Non-transient errors are re-raised immediately without retrying.
    """
    delay = initial_delay
    last_exc = None

    for attempt in range(1, max_retries + 1):
        try:
            return action()
        except (OperationalError, DBAPIError, sqlite3.OperationalError) as exc:
            if not is_transient_db_lock_error(exc):
                # Non-transient database error (e.g. schema, constraint) - fail fast
                if session:
                    session.rollback()
                raise
            last_exc = exc
            if attempt == max_retries:
                if session:
                    try:
                        session.rollback()
                    except Exception:
                        pass
                logger.error(f"SQLite lock retry exhausted after {attempt} attempts: {exc}")
                raise

            sleep_time = delay + random.uniform(0.01, 0.05)
            logger.warning(
                f"SQLite transient lock detected (attempt {attempt}/{max_retries}). "
                f"Retrying in {sleep_time:.3f}s: {exc}"
            )
            time.sleep(sleep_time)
            delay *= backoff_factor
        except Exception:
            if session:
                session.rollback()
            raise

    raise last_exc

def safe_commit(session: Session, max_retries: int = 5) -> None:
    """Commit session with automatic rollback and retry on transient database locks."""
    execute_with_retry(session.commit, session=session, max_retries=max_retries)

def get_db() -> Generator[Session, None, None]:
    """Dependency that provisions an isolated session per request and guarantees cleanup."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        raise
    finally:
        db.close()

def init_fts5(conn: sqlite3.Connection):
    """Initialize SQLite FTS5 table for fast hybrid full-text search."""
    cursor = conn.cursor()
    cursor.execute("PRAGMA busy_timeout = 10000")
    cursor.execute("""
    CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
        chunk_id UNINDEXED,
        document_id UNINDEXED,
        page_number UNINDEXED,
        source_filename UNINDEXED,
        extracted_text,
        tokenize='unicode61 remove_diacritics 2'
    );
    """)
    conn.commit()
    cursor.close()

def init_db():
    """Create all tables and virtual FTS5 indices, ensuring non-destructive schema upgrades."""
    settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)
    
    # Initialize FTS5 table and non-destructive column additions via raw sqlite connection
    raw_conn = sqlite3.connect(str(settings.DB_PATH), timeout=15.0)
    try:
        init_fts5(raw_conn)
        
        # Verify and apply safe non-destructive migration for rag_enabled on conversations
        cursor = raw_conn.cursor()
        cursor.execute("PRAGMA table_info(conversations)")
        columns = [row[1] for row in cursor.fetchall()]
        if "rag_enabled" not in columns:
            cursor.execute("ALTER TABLE conversations ADD COLUMN rag_enabled BOOLEAN DEFAULT 1 NOT NULL")
            raw_conn.commit()
            logger.info("Non-destructive migration: added 'rag_enabled' column to conversations table.")

        cursor.execute("PRAGMA table_info(document_pages)")
        page_columns = [row[1] for row in cursor.fetchall()]
        if "ocr_metadata_json" not in page_columns:
            cursor.execute("ALTER TABLE document_pages ADD COLUMN ocr_metadata_json TEXT")
            raw_conn.commit()
            logger.info("Non-destructive migration: added 'ocr_metadata_json' column to document_pages table.")
        cursor.close()
    finally:
        raw_conn.close()

    # Bootstrap initial admin user if configured via environment variables and users table is empty
    bootstrap_admin_user()


def bootstrap_admin_user() -> None:
    """Create initial admin account only from explicit env vars when zero users exist."""
    import os
    from .models import User
    from app.services.auth import hash_password

    pw_hash = os.environ.get("OPENNOTEBOOK_ADMIN_PASSWORD_HASH") or settings.BOOTSTRAP_ADMIN_PASSWORD_HASH
    raw_pw = os.environ.get("OPENNOTEBOOK_ADMIN_PASSWORD") or settings.BOOTSTRAP_ADMIN_PASSWORD
    admin_user = os.environ.get("OPENNOTEBOOK_ADMIN_USERNAME") or settings.BOOTSTRAP_ADMIN_USERNAME

    if not pw_hash and not raw_pw:
        return

    db = SessionLocal()
    try:
        if db.query(User).count() == 0:
            final_hash = pw_hash if pw_hash else hash_password(raw_pw)
            db.add(User(username=admin_user, full_name="System Administrator", role="admin", password_hash=final_hash, is_active=True))
            safe_commit(db)
            logger.info(f"Bootstrapped initial admin user '{admin_user}' cleanly.")
    except Exception as exc:
        logger.warning(f"Admin bootstrap skipped: {exc}")
        db.rollback()
    finally:
        db.close()
