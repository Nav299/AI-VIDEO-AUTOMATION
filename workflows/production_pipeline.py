"""Production workflow tying together state machine, content brain, TTS-driven timing, layered 2D animation, and provenance."""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Tuple

from sqlalchemy.orm import Session

from agents.safety_validator import ChildSafetyValidator
from agents.schemas import StoryPlan
from agents.story_brain import StoryBrainAgent
from agents.topic_selector import AutonomousTopicSelector
from backend.config import Settings
from backend.db_models import AnalyticsEvent, AssetProvenance, ProductionJob
from backend.state_machine import JobState, JobStateMachine
from engines.audio_engines import (
    PiperOrFallbackTTSEngine,
    ProceduralMusicEngine,
    ProceduralSFXEngine,
)
from engines.captions_and_render import (
    ASSSubtitleCaptionsEngine,
    FFmpegVideoRenderer,
    StoryThumbnailEngine,
    build_scene_contact_sheet,
)
from engines.interfaces import EngineArtifact
from engines.layered_animator import Layered2DCharacterAnimator
from engines.visual_engines import (
    LocalCharacterConsistencyManager,
    Procedural2DIllustratorEngine,
)


def _resolution_for_format(target_format: str) -> Tuple[int, int]:
    if target_format in {"youtube_short", "instagram_reel", "facebook_reel"}:
        return (1080, 1920)
    return (1920, 1080)


class ProductionWorkflowRunner:
    """Executes a ProductionJob from CREATED to READY_FOR_REVIEW (or SAFETY_REJECTED/FAILED)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.topic_selector = AutonomousTopicSelector()
        self.story_brain = StoryBrainAgent(settings)
        self.safety_validator = ChildSafetyValidator()
        self.consistency_engine = LocalCharacterConsistencyManager()
        self.image_engine = Procedural2DIllustratorEngine()
        self.video_engine = Layered2DCharacterAnimator()
        self.tts_engine = PiperOrFallbackTTSEngine()
        self.music_engine = ProceduralMusicEngine()
        self.sfx_engine = ProceduralSFXEngine()
        self.captions_engine = ASSSubtitleCaptionsEngine()
        self.ffmpeg_renderer = FFmpegVideoRenderer()
        self.thumbnail_engine = StoryThumbnailEngine()

    @staticmethod
    def _log(job: ProductionJob, message: str) -> None:
        logs = json.loads(job.generation_logs_json or "[]")
        logs.append(message)
        job.generation_logs_json = json.dumps(logs)

    def run_job(self, db: Session, job: ProductionJob) -> ProductionJob:
        """Run full story generation, safety check, real TTS timing, 2D layered animation, and FFmpeg render."""
        t0 = time.perf_counter()
        job_dir = self.settings.jobs_dir / job.id
        job_dir.mkdir(parents=True, exist_ok=True)
        artifacts: List[EngineArtifact] = []
        job.error_message = None

        try:
            # Support safe retry from FAILED -> CREATED
            if job.state == JobState.FAILED.value:
                JobStateMachine.transition(job, JobState.CREATED, "Retrying failed job.")
                self._log(job, "Retry initiated from FAILED -> CREATED.")
                db.flush()

            # Step 1: Topic selection (autonomous) or direct prompt path
            topic = None
            existing_titles = [
                row[0] for row in db.query(ProductionJob.title).filter(ProductionJob.id != job.id).all()
            ]
            if job.mode == "autonomous":
                topic = self.topic_selector.select_topic(
                    language=job.language,  # type: ignore[arg-type]
                    existing_titles=existing_titles,
                )
                JobStateMachine.transition(job, JobState.TOPIC_SELECTED, f"Selected topic: {topic.topic_id}")
                self._log(job, f"Autonomous topic selected: {topic.title}")
                db.flush()

            # Step 2: Content Brain (Story, 8-Scene Storyboard, Characters, Camera/Action Cues)
            plan: StoryPlan = self.story_brain.generate_story_plan(
                mode=job.mode,  # type: ignore[arg-type]
                language=job.language,  # type: ignore[arg-type]
                target_format=job.target_format,  # type: ignore[arg-type]
                topic=topic,
                user_prompt=job.user_prompt,
                existing_titles=existing_titles,
            )
            job.title = plan.title
            job.story_fingerprint = plan.story_fingerprint
            job.story_plan_json = plan.model_dump_json(indent=2)
            JobStateMachine.transition(job, JobState.STORY_GENERATED, f"Generated {len(plan.scenes)} scenes ({plan.generation_mode}).")
            self._log(job, f"Story generated via {plan.generation_mode}: {len(plan.scenes)} scenes.")
            if plan.llm_blocker_reason:
                self._log(job, f"LLM blocker note: {plan.llm_blocker_reason}")
            db.flush()

            # Step 3: Child-Safety & Compliance Gate
            safety_report = self.safety_validator.validate(plan)
            job.safety_report_json = safety_report.model_dump_json(indent=2)
            if not safety_report.passed:
                JobStateMachine.transition(
                    job,
                    JobState.SAFETY_REJECTED,
                    "; ".join(safety_report.reasons),
                )
                job.error_message = "; ".join(safety_report.reasons)
                self._log(job, f"Safety rejected: {job.error_message}")
                db.add(
                    AnalyticsEvent(
                        job_id=job.id,
                        event_type="safety_rejected",
                        cost_usd=0.0,
                        duration_seconds=round(time.perf_counter() - t0, 3),
                        details_json=safety_report.model_dump_json(),
                    )
                )
                db.flush()
                return job

            JobStateMachine.transition(job, JobState.SAFETY_PASSED, "Passed child-safety validator.")
            self._log(job, "Child-safety validation passed.")
            db.flush()

            # Step 4: Asset Generation (Narration FIRST so scene durations & captions match real speech!)
            JobStateMachine.transition(job, JobState.ASSETS_GENERATING, "Generating TTS narration, layered 2D animation, and audio.")
            db.flush()

            width, height = _resolution_for_format(job.target_format)
            anchors = self.consistency_engine.prepare_character_anchors(
                plan.characters, job_dir / "metadata"
            )

            narration_tracks: List[Path] = []
            narration_timings: List[Tuple[float, float, float]] = []
            tts_gen_total = 0.0
            tts_provider_used = ""

            for scene in plan.scenes:
                narration_path = job_dir / "audio" / f"narration_{scene.scene_number:02d}.wav"
                tts_art = self.tts_engine.synthesize_narration(
                    text=scene.narration_text,
                    language=plan.language,
                    target_duration=scene.duration_seconds,
                    output_path=narration_path,
                )
                artifacts.append(tts_art)
                narration_tracks.append(narration_path)
                tts_provider_used = tts_art.provider_name
                tts_gen_total += float(tts_art.metadata.get("generation_time_seconds", 0.0))

                actual_dur = float(tts_art.duration_seconds or scene.duration_seconds)
                scene.duration_seconds = round(max(actual_dur, 4.0), 2)
                speech_only = float(tts_art.metadata.get("speech_only_duration_seconds", max(1.0, actual_dur - 0.9)))
                narration_timings.append((scene.duration_seconds, 0.35, speech_only))

            plan.total_duration_seconds = round(sum(s.duration_seconds for s in plan.scenes), 2)
            job.story_plan_json = plan.model_dump_json(indent=2)
            self._log(
                job,
                f"Narration generated ({tts_provider_used}): total {plan.total_duration_seconds:.2f}s in {tts_gen_total:.2f}s.",
            )
            db.flush()

            scene_clips: List[Path] = []
            sfx_tracks: List[Path] = []
            anim_t0 = time.perf_counter()

            for scene in plan.scenes:
                img_path = job_dir / "images" / f"scene_{scene.scene_number:02d}.png"
                img_art = self.image_engine.generate_scene_image(
                    scene=scene,
                    characters=plan.characters,
                    width=width,
                    height=height,
                    output_path=img_path,
                    consistency_tokens=anchors,
                )
                artifacts.append(img_art)

                clip_path = job_dir / "clips" / f"scene_{scene.scene_number:02d}.mp4"
                clip_art = self.video_engine.generate_scene_clip(
                    scene=scene,
                    image_path=img_path,
                    width=width,
                    height=height,
                    output_path=clip_path,
                    characters=plan.characters,
                )
                artifacts.append(clip_art)
                scene_clips.append(clip_path)

            anim_elapsed = round(time.perf_counter() - anim_t0, 2)
            self._log(job, f"Rendered {len(scene_clips)} layered 2D animated scene clips in {anim_elapsed:.2f}s.")

            music_path = job_dir / "audio" / "background_music.wav"
            music_art = self.music_engine.generate_background_music(
                mood=plan.scenes[0].music_mood,
                duration_seconds=plan.total_duration_seconds,
                output_path=music_path,
            )
            artifacts.append(music_art)

            sfx_path = job_dir / "audio" / "cue_chime.wav"
            sfx_art = self.sfx_engine.generate_sfx(
                cue=plan.scenes[0].sfx_cues[0] if plan.scenes[0].sfx_cues else "soft_chime",
                duration_seconds=1.0,
                output_path=sfx_path,
            )
            artifacts.append(sfx_art)
            sfx_tracks.append(sfx_path)

            captions_art = self.captions_engine.generate_captions(
                plan=plan,
                width=width,
                height=height,
                output_dir=job_dir / "render",
                narration_timings=narration_timings,
            )
            artifacts.append(captions_art)
            srt_path = Path(str(captions_art.metadata.get("srt_path", "")))

            # Step 5: FFmpeg Rendering + Contact Sheet + Thumbnail
            JobStateMachine.transition(job, JobState.RENDERING, "Compositing final video with ducked music and synced captions.")
            db.flush()

            final_video_path = job_dir / "render" / f"{job.id}.mp4"
            final_art = self.ffmpeg_renderer.render_final_video(
                scene_clips=scene_clips,
                narration_tracks=narration_tracks,
                music_track=music_path,
                sfx_tracks=sfx_tracks,
                captions_path=captions_art.file_path,
                output_path=final_video_path,
                width=width,
                height=height,
                cleanup_temp=True,
            )
            artifacts.append(final_art)

            contact_sheet_path = build_scene_contact_sheet(
                scene_clips=scene_clips,
                output_path=job_dir / "render" / f"{job.id}_contact_sheet.png",
            )

            # Extract crisp midpoint frame from animated Scene 4 or Scene 1 for Thumbnail
            thumb_frame = job_dir / "render" / "_thumb_src.png"
            sample_clip = scene_clips[min(3, len(scene_clips) - 1)]
            subprocess.run(
                ["ffmpeg", "-y", "-ss", "1.5", "-i", str(sample_clip), "-frames:v", "1", str(thumb_frame)],
                capture_output=True,
                timeout=20,
            )
            hero_thumb_src = thumb_frame if thumb_frame.exists() else (job_dir / "images" / "scene_01.png")
            thumb_w, thumb_h = (1080, 1920) if width < height else (1280, 720)
            thumb_path = job_dir / "render" / f"{job.id}_thumb.png"
            thumb_art = self.thumbnail_engine.generate_thumbnail(
                plan=plan,
                hero_image_path=hero_thumb_src,
                output_path=thumb_path,
                width=thumb_w,
                height=thumb_h,
            )
            thumb_frame.unlink(missing_ok=True)
            artifacts.append(thumb_art)

            # Clean stale provenance rows on retry and persist fresh ones
            db.query(AssetProvenance).filter(AssetProvenance.job_id == job.id).delete()
            for art in artifacts:
                db.add(
                    AssetProvenance(
                        job_id=job.id,
                        asset_type=art.asset_type,
                        file_path=str(art.file_path),
                        sha256=art.sha256,
                        provider_name=art.provider_name,
                        model_id=art.model_id,
                        license_name=art.license_name,
                        commercial_use_allowed=art.commercial_use_allowed,
                        attribution_required=art.attribution_required,
                        is_fallback=art.is_fallback,
                        notes=art.fallback_disclosure,
                    )
                )

            narration_full_wav = final_art.metadata.get("narration_full_wav")
            job.output_video_path = str(final_video_path)
            job.thumbnail_path = str(thumb_path)
            job.contact_sheet_path = str(contact_sheet_path)
            job.narration_wav_path = str(narration_full_wav) if narration_full_wav else None
            job.captions_srt_path = str(srt_path) if srt_path.exists() else None
            job.content_hash = final_art.sha256
            job.rendering_mode = "procedural_layered_2d_animation"

            total_elapsed = round(time.perf_counter() - t0, 2)
            render_manifest: Dict[str, object] = {
                "rendering_mode": "procedural_layered_2d_animation",
                "is_ai_video_generation": False,
                "story_generation_mode": plan.generation_mode,
                "llm_blocker_reason": plan.llm_blocker_reason,
                "tts_provider": tts_provider_used,
                "disclosure": (
                    "Procedural layered 2D character animation (body/head/ears/eyes/limbs/expression layers + "
                    "3-plane parallax) with FFmpeg rendering; NOT neural diffusion AI video generation."
                ),
                "width": width,
                "height": height,
                "duration_seconds": final_art.duration_seconds,
                "scene_count": len(plan.scenes),
                "total_pipeline_seconds": total_elapsed,
                "tts_generation_seconds": round(tts_gen_total, 2),
                "animation_seconds": anim_elapsed,
                "artifact_count": len(artifacts),
                "all_assets_commercial_safe": all(a.commercial_use_allowed for a in artifacts),
            }
            job.render_manifest_json = json.dumps(render_manifest, indent=2)
            self._log(job, f"Final MP4 rendered ({final_art.duration_seconds:.2f}s) in {total_elapsed:.2f}s total.")

            JobStateMachine.transition(
                job, JobState.READY_FOR_REVIEW, "Production completed; awaiting human approval."
            )
            db.add(
                AnalyticsEvent(
                    job_id=job.id,
                    event_type="production_completed",
                    cost_usd=0.0,
                    duration_seconds=total_elapsed,
                    details_json=job.render_manifest_json,
                )
            )
            db.flush()
            return job

        except Exception as exc:
            job.error_message = str(exc)
            self._log(job, f"Pipeline error: {exc}")
            if job.state != JobState.FAILED.value:
                try:
                    JobStateMachine.transition(job, JobState.FAILED, str(exc)[:300])
                except Exception:
                    job.state = JobState.FAILED.value
            db.add(
                AnalyticsEvent(
                    job_id=job.id,
                    event_type="production_failed",
                    cost_usd=0.0,
                    duration_seconds=round(time.perf_counter() - t0, 3),
                    details_json=json.dumps({"error": str(exc)}),
                )
            )
            db.flush()
            return job
