"""Autonomous story production scheduler with safe queue caps and kill switches."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import sys
import tempfile
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.config import Settings
from backend.db_models import (
    ChannelAnalyticsSnapshot,
    ChannelProfile,
    ChannelPublishJob,
    ProductionJob,
    SeriesEpisode,
    TrendSignal,
)
from workflows.production_pipeline import ProductionWorkflowRunner
from agents.creative_intelligence_pipeline import CreativeIntelligencePipeline, PipelineStage, QualityStatus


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
        "rationale": "LTX-Video-0.9.5 paired with RealVisXL+IP-Adapter animal anchors renders expressive anthropomorphic animal cinema (zero human actors).",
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
    _EXECUTION_LOCK = threading.Lock()

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.state_path = settings.storage_dir / "scheduler_state.json"
        self.lock_path = settings.storage_dir / ".scheduler.lock"

    def _acquire_process_lock(self) -> Optional[Any]:
        """Acquire non-blocking cross-process OS file lock alongside in-process thread mutex."""
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        fh = open(self.lock_path, "a+b")
        try:
            if sys.platform == "win32":
                import msvcrt
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fh
        except OSError:
            fh.close()
            return None

    @staticmethod
    def _release_process_lock(fh: Optional[Any]) -> None:
        if fh is None:
            return
        try:
            if sys.platform == "win32":
                import msvcrt
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        finally:
            fh.close()

    @staticmethod
    def _atomic_write_json(target: Path, data: Any) -> None:
        """Write JSON atomically via temp file + fsync + os.replace to prevent crash corruption."""
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=f".{target.stem}_", suffix=".tmp", dir=str(target.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_name, target)
        finally:
            if os.path.exists(tmp_name):
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass

    def _load_state(self) -> Dict[str, Any]:
        if self.state_path.exists():
            try:
                return json.loads(self.state_path.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {
            "active_gpu_kernels": [],
            "failed_kernels": [],
            "completed_episodes": {},
            "last_planned_at": None,
            "max_episodes_per_channel_per_tick": 1,
        }

    def _save_state(self, data: Dict[str, Any]) -> None:
        self._atomic_write_json(self.state_path, data)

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

    def _paused_channel_slugs(self, db: Session) -> set[str]:
        paused: set[str] = set()
        for ch in db.query(ChannelProfile).all():
            sched_cfg = json.loads(ch.publishing_schedule_json or "{}")
            if ch.emergency_stopped or not ch.is_active or sched_cfg.get("scheduling_enabled") is False:
                paused.add(ch.slug)
        return paused

    def plan_next_batch(self, db: Session) -> Dict[str, Any]:
        """Select at most 1 next incomplete episode per eligible channel cleanly respecting GPU slot limits."""
        st = self._load_state()
        paused_slugs = self._paused_channel_slugs(db)
        active_gpu = [
            k for k in st.get("active_gpu_kernels", [])
            if str(k.get("status", "")).upper() in {"QUEUED", "RUNNING"} and k.get("channel_slug") not in paused_slugs
        ]
        active_targets = {(k.get("channel_slug"), int(k.get("episode_number", 0))) for k in active_gpu}
        free_gpu_slots = max(0, self.MAX_CONCURRENT_KAGGLE_GPU - len(active_gpu))

        channels = db.query(ChannelProfile).order_by(ChannelProfile.slug).all()
        queued_plan: List[Dict[str, Any]] = []
        skipped: List[Dict[str, str]] = []

        for ch in channels:
            sched_cfg = json.loads(ch.publishing_schedule_json or "{}")
            if ch.emergency_stopped or not ch.is_active or sched_cfg.get("scheduling_enabled") is False:
                skipped.append({"channel_slug": ch.slug, "reason": "Channel scheduling temporarily paused / emergency stopped (existing work preserved)."})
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

    def execute_cycle(
        self,
        db: Session,
        force_channel_slug: Optional[str] = None,
        clip_provider_fn: Optional[Any] = None,
        gpu_runner: Optional[Any] = None,
        refresh_live_signals: bool = True,
    ) -> Dict[str, Any]:
        """Execute a full resumable 6-stage autonomous cycle: trend/analytics -> script -> clips -> compose -> gates -> publish prep."""
        if not self._EXECUTION_LOCK.acquire(blocking=False):
            return {
                "status": "skipped_concurrent_execution",
                "reason": "Another multi-channel scheduler execution thread is already running.",
            }
        proc_lock = self._acquire_process_lock()
        if proc_lock is None:
            self._EXECUTION_LOCK.release()
            return {
                "status": "skipped_concurrent_execution",
                "reason": "Another OS process holds the multi-channel scheduler lock.",
            }
        try:
            return self._execute_cycle_locked(
                db=db,
                force_channel_slug=force_channel_slug,
                clip_provider_fn=clip_provider_fn,
                gpu_runner=gpu_runner,
                refresh_live_signals=refresh_live_signals,
            )
        finally:
            self._release_process_lock(proc_lock)
            self._EXECUTION_LOCK.release()

    def _gather_trend_and_analytics_feedback(
        self,
        db: Session,
        ch: ChannelProfile,
        refresh_live: bool = True,
    ) -> Dict[str, Any]:
        """Stage 0b: Gather channel trend signals and live YouTube analytics feedback cleanly."""
        from agents.channel_series_engine import MultiChannelSeriesManager
        from agents.trend_intelligence import TrendIntelligenceAgent
        from publishing.multi_channel_youtube import MultiChannelYouTubeService

        allow_net = bool(refresh_live and "unittest" not in sys.modules)
        now = datetime.now(timezone.utc)

        trends = (
            db.query(TrendSignal)
            .filter(TrendSignal.channel_id == ch.id)
            .order_by(TrendSignal.priority_score.desc(), TrendSignal.retrieved_at.desc())
            .limit(5)
            .all()
        )
        stale_trends = True
        if trends and trends[0].retrieved_at:
            ret_dt = trends[0].retrieved_at
            if ret_dt.tzinfo is None:
                ret_dt = ret_dt.replace(tzinfo=timezone.utc)
            stale_trends = (now - ret_dt) > timedelta(hours=12)

        trend_refresh_status = "cached" if trends else "none"
        if (not trends or stale_trends) and allow_net:
            try:
                TrendIntelligenceAgent().refresh_trends_for_channel(db, channel_id=ch.id, region="IN")
                trends = (
                    db.query(TrendSignal)
                    .filter(TrendSignal.channel_id == ch.id)
                    .order_by(TrendSignal.priority_score.desc(), TrendSignal.retrieved_at.desc())
                    .limit(5)
                    .all()
                )
                trend_refresh_status = "live_refreshed"
            except Exception as exc:
                trend_refresh_status = f"cached_fallback ({type(exc).__name__})"

        yt_svc = MultiChannelYouTubeService(self.settings)
        latest_snap = (
            db.query(ChannelAnalyticsSnapshot)
            .filter(ChannelAnalyticsSnapshot.channel_id == ch.id)
            .order_by(ChannelAnalyticsSnapshot.fetched_at.desc())
            .first()
        )
        stale_snap = True
        if latest_snap and latest_snap.fetched_at:
            f_dt = latest_snap.fetched_at
            if f_dt.tzinfo is None:
                f_dt = f_dt.replace(tzinfo=timezone.utc)
            stale_snap = (now - f_dt) > timedelta(hours=6)

        if allow_net and yt_svc.oauth_wizard.load_channel_credentials(ch) and (not latest_snap or not latest_snap.is_verified_live or stale_snap):
            try:
                latest_snap = yt_svc.fetch_channel_analytics(db, ch)
            except Exception:
                pass

        freq_rec = MultiChannelSeriesManager.recommend_adaptive_frequency(db, ch, latest_snap)
        ret_pct = getattr(latest_snap, "retention_pct", None) if latest_snap else None
        views = getattr(latest_snap, "views", None) if latest_snap else None
        hook_directive = (
            f"Tighten 0-3s opening hook to lift retention from {ret_pct}% toward >=55%."
            if ret_pct is not None and ret_pct < 55.0
            else "Maintain strong 3s curiosity hook, scene variety, and grounded continuity."
        )
        top_trend = (
            {
                "topic": trends[0].topic,
                "suggested_idea": trends[0].suggested_idea,
                "source_name": trends[0].source_name,
                "priority_score": trends[0].priority_score,
            }
            if trends
            else None
        )
        return {
            "trend_refresh_status": trend_refresh_status,
            "trend_signals_count": len(trends),
            "top_trend": top_trend,
            "analytics_connected": bool(latest_snap and latest_snap.is_verified_live),
            "latest_views": views,
            "latest_retention_pct": ret_pct,
            "recommended_weekly_target": freq_rec.get("recommended_weekly_target"),
            "analytics_rationale": freq_rec.get("rationale"),
            "hook_directive": hook_directive,
        }

    def _prepare_publishing_bundle(
        self,
        db: Session,
        ch: ChannelProfile,
        sr: Optional[Any],
        ep: SeriesEpisode,
        ep_dir: Path,
        gate: Dict[str, Any],
        pre_synthesized_turn_wavs: Optional[Dict[str, List[Path]]] = None,
    ) -> Dict[str, Any]:
        """Stage 6: Export EN/TE localization + MLA tracks & stage private-only publish readiness manifest."""
        from publishing.localization_mla import export_episode_localization_and_mla
        from publishing.multi_channel_youtube import MultiChannelYouTubeService

        loc_bundles: Dict[str, Any] = {}
        if sr is not None:
            try:
                langs = json.loads(ch.supported_languages_json or '["en", "te", "hi"]')
                for req_lang in ("en", "te", "hi"):
                    if req_lang not in langs:
                        langs.append(req_lang)
                loc_res = export_episode_localization_and_mla(
                    self.settings,
                    ch,
                    sr,
                    ep,
                    languages=langs or ["en", "te", "hi"],
                    pre_synthesized_turn_wavs=pre_synthesized_turn_wavs,
                )
                loc_bundles = {
                    lg: {
                        "captions_srt_path": info.get("captions_srt_path"),
                        "audio_track_m4a_path": info.get("audio_track_m4a_path"),
                        "duration_s": info.get("duration_s"),
                    }
                    for lg, info in (loc_res.get("bundles") or {}).items()
                }
            except Exception as exc:
                loc_bundles = {"error": f"{type(exc).__name__}: {str(exc)[:180]}"}

        yt_svc = MultiChannelYouTubeService(self.settings)
        cred = yt_svc.channel_credentials_status(ch)
        meta_defaults = json.loads(ch.metadata_defaults_json or "{}")
        playlists = list(meta_defaults.get("playlists") or ["Season 1"])
        dup_exists = (
            db.query(ChannelPublishJob)
            .filter(
                (ChannelPublishJob.episode_id == ep.id)
                | ((ChannelPublishJob.content_hash == ep.pilot_video_sha256) & ChannelPublishJob.content_hash.isnot(None)),
                ChannelPublishJob.status.in_(["UPLOADED_PRIVATE", "PUBLISHED"]),
            )
            .first()
            is not None
        )
        attr_footer = str(gate.get("checks", {}).get("licensing", {}).get("attribution_footer") or "")
        prep_manifest = {
            "channel_id": ch.id,
            "channel_slug": ch.slug,
            "channel_name": ch.name,
            "youtube_channel_ref": ch.youtube_channel_ref,
            "expected_youtube_handle": meta_defaults.get("youtube_handle"),
            "oauth_configured": bool(cred.get("oauth_configured")),
            "episode_id": ep.id,
            "episode_number": ep.episode_number,
            "title": ep.title,
            "playlist_name": playlists[0],
            "tags": list(meta_defaults.get("tags") or []),
            "made_for_kids": bool(ch.made_for_kids_default),
            "contains_synthetic_media": True,
            "privacy_status": "private",
            "auto_publish_enabled": bool(self.settings.auto_publish_enabled),
            "requires_human_approval": True,
            "approval_status": ep.approval_status,
            "quality_overall_passed": bool(gate.get("overall_passed")),
            "commercial_publish_cleared": bool(gate.get("checks", {}).get("licensing", {}).get("commercial_publish_cleared")),
            "duplicate_upload_detected": dup_exists,
            "attribution_footer": attr_footer,
            "video_path": ep.pilot_video_path,
            "video_sha256": ep.pilot_video_sha256,
            "localization_mla": loc_bundles,
            "prepared_at": datetime.now(timezone.utc).isoformat(),
        }
        prep_path = ep_dir / "publish_preparation.json"
        self._atomic_write_json(prep_path, prep_manifest)
        return {"publish_preparation_path": str(prep_path), **prep_manifest}

    def _execute_cycle_locked(
        self,
        db: Session,
        force_channel_slug: Optional[str] = None,
        clip_provider_fn: Optional[Any] = None,
        gpu_runner: Optional[Any] = None,
        refresh_live_signals: bool = True,
    ) -> Dict[str, Any]:
        import hashlib
        from agents.dialogue_screenplay_engine import build_dialogue_screenplay
        from agents.quality_factual_gates import evaluate_channel_quality_gates
        from backend.db_models import SeriesBible
        from engines.pro_video_editor import ProVideoEditor

        st = self._load_state()
        paused_slugs = self._paused_channel_slugs(db)
        resume = st.get("in_flight_episode")
        ep: Optional[SeriesEpisode] = None
        ch: Optional[ChannelProfile] = None

        if resume and resume.get("episode_id"):
            ep = db.get(SeriesEpisode, resume["episode_id"])
            if ep:
                ch = db.get(ChannelProfile, ep.channel_id)
                if ch and ch.slug in paused_slugs:
                    # Park paused channel's in-flight work so it never blocks the active channels
                    paused_map = st.setdefault("paused_in_flight_episodes", {})
                    paused_map[ch.slug] = resume
                    st["in_flight_episode"] = None
                    self._save_state(st)
                    ep = None
                    ch = None
                elif force_channel_slug and ch and ch.slug != force_channel_slug:
                    ep = None
                    ch = None

        if ep is None:
            if force_channel_slug and force_channel_slug in paused_slugs:
                return {
                    "status": "skipped_channel_paused",
                    "channel_slug": force_channel_slug,
                    "reason": f"Channel '{force_channel_slug}' is temporarily paused; existing assets preserved and new GPU jobs disabled.",
                }
            plan = self.plan_next_batch(db)
            candidates = plan["planned_next"]
            # Allow checking already-active cloud GPU jobs when force_channel_slug or retrieval cycle runs
            if force_channel_slug and not any(c["channel_slug"] == force_channel_slug for c in candidates):
                active_for_slug = [
                    k for k in st.get("active_gpu_kernels", [])
                    if k.get("channel_slug") == force_channel_slug
                    and k.get("channel_slug") not in paused_slugs
                    and str(k.get("status", "")).upper() in {"QUEUED", "RUNNING"}
                ]
                if active_for_slug:
                    ch_match = db.query(ChannelProfile).filter(ChannelProfile.slug == force_channel_slug).first()
                    if ch_match:
                        ep_match = (
                            db.query(SeriesEpisode)
                            .filter(
                                SeriesEpisode.channel_id == ch_match.id,
                                SeriesEpisode.episode_number == int(active_for_slug[0]["episode_number"]),
                            )
                            .first()
                        )
                        if ep_match and not ep_match.pilot_video_path:
                            ch = ch_match
                            ep = ep_match
                            resume = {
                                "episode_id": ep.id,
                                "channel_slug": ch.slug,
                                "episode_number": ep.episode_number,
                                "stage": "REMOTE_GPU_SUBMITTED",
                                "scene_jobs": [],
                            }
                            st["in_flight_episode"] = resume
                            self._save_state(st)

            if ep is None:
                if force_channel_slug:
                    candidates = [c for c in candidates if c["channel_slug"] == force_channel_slug]
                if not candidates:
                    # Also check if any active remote kernel completed before picking new work
                    active_gpu = [
                        k for k in st.get("active_gpu_kernels", [])
                        if str(k.get("status", "")).upper() in {"QUEUED", "RUNNING"} and k.get("channel_slug") not in paused_slugs
                    ]
                    if len(active_gpu) >= self.MAX_CONCURRENT_KAGGLE_GPU and (
                        not force_channel_slug or force_channel_slug != "knowledgestream_ai"
                    ):
                        return {
                            "status": "deferred_quota_exhausted",
                            "reason": f"All {self.MAX_CONCURRENT_KAGGLE_GPU} Kaggle free GPU slots occupied.",
                            "plan": plan,
                        }
                    return {"status": "deferred", "reason": "No runnable unblocked episode in free-quota plan.", "plan": plan}
                pick = candidates[0]
                ep = db.get(SeriesEpisode, pick["episode_id"])
                ch = db.get(ChannelProfile, ep.channel_id)
                resume = {
                    "episode_id": ep.id,
                    "channel_slug": ch.slug,
                    "episode_number": ep.episode_number,
                    "stage": "SELECTED",
                    "scene_jobs": [],
                    "started_at": datetime.now(timezone.utc).isoformat(),
                }
                st["in_flight_episode"] = resume
                self._save_state(st)

        assert ep is not None and ch is not None
        policy = CHANNEL_VIDEO_POLICY.get(ch.slug, CHANNEL_VIDEO_POLICY["nexus_cinema"])
        ep_dir = self.settings.storage_dir / "multi_channel" / ch.slug / f"ep_{ep.episode_number:02d}"
        ep_dir.mkdir(parents=True, exist_ok=True)
        sr = db.get(SeriesBible, ep.series_id)

        # Stage 0a: Disk-space preflight check before rendering
        disk_free_gb = round(shutil.disk_usage(self.settings.storage_dir).free / 1e9, 2)
        if disk_free_gb < 1.2:
            return {
                "status": "blocked_low_disk_space",
                "free_gb": disk_free_gb,
                "min_required_gb": 1.2,
                "reason": f"Insufficient disk space ({disk_free_gb} GB free < 1.2 GB safety floor). Free disk space or relocate cache before rendering.",
            }

        # Stage 1a: Trend Research & Analytics Feedback
        feedback = self._gather_trend_and_analytics_feedback(db, ch, refresh_live=refresh_live_signals)
        resume["trend_context"] = feedback.get("top_trend")
        resume["analytics_feedback"] = {
            "analytics_connected": feedback.get("analytics_connected"),
            "recommended_weekly_target": feedback.get("recommended_weekly_target"),
            "hook_directive": feedback.get("hook_directive"),
        }
        resume["stage"] = "TREND_AND_ANALYTICS_READY"
        self._save_state(st)

        # Stage 1b: Generate or retrieve screenplay guided by trend/analytics context & episode continuity
        from agents.intelligent_film_director import check_template_repetition
        from backend.db_models import SeriesEpisode as _SE

        sp = json.loads(ep.screenplay_json or "{}")
        if not sp or len(sp.get("scenes", [])) < 9:
            chars = json.loads((sr.character_registry_json if sr else "[]") or "[]")
            locs = json.loads((sr.locations_json if sr else "[]") or "[]")
            prev_sum = ""
            if ep.episode_number > 1 and sr is not None:
                prev_ep = (
                    db.query(_SE)
                    .filter(_SE.series_id == sr.id, _SE.episode_number == ep.episode_number - 1)
                    .first()
                )
                if prev_ep:
                    prev_sum = f"{prev_ep.title}: {prev_ep.summary}"
            premise_enriched = ep.summary or ""
            if feedback.get("top_trend"):
                premise_enriched += f" Trend context: {feedback['top_trend']['suggested_idea']}"
            premise_enriched += f" Hook guidance: {feedback['hook_directive']}"
            sp = build_dialogue_screenplay(
                channel_slug=ch.slug,
                channel_name=ch.name,
                visual_style=ch.visual_style_default,
                episode_title=ep.title,
                premise=premise_enriched,
                characters=chars,
                locations=locs,
                target_duration_seconds=max(45, int(ep.target_duration_seconds or 45)),
                language=ch.default_language or "en",
                use_live_llm=False,
                seed_root=9100 + ep.episode_number * 20,
                episode_number=ep.episode_number,
                previous_episode_summary=prev_sum,
                series_memory=json.loads((sr.story_bible_json if sr else "{}") or "{}"),
            )
            sp["trend_feedback"] = feedback
            # Pre-GPU audience engagement & cross-episode anti-repetition gate
            prior_sps: List[Dict[str, Any]] = []
            if sr is not None:
                prior_rows = (
                    db.query(_SE)
                    .filter(_SE.series_id == sr.id, _SE.episode_number < ep.episode_number, _SE.screenplay_json.is_not(None))
                    .order_by(_SE.episode_number.desc())
                    .limit(10)
                    .all()
                )
                for pr in prior_rows:
                    try:
                        parsed_pr = json.loads(pr.screenplay_json or "{}")
                        if parsed_pr.get("dialogue_lines"):
                            prior_sps.append(parsed_pr)
                    except Exception:
                        pass
            rep_self = check_template_repetition([sp])
            rep_cross = check_template_repetition([sp] + prior_sps)
            anti_rep_ok = (
                len(rep_self.get("banned_cliches_found", [])) == 0
                and len(rep_cross.get("duplicate_hooks", [])) == 0
                and len(rep_cross.get("cross_episode_overlaps", [])) == 0
            )
            readiness = sp.get("audience_readiness") or {}
            if not anti_rep_ok or not readiness.get("ready_for_gpu", True):
                ep.status = "SCRIPT_BLOCKED"
                db.commit()
                return {
                    "status": "blocked_pre_gpu_story_gate",
                    "channel_slug": ch.slug,
                    "episode_number": ep.episode_number,
                    "blockers": readiness.get("blockers") or [f"Cross-episode repetition detected: {rep_cross}"],
                }
            ep.screenplay_json = json.dumps(sp)
            ep.status = "SCRIPT_READY"
            db.commit()
        resume["stage"] = "SCREENPLAY_READY"
        self._save_state(st)

        # Stage 1c: Creative Intelligence preflight on the NORMAL production path.
        # Generates the channel story-engine plan, runs pre-generation quality gates,
        # persists stage results + shot plan into the screenplay (Stage 3 prompts are
        # enriched from it), and hard-blocks only founder-critical invariants
        # (duration <45s, channel-validator critical defects, broken canon).
        # Non-critical gate findings are persisted and force NEEDS_REVIEW at Stage 5.
        creative_summary = self._run_creative_intelligence_preflight(db, ch, ep, sr, sp)
        resume["creative_intelligence"] = {
            "ready_for_generation": creative_summary.get("ready_for_generation"),
            "blocking_defects": creative_summary.get("blocking_defects"),
            "creative_title": creative_summary.get("creative_title"),
            "creative_duration_seconds": creative_summary.get("creative_duration_seconds"),
            "shot_count": creative_summary.get("shot_count"),
        }
        self._save_state(st)
        if creative_summary.get("blocking_defects"):
            ep.screenplay_json = json.dumps(sp)
            ep.status = "SCRIPT_BLOCKED"
            db.commit()
            return {
                "status": "blocked_creative_preflight",
                "channel_slug": ch.slug,
                "episode_number": ep.episode_number,
                "blocking_defects": creative_summary["blocking_defects"],
                "creative_intelligence": creative_summary,
            }
        ep.screenplay_json = json.dumps(sp)
        db.commit()

        # Stage 2: Create per-scene checkpoint jobs atomically
        scene_jobs_path = ep_dir / "scene_jobs.json"
        if scene_jobs_path.exists():
            scene_jobs = json.loads(scene_jobs_path.read_text(encoding="utf-8"))
        else:
            scene_jobs = [
                {
                    "scene_index": sc["scene_number"],
                    "status": "PENDING",
                    "model_selected": policy["model"],
                    "provider": policy["provider"],
                    "clip_path": None,
                }
                for sc in sp["scenes"]
            ]
            self._atomic_write_json(scene_jobs_path, scene_jobs)
        resume["scene_jobs"] = [j["scene_index"] for j in scene_jobs]
        resume["stage"] = "SCENE_JOBS_CREATED"
        self._save_state(st)

        # Stage 3: Execute / Submit / Poll / Retrieve / Recover scene clips
        if clip_provider_fn is not None:
            clips = clip_provider_fn(ch, ep, sp, scene_jobs, ep_dir)
        elif policy["provider"] == "local_ffmpeg_ui_screenshots":
            clips = self._render_local_knowledgestream_clips(ep, sp, scene_jobs, ep_dir)
        else:
            from engines.kaggle_runner import KaggleRunner
            from workflows.free_notebooks import export_notebook_execution_package

            kr = gpu_runner or KaggleRunner()
            existing_active = next(
                (
                    k for k in st.get("active_gpu_kernels", [])
                    if k.get("channel_slug") == ch.slug
                    and int(k.get("episode_number", 0)) == ep.episode_number
                    and str(k.get("status", "")).upper() in {"QUEUED", "RUNNING"}
                ),
                None,
            )
            default_user = (kr.auth_status().get("username") or "naveen321nrom").strip()
            k_id = existing_active["kernel_id"] if existing_active else f"{default_user}/nexus-{ch.slug.replace('_', '-')}-ep{ep.episode_number:02d}"

            if existing_active:
                cur = kr.get_kernel_status(k_id)
                raw_upper = str(cur.get("raw") or cur.get("status") or "").upper()
                if "COMPLETE" in raw_upper:
                    dl_dir = ep_dir / "kaggle_outputs"
                    dl = kr.download_kernel_output(k_id, dl_dir)
                    st["active_gpu_kernels"] = [k for k in st.get("active_gpu_kernels", []) if k.get("kernel_id") != k_id]
                    mp4s = sorted(dl_dir.rglob("*.mp4"))
                    if not dl.get("downloaded") or len(mp4s) < min(9, len(scene_jobs)):
                        st.setdefault("failed_kernels", []).append({
                            "kernel_id": k_id,
                            "channel_slug": ch.slug,
                            "episode_number": ep.episode_number,
                            "error": f"Output retrieval incomplete (downloaded={dl.get('downloaded')}, clips={len(mp4s)})",
                            "failed_at": datetime.now(timezone.utc).isoformat(),
                        })
                        resume["stage"] = "SCENE_JOBS_CREATED"
                        self._save_state(st)
                        return {
                            "status": "recovered_failed_output_retrieval",
                            "kernel_id": k_id,
                            "clips_found": len(mp4s),
                            "retry_eligible": True,
                        }
                    clips = mp4s[:len(scene_jobs)]
                elif any(err_tok in raw_upper for err_tok in ("ERROR", "CANCEL", "FAIL")):
                    st["active_gpu_kernels"] = [k for k in st.get("active_gpu_kernels", []) if k.get("kernel_id") != k_id]
                    st.setdefault("failed_kernels", []).append({
                        "kernel_id": k_id,
                        "channel_slug": ch.slug,
                        "episode_number": ep.episode_number,
                        "error": raw_upper[:300],
                        "failed_at": datetime.now(timezone.utc).isoformat(),
                    })
                    resume["stage"] = "SCENE_JOBS_CREATED"
                    self._save_state(st)
                    return {
                        "status": "recovered_from_failed_gpu_job",
                        "kernel_id": k_id,
                        "raw_status": raw_upper,
                        "retry_eligible": True,
                    }
                else:
                    return {
                        "status": "deferred_duplicate_gpu",
                        "kernel_id": k_id,
                        "raw_status": raw_upper,
                        "stage": "REMOTE_GPU_SUBMITTED",
                    }
            else:
                active_gpu = [
                    k for k in st.get("active_gpu_kernels", [])
                    if str(k.get("status", "")).upper() in {"QUEUED", "RUNNING"} and k.get("channel_slug") not in paused_slugs
                ]
                if len(active_gpu) >= self.MAX_CONCURRENT_KAGGLE_GPU:
                    return {
                        "status": "deferred_quota_exhausted",
                        "active_count": len(active_gpu),
                        "max_concurrent_gpu": self.MAX_CONCURRENT_KAGGLE_GPU,
                    }
                # Check remote status before first push to prevent duplicate external submissions
                pre_cur = kr.get_kernel_status(k_id)
                pre_raw = str(pre_cur.get("raw") or "").upper()
                if any(tok in pre_raw for tok in ("QUEUED", "RUNNING")):
                    self.register_active_kernel(k_id, ch.slug, ep.episode_number, "RUNNING" if "RUNNING" in pre_raw else "QUEUED")
                    return {"status": "deferred_duplicate_gpu", "kernel_id": k_id, "raw_status": pre_raw, "stage": "REMOTE_GPU_SUBMITTED"}

                from engines.character_consistency import get_channel_visual_bible

                bible = get_channel_visual_bible(ch.slug)
                bible_neg = str(bible.get("negative_additions") or "").strip()
                pkg_dir = ep_dir / "kaggle_package"
                _creative_shots = (sp.get("creative_intelligence") or {}).get("shot_plan") or []
                def _enriched_t2i(sc, _idx):
                    base_p = sc.get("t2i_prompt") or sc.get("keyframe_prompt") or sc.get("visual_prompt", "")
                    if _idx < len(_creative_shots):
                        cp = str((_creative_shots[_idx] or {}).get("visual_prompt") or "").strip()
                        if cp and cp not in base_p:
                            return f"{base_p} | Creative shot direction: {cp}"
                    return base_p

                shots_payload = [
                    {
                        "scene_number": sc["scene_number"],
                        "title": sc.get("title", ""),
                        "status": "PENDING",
                        "primary_character_id": sc.get("primary_character_id", ""),
                        "seed": sc.get("seed", 4200 + ep.episode_number * 100 + int(sc["scene_number"])),
                        "t2i_reference_prompt": _enriched_t2i(sc, _pos),
                        "i2v_motion_prompt": sc.get("i2v_prompt") or sc.get("visual_action") or sc.get("action", ""),
                        "negative_prompt": (
                            f"{sc.get('negative_prompt') or 'split screen, blurry, distorted anatomy, watermark, text artifact'}, {bible_neg}"
                            if bible_neg
                            else (sc.get("negative_prompt") or "split screen, blurry, distorted anatomy, watermark, text artifact")
                        ),
                        "continue_from_prev": bool(sc.get("continue_from_prev", _pos > 0)),
                        "continuity_strength": float(sc.get("continuity_strength", 0.68)),
                    }
                    for _pos, sc in enumerate(sp["scenes"])
                ]
                prompt_bundle = {
                    "run_id": ep.id,
                    "project_id": ep.id,
                    "channel_slug": ch.slug,
                    "title": ep.title,
                    "premise": ep.summary or "",
                    "model_id": policy["model"],
                    "visual_bible": bible,
                    "shots": shots_payload,
                    "scenes": shots_payload,
                }
                pkg_paths = export_notebook_execution_package(
                    package_dir=pkg_dir,
                    run_id=ep.id,
                    prompt_bundle=prompt_bundle,
                    kaggle_username=default_user,
                )
                meta_p = pkg_paths.get("kernel_metadata") or (pkg_dir / "kernel-metadata.json")
                if Path(meta_p).exists():
                    meta_d = json.loads(Path(meta_p).read_text(encoding="utf-8"))
                    meta_d["id"] = k_id
                    meta_d["title"] = k_id.split("/", 1)[1] if "/" in k_id else k_id
                    self._atomic_write_json(Path(meta_p), meta_d)
                push = kr.push_kernel(pkg_dir)
                if not push.get("submitted"):
                    st.setdefault("failed_kernels", []).append({
                        "kernel_id": k_id,
                        "channel_slug": ch.slug,
                        "episode_number": ep.episode_number,
                        "error": str(push.get("blocker") or push.get("status") or "push_blocked")[:300],
                        "failed_at": datetime.now(timezone.utc).isoformat(),
                    })
                    self._save_state(st)
                    return {"status": "deferred_gpu_submission_blocked", "kernel_id": k_id, "details": push}

                submitted_id = str(push.get("kernel_id") or k_id)
                self.register_active_kernel(submitted_id, ch.slug, ep.episode_number, "QUEUED")
                st = self._load_state()
                resume["stage"] = "REMOTE_GPU_SUBMITTED"
                st["in_flight_episode"] = resume
                self._save_state(st)
                return {
                    "status": "remote_gpu_submitted",
                    "kernel_id": submitted_id,
                    "channel_slug": ch.slug,
                    "episode_number": ep.episode_number,
                    "scene_jobs_path": str(scene_jobs_path),
                    "model_selected": policy["model"],
                }

        for sj, cp in zip(scene_jobs, clips):
            sj["status"] = "CLIP_READY"
            sj["clip_path"] = str(cp)
        self._atomic_write_json(scene_jobs_path, scene_jobs)
        resume["stage"] = "CLIPS_READY"
        self._save_state(st)

        # Stage 4: Compose final >=45s video via Realism Composer + thumbnails + contact sheet
        from agents.realism_inspector import RealismInspector
        from engines.captions_and_render import build_scene_contact_sheet
        from engines.realism_composer import compose_upgraded_realistic_episode

        accent = (json.loads(ch.branding_json or "{}").get("accent_color")) or "#38BDF8"
        comp = compose_upgraded_realistic_episode(
            channel_slug=ch.slug,
            channel_name=ch.name,
            episode_title=ep.title,
            scene_clips=clips,
            dialogue_lines=sp["dialogue_lines"],
            music_mood=ch.music_style_default or "uplifting_minimal_tech",
            accent_hex=accent,
            out_dir=ep_dir,
            language=ch.default_language or "en",
            width=1080,
            height=1920,
        )
        master_path = Path(comp["master_video_path"])
        try:
            build_scene_contact_sheet([Path(cp) for cp in clips[:9]], ep_dir / "pilot_contact_sheet.png")
        except Exception:
            pass
        resume["stage"] = "COMPOSED"
        self._save_state(st)

        # Stage 5: 12-Dim Realism Inspection + Quality & commercial licensing gates -> Human Review queue
        voices_used = sorted({str(dl.get("voice_id") or "host_male") for dl in sp.get("dialogue_lines", [])})
        models_used = ["hexgrad/Kokoro-82M"] if any("kokoro" in b for b in comp.get("voice_backends_used", [])) else []
        if policy["provider"] != "local_ffmpeg_ui_screenshots":
            models_used.append(policy["model"])
        realism_rep = RealismInspector.inspect_episode_realism(
            channel_slug=ch.slug,
            episode_dir=ep_dir,
            master_video_path=master_path,
            screenplay=sp,
            models_used=models_used,
            voice_ids_used=voices_used,
            native_generation_resolution="1080x1920" if policy["provider"] == "local_ffmpeg_ui_screenshots" else "480x832",
            lipsync_report=comp.get("lipsync_report"),
        )
        self._atomic_write_json(ep_dir / "realism_report.json", realism_rep)

        cc_detail = realism_rep.get("character_consistency") or {}
        id_audit_for_gate = cc_detail if cc_detail.get("checked") else None
        cont_audit_for_gate = realism_rep.get("scene_continuity_audit")
        gate_sources = sp.get("sources") or (
            ["NEXUS verified telemetry / local repository execution"] if ch.slug in {"knowledgestream_ai", "origins_uncovered", "beyond_reality"} else []
        )
        gate = evaluate_channel_quality_gates(
            channel_slug=ch.slug,
            made_for_kids=ch.made_for_kids_default,
            screenplay=sp,
            models_used=models_used,
            voice_ids_used=voices_used,
            actual_duration_seconds=comp["duration_seconds"],
            sources_provided=gate_sources,
            execution_providers_used=[policy["provider"] if policy["provider"] != "local_ffmpeg_ui_screenshots" else "procedural_local_ffmpeg"],
            scene_clip_paths=[str(cp) for cp in clips],
            identity_audit=id_audit_for_gate,
            lipsync_report=comp.get("lipsync_report"),
            continuity_audit=cont_audit_for_gate,
        )
        gate["models_used"] = models_used
        gate["voice_ids_used"] = voices_used
        gate["realism_overall_score"] = realism_rep.get("overall_realism_score")
        gate["realism_check_statuses"] = realism_rep.get("check_statuses")
        gate["scene_continuity_audit"] = cont_audit_for_gate
        _creative_pre = sp.get("creative_intelligence") or {}
        gate["creative_intelligence_preflight"] = {
            "ready_for_generation": _creative_pre.get("ready_for_generation"),
            "blocking_defects": _creative_pre.get("blocking_defects"),
            "creative_title": _creative_pre.get("creative_title"),
            "creative_duration_seconds": _creative_pre.get("creative_duration_seconds"),
            "pre_gates_all_passed": ((_creative_pre.get("pre_gates") or {}).get("all_passed")),
        }
        ep.pilot_video_path = str(master_path)
        ep.pilot_video_sha256 = comp["master_sha256"]
        ep.thumbnail_paths_json = json.dumps(comp["thumbnails"]["alternatives"])
        ep.quality_report_json = json.dumps(gate)
        _creative_blocking = bool(_creative_pre.get("blocking_defects"))
        ep.status = "PILOT_READY" if (gate["overall_passed"] and not _creative_blocking) else "NEEDS_REVIEW"
        ep.approval_status = "pending_review"
        db.commit()

        # Stage 6: Publishing preparation (EN/TE MLA export + private-only staging manifest)
        primary_lang = ch.default_language or "en"
        pre_wavs = {primary_lang: [ep_dir / f"upgraded_line_{i + 1:02d}.wav" for i in range(len(sp.get("dialogue_lines", [])))]}
        prep_info = self._prepare_publishing_bundle(db, ch, sr, ep, ep_dir, gate, pre_synthesized_turn_wavs=pre_wavs)

        st["in_flight_episode"] = None
        st.setdefault("completed_episodes", {})[ep.id] = {
            "channel_slug": ch.slug,
            "episode_number": ep.episode_number,
            "pilot_video_path": ep.pilot_video_path,
            "duration_s": comp["duration_seconds"],
            "overall_passed": gate["overall_passed"],
            "realism_overall_score": realism_rep.get("overall_realism_score"),
            "publish_preparation_path": prep_info["publish_preparation_path"],
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }
        self._save_state(st)
        return {
            "status": "completed_for_human_review",
            "channel_slug": ch.slug,
            "episode_id": ep.id,
            "episode_number": ep.episode_number,
            "episode_status": ep.status,
            "approval_status": ep.approval_status,
            "pilot_video_path": ep.pilot_video_path,
            "duration_seconds": comp["duration_seconds"],
            "overall_passed": gate["overall_passed"],
            "realism_overall_score": realism_rep.get("overall_realism_score"),
            "commercial_publish_cleared": gate["checks"]["licensing"]["commercial_publish_cleared"],
            "thumbnail_overflow_validated": comp["thumbnails"].get("text_overflow_validated", True),
            "scene_jobs_path": str(scene_jobs_path),
            "pipeline_stages": [
                "trend_research",
                "analytics_feedback",
                "episode_generation",
                "editing",
                "quality_checks",
                "publishing_preparation",
            ],
            "trend_context": feedback,
            "publishing_preparation": prep_info,
        }

    def execute_creative_intelligence_cycle(
        self,
        db: Session,
        channel_slug: str,
        episode_number: int,
        gpu_runner: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """Execute the new 18-stage Creative Intelligence Pipeline for a specific episode."""
        if not self._EXECUTION_LOCK.acquire(blocking=False):
            return {
                "status": "skipped_concurrent_execution",
                "reason": "Another multi-channel scheduler execution thread is already running.",
            }
        proc_lock = self._acquire_process_lock()
        if proc_lock is None:
            self._EXECUTION_LOCK.release()
            return {
                "status": "skipped_concurrent_execution",
                "reason": "Another OS process holds the multi-channel scheduler lock.",
            }
        try:
            return self._execute_creative_intelligence_cycle_locked(
                db=db,
                channel_slug=channel_slug,
                episode_number=episode_number,
                gpu_runner=gpu_runner,
            )
        finally:
            self._release_process_lock(proc_lock)
            self._EXECUTION_LOCK.release()

    def _execute_creative_intelligence_cycle_locked(
        self,
        db: Session,
        channel_slug: str,
        episode_number: int,
        gpu_runner: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """Execute the 18-stage Creative Intelligence Pipeline."""
        from agents.cinema_story_engine import generate_cinema_episode
        from agents.wildheart_story_engine import generate_wildheart_episode
        from agents.knowledge_stream_engine import generate_ks_episode
        from agents.origins_story_engine import generate_origins_episode
        from backend.db_models import ChannelProfile, SeriesEpisode, SeriesBible
        from engines.kaggle_runner import KaggleRunner
        from engines.realism_composer import compose_upgraded_realistic_episode
        from agents.realism_inspector import RealismInspector, run_all_pre_generation_gates, run_all_post_generation_gates
        from agents.quality_factual_gates import evaluate_channel_quality_gates
        from engines.captions_and_render import build_scene_contact_sheet
        from publishing.localization_mla import export_episode_localization_and_mla
        from publishing.multi_channel_youtube import MultiChannelYouTubeService

        # Get channel and episode
        ch = db.query(ChannelProfile).filter(ChannelProfile.slug == channel_slug).first()
        if not ch:
            return {"status": "error", "reason": f"Channel {channel_slug} not found"}

        ep = (
            db.query(SeriesEpisode)
            .filter(SeriesEpisode.channel_id == ch.id, SeriesEpisode.episode_number == episode_number)
            .first()
        )
        if not ep:
            return {"status": "error", "reason": f"Episode {episode_number} not found for channel {channel_slug}"}

        sr = db.get(SeriesBible, ep.series_id) if ep.series_id else None

        ep_dir = self.settings.storage_dir / "multi_channel" / ch.slug / f"ep_{ep.episode_number:02d}"
        ep_dir.mkdir(parents=True, exist_ok=True)

        # Stage 0: Disk space check
        disk_free_gb = round(shutil.disk_usage(self.settings.storage_dir).free / 1e9, 2)
        if disk_free_gb < 1.2:
            return {"status": "blocked_low_disk_space", "free_gb": disk_free_gb}

        # Initialize pipeline
        pipeline = CreativeIntelligencePipeline(self.settings, channel_slug)
        series_bible = json.loads((sr.story_bible_json if sr else "{}") or "{}")

        # Get previous episode for continuity
        previous_episode = None
        if ep.episode_number > 1 and sr:
            prev_ep = (
                db.query(SeriesEpisode)
                .filter(SeriesEpisode.series_id == sr.id, SeriesEpisode.episode_number == ep.episode_number - 1)
                .first()
            )
            if prev_ep and prev_ep.screenplay_json:
                previous_episode = json.loads(prev_ep.screenplay_json)

        # Run pre-generation gates
        episode_plan = self._generate_episode_plan_for_channel(ch, ep, sr, series_bible, previous_episode)
        pre_gates = run_all_pre_generation_gates(episode_plan, channel_slug)
        if not pre_gates["ready_for_generation"]:
            ep.status = "SCRIPT_BLOCKED"
            ep.quality_report_json = json.dumps(pre_gates)
            db.commit()
            return {"status": "blocked_pre_generation_gates", "gates": pre_gates}

        # Execute 18-stage pipeline
        pipeline_result = pipeline.run_full_pipeline(
            episode_number=episode_number,
            series_bible=series_bible,
            previous_episode=previous_episode,
            db=db,
            gpu_runner=gpu_runner,
        )

        # Store pipeline result
        pipeline_dir = ep_dir / "pipeline_output"
        pipeline_dir.mkdir(parents=True, exist_ok=True)
        (pipeline_dir / "pipeline_result.json").write_text(json.dumps(pipeline_result, indent=2))

        # Get generated clips from pipeline
        clips = pipeline_result.get("clips", [])
        if not clips:
            return {"status": "error", "reason": "No clips generated by pipeline"}

        # Compose final video
        accent = (json.loads(ch.branding_json or "{}").get("accent_color")) or "#38BDF8"
        sp = pipeline_result.get("screenplay", {})
        comp = compose_upgraded_realistic_episode(
            channel_slug=ch.slug,
            channel_name=ch.name,
            episode_title=ep.title,
            scene_clips=clips,
            dialogue_lines=sp.get("dialogue_lines", []),
            music_mood=ch.music_style_default or "uplifting_minimal_tech",
            accent_hex=accent,
            out_dir=ep_dir,
            language=ch.default_language or "en",
            width=1080,
            height=1920,
        )
        master_path = Path(comp["master_video_path"])

        # Build contact sheet
        try:
            build_scene_contact_sheet([Path(cp) for cp in clips[:9]], ep_dir / "pilot_contact_sheet.png")
        except Exception:
            pass

        # Run post-generation gates
        post_gates = run_all_post_generation_gates(
            master_video_path=master_path,
            episode_dir=ep_dir,
            screenplay=sp,
            shot_plan=episode_plan.get("shot_plan", []),
            lipsync_report=comp.get("lipsync_report", {}),
            audio_path=ep_dir / "dialogue_full.wav",
            characters=episode_plan.get("characters", {}),
            channel_slug=channel_slug,
        )

        # Run original realism inspection
        voices_used = sorted({str(dl.get("voice_id") or "host_male") for dl in sp.get("dialogue_lines", [])})
        models_used = ["hexgrad/Kokoro-82M"] if any("kokoro" in b for b in comp.get("voice_backends_used", [])) else []
        policy = CHANNEL_VIDEO_POLICY.get(ch.slug, CHANNEL_VIDEO_POLICY["nexus_cinema"])
        if policy["provider"] != "local_ffmpeg_ui_screenshots":
            models_used.append(policy["model"])

        realism_rep = RealismInspector.inspect_episode_realism(
            channel_slug=ch.slug,
            episode_dir=ep_dir,
            master_video_path=master_path,
            screenplay=sp,
            models_used=models_used,
            voice_ids_used=voices_used,
            native_generation_resolution="1080x1920" if policy["provider"] == "local_ffmpeg_ui_screenshots" else "480x832",
            lipsync_report=comp.get("lipsync_report"),
        )
        self._atomic_write_json(ep_dir / "realism_report.json", realism_rep)

        # Combine gates
        cc_detail = realism_rep.get("character_consistency") or {}
        id_audit_for_gate = cc_detail if cc_detail.get("checked") else None
        cont_audit_for_gate = realism_rep.get("scene_continuity_audit")
        gate_sources = sp.get("sources") or (
            ["NEXUS verified telemetry / local repository execution"] if ch.slug in {"knowledgestream_ai", "origins_uncovered", "beyond_reality"} else []
        )
        gate = evaluate_channel_quality_gates(
            channel_slug=ch.slug,
            made_for_kids=ch.made_for_kids_default,
            screenplay=sp,
            models_used=models_used,
            voice_ids_used=voices_used,
            actual_duration_seconds=comp["duration_seconds"],
            sources_provided=gate_sources,
            execution_providers_used=[policy["provider"] if policy["provider"] != "local_ffmpeg_ui_screenshots" else "procedural_local_ffmpeg"],
            scene_clip_paths=[str(cp) for cp in clips],
            identity_audit=id_audit_for_gate,
            lipsync_report=comp.get("lipsync_report"),
            continuity_audit=cont_audit_for_gate,
        )
        gate["models_used"] = models_used
        gate["voice_ids_used"] = voices_used
        gate["realism_overall_score"] = realism_rep.get("overall_realism_score")
        gate["realism_check_statuses"] = realism_rep.get("check_statuses")
        gate["scene_continuity_audit"] = cont_audit_for_gate
        gate["pre_generation_gates"] = pre_gates
        gate["post_generation_gates"] = post_gates

        # Update episode
        ep.pilot_video_path = str(master_path)
        ep.pilot_video_sha256 = comp["master_sha256"]
        ep.thumbnail_paths_json = json.dumps(comp["thumbnails"]["alternatives"])
        ep.quality_report_json = json.dumps(gate)
        ep.status = "PILOT_READY" if (gate["overall_passed"] and post_gates["ready_for_publish"]) else "NEEDS_REVIEW"
        ep.approval_status = "pending_review"
        db.commit()

        # Publishing preparation
        primary_lang = ch.default_language or "en"
        pre_wavs = {primary_lang: [ep_dir / f"upgraded_line_{i + 1:02d}.wav" for i in range(len(sp.get("dialogue_lines", [])))]}
        prep_info = self._prepare_publishing_bundle(db, ch, sr, ep, ep_dir, gate, pre_synthesized_turn_wavs=pre_wavs)

        return {
            "status": "completed_for_human_review",
            "channel_slug": ch.slug,
            "episode_id": ep.id,
            "episode_number": ep.episode_number,
            "episode_status": ep.status,
            "approval_status": ep.approval_status,
            "pilot_video_path": ep.pilot_video_path,
            "duration_seconds": comp["duration_seconds"],
            "overall_passed": gate["overall_passed"],
            "realism_overall_score": realism_rep.get("overall_realism_score"),
            "commercial_publish_cleared": gate["checks"]["licensing"]["commercial_publish_cleared"],
            "pre_gates_passed": pre_gates["all_passed"],
            "post_gates_passed": post_gates["all_passed"],
            "pipeline_stages": [s.value for s in PipelineStage],
            "publishing_preparation": prep_info,
        }

    def _run_creative_intelligence_preflight(
        self,
        db: Session,
        ch: ChannelProfile,
        ep: SeriesEpisode,
        sr: Optional[SeriesBible],
        sp: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Stage 1c helper: run Creative Intelligence story engine + pre-generation gates.

        Persists results to ep_dir/pipeline_output/creative_preflight.json and attaches
        the full creative shot plan to the screenplay dict (sp["creative_intelligence"])
        so Stage 3 Kaggle prompts are enriched from the creative pipeline on the
        NORMAL production path (not only via execute_creative_intelligence_cycle).

        Blocking invariants (founder-critical): duration <45s, channel-validator
        critical defects, broken WildHeart canon. Other gate findings are recorded
        and surfaced at approval (Stage 5) without stopping generation.
        """
        from agents.realism_inspector import run_all_pre_generation_gates

        summary: Dict[str, Any] = {
            "executed_on_normal_path": True,
            "executed_at": datetime.now(timezone.utc).isoformat(),
            "channel_slug": ch.slug,
            "episode_number": ep.episode_number,
            "blocking_defects": [],
        }
        try:
            series_bible = json.loads((sr.story_bible_json if sr else "{}") or "{}")
        except Exception:
            series_bible = {}
        previous_episode: Optional[Dict[str, Any]] = None
        if ep.episode_number > 1 and sr is not None:
            try:
                from backend.db_models import SeriesEpisode as _SE2

                prev_ep = (
                    db.query(_SE2)
                    .filter(_SE2.series_id == sr.id, _SE2.episode_number == ep.episode_number - 1)
                    .first()
                )
                if prev_ep and prev_ep.screenplay_json:
                    previous_episode = json.loads(prev_ep.screenplay_json)
            except Exception:
                previous_episode = None

        # Typed plan (for channel validators + canon checks)
        typed_plan = None
        validator_defects: List[Dict[str, Any]] = []
        try:
            if ch.slug == "nexus_cinema":
                from agents.cinema_story_engine import CinemaShotValidator, generate_cinema_episode

                typed_plan = generate_cinema_episode(self.settings, ep.episode_number, series_bible, previous_episode)
                validator_defects = CinemaShotValidator.validate_shot_plan(typed_plan.shots)["defects"]
                summary["creative_title"] = typed_plan.title
                for _cid, _ch_obj in (typed_plan.characters or {}).items():
                    _sp_str = str(getattr(_ch_obj, "species", "") or "").lower()
                    _app_str = str(getattr(_ch_obj, "appearance", "") or "").lower()
                    if not _sp_str or _sp_str == "human" or any(h in _app_str for h in ("indian male", "indian female", "human actor", "human face")):
                        summary["blocking_defects"].append({"type": "nexus_cinema_non_animal_character", "character": _cid, "severity": "critical"})
            elif ch.slug == "wildheart_stories":
                from agents.wildheart_story_engine import WildHeartShotValidator, generate_wildheart_episode

                typed_plan = generate_wildheart_episode(self.settings, ep.episode_number, series_bible, previous_episode)
                validator_defects = WildHeartShotValidator.validate_shot_plan(typed_plan.shots)["defects"]
                summary["creative_title"] = typed_plan.title
                # Canon invariant: Tiki must be the cinnamon-red squirrel; Leo the golden cub.
                tiki = (typed_plan.characters or {}).get("tiki")
                leo = (typed_plan.characters or {}).get("leo")
                if not tiki or "squirrel" not in str(tiki.species).lower() or "emerald" not in str(tiki.distinguishing_marks).lower():
                    summary["blocking_defects"].append({"type": "wildheart_canon_tiki", "severity": "critical"})
                if not leo or "lion" not in str(leo.species).lower():
                    summary["blocking_defects"].append({"type": "wildheart_canon_leo", "severity": "critical"})
            elif ch.slug == "knowledgestream_ai":
                from agents.knowledge_stream_engine import KSProfessionalValidator, generate_ks_episode

                typed_plan = generate_ks_episode(self.settings, ep.episode_number, series_bible, previous_episode)
                validator_defects = KSProfessionalValidator.validate_episode(typed_plan)["defects"]
                summary["creative_title"] = typed_plan.title
            elif ch.slug == "origins_uncovered":
                from agents.origins_story_engine import OriginsShotValidator, generate_origins_episode

                typed_plan = generate_origins_episode(self.settings, ep.episode_number, series_bible, previous_episode)
                validator_defects = OriginsShotValidator.validate_shot_plan(typed_plan.shots)["defects"]
                summary["creative_title"] = typed_plan.title
            else:
                summary["skipped_reason"] = f"No creative story engine for channel {ch.slug}"
        except Exception as exc:
            summary["error"] = f"{type(exc).__name__}: {str(exc)[:300]}"
            summary["blocking_defects"].append({"type": "creative_engine_error", "severity": "critical", "detail": summary["error"]})

        if typed_plan is not None:
            total_dur = round(float(sum(s.duration_seconds for s in typed_plan.shots)), 2)
            summary["creative_duration_seconds"] = total_dur
            summary["shot_count"] = len(typed_plan.shots)
            summary["shot_types"] = [str(s.shot_type) for s in typed_plan.shots]
            summary["validator_defects"] = validator_defects
            if total_dur < 45:
                summary["blocking_defects"].append(
                    {"type": "duration_below_45s", "severity": "critical", "found": total_dur, "required": 45}
                )
            for d in validator_defects:
                if d.get("severity") == "critical":
                    summary["blocking_defects"].append({**d, "source": "channel_validator"})

            # Dict plan for the shared pre-generation gates.
            # Overlay REAL screenplay dialogue (normal path Stage 1b output) so the
            # screenplay gate evaluates actual lines, not converter placeholders.
            dict_plan = self._generate_episode_plan_for_channel(ch, ep, sr, series_bible, previous_episode)
            if sp.get("dialogue_lines"):
                dict_plan.setdefault("screenplay", {})["dialogue_lines"] = sp["dialogue_lines"]
            try:
                pre_gates = run_all_pre_generation_gates(dict_plan, ch.slug)
            except Exception as exc:
                pre_gates = {"all_passed": False, "ready_for_generation": False, "gates": [],
                             "critical_defects_count": 0, "error": f"{type(exc).__name__}: {str(exc)[:200]}"}
            summary["pre_gates"] = pre_gates
            summary["ready_for_generation"] = bool(pre_gates.get("ready_for_generation")) and not summary["blocking_defects"]
            # Attach full creative payload to screenplay for Stage 3 enrichment + provenance
            sp["creative_intelligence"] = {
                **summary,
                "logline": getattr(typed_plan, "logline", ""),
                "hook": getattr(typed_plan, "hook", {}),
                "cliffhanger": getattr(typed_plan, "cliffhanger", ""),
                "shot_plan": dict_plan.get("shot_plan", []),
            }
        else:
            summary.setdefault("ready_for_generation", False)
            sp["creative_intelligence"] = summary

        # Persist stage result artifact (survives restarts; inspectable by founder/dashboard)
        try:
            ep_dir = self.settings.storage_dir / "multi_channel" / ch.slug / f"ep_{ep.episode_number:02d}"
            out_dir = ep_dir / "pipeline_output"
            out_dir.mkdir(parents=True, exist_ok=True)
            self._atomic_write_json(out_dir / "creative_preflight.json", sp.get("creative_intelligence", summary))
        except Exception:
            pass
        return summary

    def _generate_episode_plan_for_channel(
        self,
        ch: ChannelProfile,
        ep: SeriesEpisode,
        sr: Optional[SeriesBible],
        series_bible: Dict[str, Any],
        previous_episode: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Generate episode plan using channel-specific story engine."""
        from agents.cinema_story_engine import generate_cinema_episode
        from agents.wildheart_story_engine import generate_wildheart_episode
        from agents.knowledge_stream_engine import generate_ks_episode
        from agents.origins_story_engine import generate_origins_episode

        if ch.slug == "nexus_cinema":
            plan = generate_cinema_episode(self.settings, ep.episode_number, series_bible, previous_episode)
        elif ch.slug == "wildheart_stories":
            plan = generate_wildheart_episode(self.settings, ep.episode_number, series_bible, previous_episode)
        elif ch.slug == "knowledgestream_ai":
            plan = generate_ks_episode(self.settings, ep.episode_number, series_bible, previous_episode)
        elif ch.slug == "origins_uncovered":
            plan = generate_origins_episode(self.settings, ep.episode_number, series_bible, previous_episode)
        else:
            # Fallback to basic plan
            return {
                "concept": {"logline": ep.summary, "theme": "default", "emotional_beats": [], "target_duration": 45, "hook": {}, "cliffhanger": ""},
                "hook": {},
                "screenplay": json.loads(ep.screenplay_json or "{}"),
                "characters": {},
                "storyboard": [],
                "shot_plan": [],
            }

        # Convert to dict (lossless enough for pre-generation gates: keep channel fields)
        _beats = getattr(plan, "emotional_beats", None) or getattr(plan, "educational_objectives", None) or []
        if not _beats:
            _seen: List[str] = []
            for _s in plan.shots:
                for _v in (getattr(_s, "emotional_expressions", {}) or {}).values():
                    if _v and _v not in _seen:
                        _seen.append(str(_v))
            _beats = _seen
        _characters = {
            cid: {
                "name": c.name,
                "appearance": c.appearance,
                "personality": c.personality,
                "voice_id": c.voice_id,
                "arc_stage": getattr(c, "arc_stage", getattr(plan, "arc_stage", "")),
                "distinguishing_marks": getattr(c, "distinguishing_marks", "") or getattr(c, "outfit", "") or str((getattr(c, "visual_consistency", {}) or {}).get("label", "")),
            }
            for cid, c in plan.characters.items()
        }
        return {
            "concept": {
                "logline": plan.logline,
                "theme": plan.theme,
                "emotional_beats": _beats,
                "target_duration": plan.total_duration,
                "hook": plan.hook,
                "cliffhanger": plan.cliffhanger,
                # Channel-specific gate fields (read by realism_inspector pre-gates)
                "character_arc": getattr(plan, "arc_stage", ""),
                "learning_objectives": getattr(plan, "educational_objectives", []),
                "key_takeaways": getattr(plan, "key_takeaways", None) or getattr(plan, "educational_takeaways", []),
                "historical_period": getattr(plan, "historical_period", ""),
                "key_question": getattr(plan, "key_question", ""),
                "primary_sources": getattr(plan, "primary_sources", []),
                "animal_protagonist": (
                    "Tiki the cinnamon-red squirrel & Leo the golden lion cub"
                    if ch.slug == "wildheart_stories"
                    else ""
                ),
                "educational_moment": getattr(plan, "educational_moment", ""),
            },
            "hook": plan.hook,
            "screenplay": {
                "cliffhanger": plan.cliffhanger,
                "dialogue_lines": [
                    {
                        "scene_number": s.scene_number,
                        "shot_number": s.shot_number,
                        "speaker": s.dialogue_speaker,
                        "text": "",  # filled from real screenplay dialogue in preflight
                        "emotion": s.emotional_expressions.get(s.dialogue_speaker, "neutral") if s.dialogue_speaker else "neutral",
                        "voice_id": plan.characters.get(s.dialogue_speaker, {}).voice_id if s.dialogue_speaker else "narrator_warm",
                    }
                    for s in plan.shots if s.dialogue_speaker
                ],
            },
            "characters": _characters,
            "storyboard": [{"scene_number": s.scene_number, "shot_number": s.shot_number, "shot_type": s.shot_type, "camera_angle": s.camera_angle, "camera_movement": s.camera_movement, "character_actions": s.character_actions} for s in plan.shots],
            "shot_plan": self._attach_shot_physics_directions(ch.slug, plan.shots),
        }

    @staticmethod
    def _attach_shot_physics_directions(channel_slug: str, shots: List[Any]) -> List[Dict[str, Any]]:
        from engines.cinematic_physics_director import (
            classify_techniques_by_execution_layer,
            select_rendering_backend,
            select_shot_cinematic_techniques,
        )
        from engines.hardware_profiler import profile_hardware

        hw = profile_hardware()
        out: List[Dict[str, Any]] = []
        for s in shots:
            actions_txt = " ".join(str(v) for v in (s.character_actions or {}).values())
            tech = select_shot_cinematic_techniques(
                channel_slug=channel_slug,
                scene_context=str(getattr(s, "visual_prompt", "") or ""),
                subject_movement=actions_txt,
                environment=str(getattr(s, "environment", "") or ""),
                camera_distance=str(getattr(s, "shot_type", "medium") or "medium"),
                narrative_requirements=str(getattr(s, "lighting", "") or ""),
            )
            backend = select_rendering_backend(
                channel_slug=channel_slug,
                shot_requirements={"needs_3d_physics": channel_slug == "knowledgestream_ai"},
                hardware_profile=hw,
            )
            layers = classify_techniques_by_execution_layer(tech["selected_techniques"], backend["rendering_backend"])
            out.append({
                "scene_number": s.scene_number,
                "shot_number": s.shot_number,
                "shot_type": s.shot_type,
                "camera_angle": s.camera_angle,
                "camera_movement": s.camera_movement,
                "character_positions": s.character_positions,
                "character_actions": s.character_actions,
                "environment": s.environment,
                "lighting": s.lighting,
                "visual_prompt": s.visual_prompt,
                "negative_prompt": s.negative_prompt,
                "duration_seconds": s.duration_seconds,
                "selected_techniques": tech["selected_techniques"],
                "rendering_backend": backend["rendering_backend"],
                "execution_layers": layers["layers"],
            })
        return out

    def _render_local_knowledgestream_clips(
        self,
        ep: SeriesEpisode,
        sp: Dict[str, Any],
        scene_jobs: List[Dict[str, Any]],
        ep_dir: Path,
    ) -> List[Path]:
        import subprocess
        from engines.realism_composer import generate_knowledgestream_ui_card_plate

        clips_dir = ep_dir / "clips"
        clips_dir.mkdir(parents=True, exist_ok=True)
        ui_dir = self.settings.storage_dir / "upgrade_evidence" / "ui_captures"
        cands: List[Path] = sorted(ui_dir.glob("ui_*.png")) if ui_dir.exists() else []
        if not cands:
            ep1_clips_dir = self.settings.storage_dir / "multi_channel" / "knowledgestream_ai" / "ep_01" / "clips"
            cands = sorted(ep1_clips_dir.glob("ks_clip_*.png")) if ep1_clips_dir.exists() else []
        for bp in (
            self.settings.storage_dir.parent / "assets" / "branding" / "knowledgestream_ai_banner.png",
            self.settings.storage_dir.parent / "assets" / "branding" / "knowledgestream_ai_logo.png",
        ):
            if bp.exists() and bp not in cands:
                cands.append(bp)

        d_lines = sp.get("dialogue_lines") or []
        out_clips: List[Path] = []
        for idx, sj in enumerate(scene_jobs):
            out_mp4 = clips_dir / f"auto_clip_{sj['scene_index']:02d}.mp4"
            if sj.get("status") == "CLIP_READY" and out_mp4.exists() and out_mp4.stat().st_size > 10000:
                out_clips.append(out_mp4)
                continue
            sc = sp["scenes"][idx]
            dl = d_lines[idx] if idx < len(d_lines) else {}
            frame_png = out_mp4.with_suffix(".png")
            ui_tag = str(sc.get("ui_asset_tag") or f"ep{ep.episode_number:02d}_scene_{idx + 1:02d}")
            maturity = str(sc.get("feature_maturity") or "verified_live")
            shot_p = cands[idx % len(cands)] if cands else None
            bullets = [
                f"Episode {ep.episode_number}: {ep.title}",
                str(dl.get("text") or sc.get("narration_text") or ""),
                f"Shot: {sc.get('shot_type', 'medium_3q')} | Speaker: {sc.get('speaker', 'Aria Rao')}",
                f"Status: {'Verified Live Module' if maturity == 'verified_live' else 'Development / Roadmap Scope'}",
            ]
            generate_knowledgestream_ui_card_plate(
                ui_tag=ui_tag,
                title=f"Ep {ep.episode_number}: {sc.get('title', ep.title)}",
                body_lines=[b for b in bullets if b.strip()],
                out_png=frame_png,
                screenshot_path=shot_p,
                feature_maturity=maturity,
            )
            zoom_dir = "in" if idx % 2 == 0 else "out"
            z_expr = "min(zoom+0.0005,1.06)" if zoom_dir == "in" else "if(eq(on,1),1.06,max(1.00,zoom-0.0005))"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loop", "1", "-i", str(frame_png),
                    "-vf", f"scale=1080:1920,zoompan=z='{z_expr}':d=126:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=24,format=yuv420p",
                    "-t", "5.25", "-c:v", "libx264", "-preset", "fast", "-crf", "19",
                    str(out_mp4),
                ],
                capture_output=True, check=True, timeout=90,
            )
            out_clips.append(out_mp4)
        return out_clips


class MultiChannelPeriodicRunner:
    """In-process async background loop executing quota-aware scheduler cycles while FastAPI runs."""

    def __init__(self, settings: Settings, enabled: bool = False, interval_seconds: int = 300) -> None:
        self.settings = settings
        self.enabled = enabled
        self.interval_seconds = max(1, int(interval_seconds))
        self.ticks_executed = 0
        self.last_tick_at: Optional[str] = None
        self.last_result: Optional[Dict[str, Any]] = None
        self.last_error: Optional[str] = None
        self._task: Optional[asyncio.Task[None]] = None
        self._stop_event: Optional[asyncio.Event] = None

    def status(self) -> Dict[str, Any]:
        return {
            "enabled": self.enabled,
            "running": bool(self._task and not self._task.done()),
            "interval_seconds": self.interval_seconds,
            "ticks_executed": self.ticks_executed,
            "last_tick_at": self.last_tick_at,
            "last_result": self.last_result,
            "last_error": self.last_error,
            "execution_mode": "in_process_while_backend_running",
            "requires_os_service_for_24_7_reboot_survival": True,
        }

    def run_once_with_db(self, db_manager: Any, force_channel_slug: Optional[str] = None) -> Dict[str, Any]:
        sched = MultiChannelProductionScheduler(self.settings)
        with db_manager.session() as db:
            res = sched.execute_cycle(db, force_channel_slug=force_channel_slug)
        self.ticks_executed += 1
        self.last_tick_at = datetime.now(timezone.utc).isoformat()
        self.last_result = res
        return res

    async def start(self, db_manager: Any) -> None:
        if self._task and not self._task.done():
            return
        self._stop_event = asyncio.Event()

        async def _loop() -> None:
            assert self._stop_event is not None
            while not self._stop_event.is_set():
                try:
                    await asyncio.to_thread(self.run_once_with_db, db_manager)
                    self.last_error = None
                except Exception as exc:
                    self.last_error = f"{type(exc).__name__}: {exc}"
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=float(self.interval_seconds))
                except asyncio.TimeoutError:
                    continue

        self.enabled = True
        self._task = asyncio.create_task(_loop())

    async def stop(self) -> None:
        self.enabled = False
        if self._stop_event:
            self._stop_event.set()
        if self._task:
            try:
                await asyncio.wait_for(self._task, timeout=3.0)
            except Exception:
                self._task.cancel()
            self._task = None

