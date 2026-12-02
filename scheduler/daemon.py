"""Autonomous story production scheduler with safe queue caps and kill switches."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from backend.config import Settings
from backend.db_models import ProductionJob
from workflows.production_pipeline import ProductionWorkflowRunner


@dataclass
class SchedulerState:
    enabled: bool = False
    max_pending_review: int = 5
    language_cycle: tuple[str, ...] = ("en", "te", "hi")
    format_cycle: tuple[str, ...] = ("youtube_short", "instagram_reel", "facebook_reel")
    tick_count: int = 0
    last_tick_at: Optional[str] = None
    last_job_id: Optional[str] = None


class AutonomousScheduler:
    """Queues and executes autonomous production jobs when explicitly enabled."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.state = SchedulerState()
        self.runner = ProductionWorkflowRunner(settings)

    def status(self, db: Session) -> Dict[str, Any]:
        pending_review = (
            db.query(ProductionJob)
            .filter(ProductionJob.state == "READY_FOR_REVIEW")
            .count()
        )
        return {
            "enabled": self.state.enabled,
            "auto_publish_enabled": self.settings.auto_publish_enabled,
            "max_pending_review": self.state.max_pending_review,
            "current_pending_review": pending_review,
            "tick_count": self.state.tick_count,
            "last_tick_at": self.state.last_tick_at,
            "last_job_id": self.state.last_job_id,
        }

    def toggle(self, enabled: bool) -> Dict[str, Any]:
        self.state.enabled = enabled
        return {"enabled": self.state.enabled}

    def tick(self, db: Session, force: bool = False) -> Dict[str, Any]:
        """Run one autonomous cycle if enabled (or forced in test/manual mode)."""
        if not self.state.enabled and not force:
            return {"status": "skipped", "reason": "Scheduler is paused (enabled=false)."}

        pending_review = (
            db.query(ProductionJob)
            .filter(ProductionJob.state == "READY_FOR_REVIEW")
            .count()
        )
        if pending_review >= self.state.max_pending_review:
            return {
                "status": "paused_backpressure",
                "reason": f"Pending review queue full ({pending_review}/{self.state.max_pending_review}).",
            }

        lang = self.state.language_cycle[self.state.tick_count % len(self.state.language_cycle)]
        fmt = self.state.format_cycle[self.state.tick_count % len(self.state.format_cycle)]

        job = ProductionJob(
            mode="autonomous",
            language=lang,
            target_format=fmt,
        )
        db.add(job)
        db.flush()

        self.runner.run_job(db, job)
        self.state.tick_count += 1
        self.state.last_tick_at = datetime.now(timezone.utc).isoformat()
        self.state.last_job_id = job.id

        return {
            "status": "executed",
            "job_id": job.id,
            "state": job.state,
            "language": job.language,
            "target_format": job.target_format,
        }
