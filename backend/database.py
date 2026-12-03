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
        """Create all tables defined on Base metadata and apply idempotent SQLite column migrations."""
        import backend.db_models  # noqa: F401
        from sqlalchemy import text

        Base.metadata.create_all(bind=self.engine)
        if self.database_url.startswith("sqlite"):
            expected_cols = {
                "contact_sheet_path": "TEXT",
                "narration_wav_path": "TEXT",
                "captions_srt_path": "TEXT",
                "story_fingerprint": "VARCHAR(64)",
                "generation_logs_json": "TEXT DEFAULT '[]'",
                "visual_style": "VARCHAR(64) DEFAULT '2d_layered_animation'",
                "render_quality": "VARCHAR(32) DEFAULT 'draft_540x960'",
            }
            with self.engine.begin() as conn:
                existing = {
                    row[1]
                    for row in conn.execute(text("PRAGMA table_info(production_jobs)")).fetchall()
                }
                for col_name, col_type in expected_cols.items():
                    if col_name not in existing:
                        conn.execute(
                            text(f"ALTER TABLE production_jobs ADD COLUMN {col_name} {col_type}")
                        )
                story_cols = {
                    row[1]
                    for row in conn.execute(text("PRAGMA table_info(cinematic_story_projects)")).fetchall()
                }
                for col_name, col_type in {"channel_id": "VARCHAR(36)", "episode_id": "VARCHAR(36)"}.items():
                    if col_name not in story_cols:
                        conn.execute(
                            text(f"ALTER TABLE cinematic_story_projects ADD COLUMN {col_name} {col_type}")
                        )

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
