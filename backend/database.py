"""Persistent database abstraction supporting SQLite locally and PostgreSQL in production."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.config import Settings


class Base(DeclarativeBase):
    """Base ORM class for NEXUS AI Studio."""


class DatabaseManager:
    """Manages SQLAlchemy engine, session lifecycle, and storage directories."""

    def __init__(self, database_url: str, storage_dir: Path | None = None) -> None:
        self.database_url = database_url
        connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
        if storage_dir is not None:
            for sub in ("db", "jobs", "outputs", "logs"):
                (storage_dir / sub).mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(database_url, connect_args=connect_args, future=True)
        self.SessionLocal = sessionmaker(
            bind=self.engine, autoflush=False, autocommit=False, expire_on_commit=False
        )

    @classmethod
    def from_settings(cls, settings: Settings) -> "DatabaseManager":
        return cls(database_url=settings.database_url, storage_dir=settings.storage_dir)

    def create_tables(self) -> None:
        """Create all tables defined on Base metadata."""
        import backend.db_models  # noqa: F401

        Base.metadata.create_all(bind=self.engine)

    def dispose(self) -> None:
        """Dispose connection pool (closes open SQLite file handles cleanly on Windows)."""
        self.engine.dispose()

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Yield a transactional SQLAlchemy session."""
        db = self.SessionLocal()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()
