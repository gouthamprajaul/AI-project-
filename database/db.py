"""SQLite database engine, session management, and safe persistence helpers."""

from contextlib import contextmanager
from functools import lru_cache
from typing import Generator, Optional

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from config import DATABASE_URL
from database.models import Base


@event.listens_for(Engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record):
    """Ensure SQLite enforces foreign key constraints on every connection."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


class DatabaseManager:
    """Manages SQLAlchemy engine, schema initialization, and transactional sessions."""

    def __init__(self, database_url: str = DATABASE_URL) -> None:
        self.database_url = database_url
        self.engine = create_engine(
            database_url,
            echo=False,
            future=True,
            connect_args={"check_same_thread": False} if database_url.startswith("sqlite") else {},
        )
        self.SessionLocal = sessionmaker(
            bind=self.engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )

    def create_tables(self) -> None:
        """Create all tables if they do not exist."""
        Base.metadata.create_all(bind=self.engine)

    @contextmanager
    def session_scope(self) -> Generator[Session, None, None]:
        """Provide a transactional scope around a series of operations."""
        session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except SQLAlchemyError:
            session.rollback()
            raise
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()


@lru_cache(maxsize=4)
def get_db_manager(database_url: str = DATABASE_URL) -> DatabaseManager:
    """Return a cached DatabaseManager instance for the given URL."""
    manager = DatabaseManager(database_url)
    manager.create_tables()
    return manager


def init_database(database_url: Optional[str] = None) -> DatabaseManager:
    """Initialize SQLite database tables and return the manager."""
    url = database_url or DATABASE_URL
    manager = get_db_manager(url)
    manager.create_tables()
    return manager

