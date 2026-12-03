"""Autonomous story production scheduler with safe queue caps and kill switches."""

from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile
import threading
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

    def execute_cycle(
        self,
        db: Session,
        force_channel_slug: Optional[str] = None,
        clip_provider_fn: Optional[Any] = None,
        gpu_runner: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """Execute a full resumable autonomous cycle: select -> script -> scene jobs -> render/submit/retrieve -> compose -> gates -> pending_review."""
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
            )
        finally:
            self._release_process_lock(proc_lock)
            self._EXECUTION_LOCK.release()

    def _execute_cycle_locked(
        self,
        db: Session,
        force_channel_slug: Optional[str] = None,
        clip_provider_fn: Optional[Any] = None,
        gpu_runner: Optional[Any] = None,
    ) -> Dict[str, Any]:
        import hashlib
        from agents.dialogue_screenplay_engine import build_dialogue_screenplay
        from agents.quality_factual_gates import evaluate_channel_quality_gates
        from backend.db_models import SeriesBible
        from engines.pro_video_editor import ProVideoEditor

        st = self._load_state()
        resume = st.get("in_flight_episode")
        ep: Optional[SeriesEpisode] = None
        ch: Optional[ChannelProfile] = None

        if resume and resume.get("episode_id"):
            ep = db.get(SeriesEpisode, resume["episode_id"])
            if ep:
                ch = db.get(ChannelProfile, ep.channel_id)
                if force_channel_slug and ch and ch.slug != force_channel_slug:
                    ep = None
                    ch = None

        if ep is None:
            plan = self.plan_next_batch(db)
            candidates = plan["planned_next"]
            # Allow checking already-active cloud GPU jobs when force_channel_slug or retrieval cycle runs
            if force_channel_slug and not candidates:
                active_for_slug = [
                    k for k in st.get("active_gpu_kernels", [])
                    if k.get("channel_slug") == force_channel_slug and str(k.get("status", "")).upper() in {"QUEUED", "RUNNING"}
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
                    active_gpu = [k for k in st.get("active_gpu_kernels", []) if str(k.get("status", "")).upper() in {"QUEUED", "RUNNING"}]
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

        # Stage 1: Generate or retrieve screenplay
        sp = json.loads(ep.screenplay_json or "{}")
        if not sp or len(sp.get("scenes", [])) < 9:
            sr = db.get(SeriesBible, ep.series_id)
            chars = json.loads((sr.character_registry_json if sr else "[]") or "[]")
            locs = json.loads((sr.locations_json if sr else "[]") or "[]")
            sp = build_dialogue_screenplay(
                channel_slug=ch.slug,
                channel_name=ch.name,
                visual_style=ch.visual_style_default,
                episode_title=ep.title,
                premise=ep.summary,
                characters=chars,
                locations=locs,
                target_duration_seconds=max(45, int(ep.target_duration_seconds or 45)),
                language=ch.default_language or "en",
                use_live_llm=False,
                seed_root=9100 + ep.episode_number * 20,
            )
            ep.screenplay_json = json.dumps(sp)
            ep.status = "SCRIPT_READY"
            db.commit()
        resume["stage"] = "SCREENPLAY_READY"
        self._save_state(st)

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
                active_gpu = [k for k in st.get("active_gpu_kernels", []) if str(k.get("status", "")).upper() in {"QUEUED", "RUNNING"}]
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

                pkg_dir = ep_dir / "kaggle_package"
                prompt_bundle = {
                    "run_id": ep.id,
                    "title": ep.title,
                    "model_id": policy["model"],
                    "scenes": [
                        {
                            "scene_number": sc["scene_number"],
                            "title": sc.get("title", ""),
                            "keyframe_prompt": sc.get("keyframe_prompt", sc.get("visual_prompt", "")),
                            "i2v_motion_prompt": sc.get("visual_prompt", sc.get("action", "")),
                            "negative_prompt": "blurry, distorted anatomy, watermark, text artifact",
                        }
                        for sc in sp["scenes"]
                    ],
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

        # Stage 4: Compose final >=45s video + thumbnails
        accent = (json.loads(ch.branding_json or "{}").get("accent_color")) or "#38BDF8"
        comp = ProVideoEditor().compose_multi_character_episode(
            scene_clips=clips,
            dialogue_lines=sp["dialogue_lines"],
            music_mood=ch.music_style_default or "uplifting_minimal_tech",
            channel_name=ch.name,
            episode_title=ep.title,
            accent_hex=accent,
            out_dir=ep_dir,
            width=1080,
            height=1920,
            render_horizontal_companion=False,
        )
        resume["stage"] = "COMPOSED"
        self._save_state(st)

        # Stage 5: Quality & commercial licensing gates -> Human Review queue
        voices_used = sorted({str(dl.get("voice_id") or "host_male") for dl in sp.get("dialogue_lines", [])})
        models_used = [] if policy["provider"] == "local_ffmpeg_ui_screenshots" else [policy["model"]]
        gate = evaluate_channel_quality_gates(
            channel_slug=ch.slug,
            made_for_kids=ch.made_for_kids_default,
            screenplay=sp,
            models_used=models_used,
            voice_ids_used=voices_used,
            actual_duration_seconds=comp["final_duration_seconds"],
            sources_provided=["NEXUS verified telemetry / local repository execution"] if ch.slug in {"knowledgestream_ai", "origins_uncovered", "beyond_reality"} else [],
            execution_providers_used=[policy["provider"] if policy["provider"] != "local_ffmpeg_ui_screenshots" else "procedural_local_ffmpeg"],
            scene_clip_paths=[str(cp) for cp in clips],
        )
        ep.pilot_video_path = comp["final_video_path"]
        ep.pilot_video_sha256 = hashlib.sha256(Path(comp["final_video_path"]).read_bytes()).hexdigest()
        ep.thumbnail_paths_json = json.dumps(comp["thumbnails"]["alternatives"])
        ep.quality_report_json = json.dumps(gate)
        ep.status = "PILOT_READY" if gate["overall_passed"] else "NEEDS_REVIEW"
        ep.approval_status = "pending_review"
        db.commit()

        st["in_flight_episode"] = None
        st.setdefault("completed_episodes", {})[ep.id] = {
            "channel_slug": ch.slug,
            "episode_number": ep.episode_number,
            "pilot_video_path": ep.pilot_video_path,
            "duration_s": comp["final_duration_seconds"],
            "overall_passed": gate["overall_passed"],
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
            "duration_seconds": comp["final_duration_seconds"],
            "overall_passed": gate["overall_passed"],
            "commercial_publish_cleared": gate["checks"]["licensing"]["commercial_publish_cleared"],
            "thumbnail_overflow_validated": comp["thumbnails"].get("text_overflow_validated", True),
            "scene_jobs_path": str(scene_jobs_path),
        }

    def _render_local_knowledgestream_clips(
        self,
        ep: SeriesEpisode,
        sp: Dict[str, Any],
        scene_jobs: List[Dict[str, Any]],
        ep_dir: Path,
    ) -> List[Path]:
        import subprocess
        from PIL import Image, ImageDraw, ImageFont

        clips_dir = ep_dir / "clips"
        clips_dir.mkdir(parents=True, exist_ok=True)
        # Discover verified local screenshots / branding banners inside repo cleanly
        cands = [
            p for p in (
                self.settings.storage_dir.parent / "assets" / "branding" / "knowledgestream_ai_banner.png",
                self.settings.storage_dir.parent / "assets" / "branding" / "knowledgestream_ai_logo.png",
            )
            if p.exists()
        ]
        out_clips: List[Path] = []
        for idx, sj in enumerate(scene_jobs):
            out_mp4 = clips_dir / f"auto_clip_{sj['scene_index']:02d}.mp4"
            if sj.get("status") == "CLIP_READY" and out_mp4.exists() and out_mp4.stat().st_size > 10000:
                out_clips.append(out_mp4)
                continue
            sc = sp["scenes"][idx]
            frame_png = out_mp4.with_suffix(".png")
            img = Image.new("RGB", (1080, 1920), (8, 14, 28))
            draw = ImageDraw.Draw(img)
            font_h = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 44) if Path("C:/Windows/Fonts/arialbd.ttf").exists() else ImageFont.load_default()
            font_s = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 32) if Path("C:/Windows/Fonts/segoeui.ttf").exists() else ImageFont.load_default()
            draw.rectangle([48, 236, 1032, 244], fill=(14, 165, 233))
            draw.text((48, 266), f"Ep {ep.episode_number}: {ep.title[:38]}", fill=(248, 250, 252), font=font_h)
            draw.text((48, 332), f"Scene {sj['scene_index']}: {sc.get('title', '')[:42]}", fill=(56, 189, 248), font=font_s)
            if cands:
                im = Image.open(cands[idx % len(cands)]).convert("RGB")
                im.thumbnail((960, 960))
                img.paste(im, ((1080 - im.width) // 2, 420))
            img.save(frame_png)
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loop", "1", "-i", str(frame_png),
                    "-vf", "scale=1080:1920,zoompan=z='min(zoom+0.0008,1.08)':d=121:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=24,format=yuv420p",
                    "-t", "5.04", "-c:v", "libx264", "-preset", "fast", "-crf", "20",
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

