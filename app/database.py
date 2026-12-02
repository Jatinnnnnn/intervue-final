"""SQLAlchemy engine + session factory for the local SQLite database.

The app talks to the database only through the ORM models in app/models.py,
so all table definitions, constraints and cascades live in one place.
"""
from contextlib import contextmanager

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker

from .config import DATABASE_URL, DB_PATH
from .models import Base

# FastAPI may touch the same file from several threads, so allow cross-thread use.
engine = create_engine(DATABASE_URL, future=True,
                       connect_args={'check_same_thread': False, 'timeout': 15})


@event.listens_for(engine, 'connect')
def _sqlite_pragmas(connection, _record):
    cursor = connection.cursor()
    cursor.execute('PRAGMA foreign_keys=ON')   # required for ON DELETE CASCADE in SQLite
    cursor.execute('PRAGMA journal_mode=WAL')  # safer concurrent reads/writes
    cursor.close()


SessionLocal = sessionmaker(bind=engine, future=True, expire_on_commit=False, autoflush=False)


@contextmanager
def db():
    """Transaction scope: commit on success, rollback on any error, always close."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def check_connection():
    """Used by startup and by check_setup.py to fail with one clear message."""
    with engine.connect() as connection:
        connection.execute(text('SELECT 1'))
    return True


def init_db():
    """Create every table that does not exist yet (existing data is never deleted)."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(engine)
    return sorted(Base.metadata.tables)


__all__ = ['engine', 'SessionLocal', 'db', 'check_connection', 'init_db']
