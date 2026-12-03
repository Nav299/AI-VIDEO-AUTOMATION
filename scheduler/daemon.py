"""Autonomous story production scheduler with safe queue caps and kill switches."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.config import Settings
from backend.db_models import ChannelProfile, ProductionJob, SeriesEpisode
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


CHANNEL_VIDEO_POLICY: Dict[str, Dict[str, str]] = {
    "knowledgestream_ai": {
        "provider": "local_ffmpeg_ui_screenshots",
        "model": "Real UI Captures + Piper/Kokoro ONNX + FFmpeg",
        "rationale": "Uses verified local product screenshots with zero GPU dependency.",
    },
    "nexus_cinema": {
        "provider": "kaggle_free_notebook",
        "model": "Lightricks/LTX-Video-0.9.5",
        "rationale": "LTX achieves 8.8x-10.5x speedup over Wan2.2 offload with crisp human facial close-ups.",
    },
    "origins_uncovered": {
        "provider": "kaggle_free_notebook",
        "model": "Lightricks/LTX-Video-0.9.5",
        "rationale": "Fast 24fps historical/archaeological documentaries with RealVisXL_V4.0 keyframes.",
    },
    "beyond_reality": {
        "provider": "kaggle_free_notebook",
        "model": "Lightricks/LTX-Video-0.9.5",
        "rationale": "Fast speculative-physics visual essays with RealVisXL_V4.0 keyframes.",
    },
    "wildheart_stories": {
        "provider": "kaggle_free_notebook",
        "model": "Wan-AI/Wan2.2-TI2V-5B-Diffusers",
        "rationale": "Selected for animal/creature anatomy fidelity where LTX morphs animal features.",
    },
}


class MultiChannelProductionScheduler:
    """Persistent, quota-aware 5-channel scheduler preventing duplicate GPU submissions and 220-episode floods."""

    MAX_CONCURRENT_KAGGLE_GPU = 2

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.state_path = settings.storage_dir / "scheduler_state.json"

    def _load_state(self) -> Dict[str, Any]:
        if self.state_path.exists():
            try:
                return json.loads(self.state_path.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {
            "active_gpu_kernels": [],
            "completed_episodes": {},
            "last_planned_at": None,
            "max_episodes_per_channel_per_tick": 1,
        }

    def _save_state(self, data: Dict[str, Any]) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def register_active_kernel(self, kernel_id: str, channel_slug: str, episode_number: int, status: str = "RUNNING") -> Dict[str, Any]:
        st = self._load_state()
        kernels: List[Dict[str, Any]] = [
            k for k in st.get("active_gpu_kernels", []) if k.get("kernel_id") != kernel_id
        ]
        if status.upper() in {"QUEUED", "RUNNING"}:
            kernels.append({
                "kernel_id": kernel_id,
                "channel_slug": channel_slug,
                "episode_number": episode_number,
                "status": status.upper(),
                "updated_at": datetime.now(timezone.utc).isoformat(),
            })
        st["active_gpu_kernels"] = kernels
        self._save_state(st)
        return st

    def plan_next_batch(self, db: Session) -> Dict[str, Any]:
        """Select at most 1 next incomplete episode per eligible channel cleanly respecting GPU slot limits."""
        st = self._load_state()
        active_gpu = [k for k in st.get("active_gpu_kernels", []) if str(k.get("status", "")).upper() in {"QUEUED", "RUNNING"}]
        active_targets = {(k.get("channel_slug"), int(k.get("episode_number", 0))) for k in active_gpu}
        free_gpu_slots = max(0, self.MAX_CONCURRENT_KAGGLE_GPU - len(active_gpu))

        channels = db.query(ChannelProfile).order_by(ChannelProfile.slug).all()
        queued_plan: List[Dict[str, Any]] = []
        skipped: List[Dict[str, str]] = []

        for ch in channels:
            if ch.emergency_stopped or not ch.is_active:
                skipped.append({"channel_slug": ch.slug, "reason": "Channel paused / emergency stopped."})
                continue

            next_ep = (
                db.query(SeriesEpisode)
                .filter(
                    SeriesEpisode.channel_id == ch.id,
                    SeriesEpisode.pilot_video_path.is_(None),
                )
                .order_by(SeriesEpisode.episode_number)
                .first()
            )
            if not next_ep:
                skipped.append({"channel_slug": ch.slug, "reason": "No pending unrendered episodes in current queue window."})
                continue

            if (ch.slug, next_ep.episode_number) in active_targets:
                skipped.append({"channel_slug": ch.slug, "reason": f"Duplicate GPU submission prevented: Ep {next_ep.episode_number} already active on Kaggle."})
                continue

            policy = CHANNEL_VIDEO_POLICY.get(ch.slug, CHANNEL_VIDEO_POLICY["nexus_cinema"])
            needs_gpu = policy["provider"] != "local_ffmpeg_ui_screenshots"
            if needs_gpu and free_gpu_slots <= 0:
                skipped.append({"channel_slug": ch.slug, "reason": f"Deferred Ep {next_ep.episode_number}: all {self.MAX_CONCURRENT_KAGGLE_GPU} Kaggle GPU batch slots occupied."})
                continue

            queued_plan.append({
                "channel_slug": ch.slug,
                "episode_id": next_ep.id,
                "episode_number": next_ep.episode_number,
                "episode_title": next_ep.title,
                "selected_provider": policy["provider"],
                "selected_model": policy["model"],
                "rationale": policy["rationale"],
                "resumable_checkpoint": True,
            })
            if needs_gpu:
                free_gpu_slots -= 1

        st["last_planned_at"] = datetime.now(timezone.utc).isoformat()
        self._save_state(st)
        return {
            "active_gpu_sessions": active_gpu,
            "remaining_free_gpu_slots": free_gpu_slots,
            "max_episodes_per_channel_per_tick": 1,
            "planned_next": queued_plan,
            "deferred_or_skipped": skipped,
            "state_persisted_at": str(self.state_path),
        }
