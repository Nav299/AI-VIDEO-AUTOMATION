"""Production workflow tying together state machine, content brain, pipeline engines, and provenance."""

from __future__ import annotations

import json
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
)
from engines.interfaces import EngineArtifact
from engines.visual_engines import (
    Layered2DMotionFallbackVideoEngine,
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
        self.video_engine = Layered2DMotionFallbackVideoEngine()
        self.tts_engine = PiperOrFallbackTTSEngine()
        self.music_engine = ProceduralMusicEngine()
        self.sfx_engine = ProceduralSFXEngine()
        self.captions_engine = ASSSubtitleCaptionsEngine()
        self.ffmpeg_renderer = FFmpegVideoRenderer()
        self.thumbnail_engine = StoryThumbnailEngine()

    def run_job(self, db: Session, job: ProductionJob) -> ProductionJob:
        """Run full story generation, safety check, asset creation, and FFmpeg compositing."""
        t0 = time.perf_counter()
        job_dir = self.settings.jobs_dir / job.id
        job_dir.mkdir(parents=True, exist_ok=True)
        artifacts: List[EngineArtifact] = []

        try:
            # Step 1: Topic selection (autonomous) or direct prompt path
            topic = None
            if job.mode == "autonomous":
                existing_titles = [
                    row[0] for row in db.query(ProductionJob.title).filter(ProductionJob.id != job.id).all()
                ]
                topic = self.topic_selector.select_topic(
                    language=job.language,  # type: ignore[arg-type]
                    existing_titles=existing_titles,
                )
                JobStateMachine.transition(job, JobState.TOPIC_SELECTED, f"Selected topic: {topic.topic_id}")
                db.flush()

            # Step 2: Content Brain (Story, Script, Storyboard, Characters, Narration, Durations)
            plan: StoryPlan = self.story_brain.generate_story_plan(
                mode=job.mode,  # type: ignore[arg-type]
                language=job.language,  # type: ignore[arg-type]
                target_format=job.target_format,  # type: ignore[arg-type]
                topic=topic,
                user_prompt=job.user_prompt,
            )
            job.title = plan.title
            job.story_plan_json = plan.model_dump_json(indent=2)
            JobStateMachine.transition(job, JobState.STORY_GENERATED, f"Generated {len(plan.scenes)} scenes.")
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
            db.flush()

            # Step 4: Asset Generation
            JobStateMachine.transition(job, JobState.ASSETS_GENERATING, "Generating visual & audio assets.")
            db.flush()

            width, height = _resolution_for_format(job.target_format)
            anchors = self.consistency_engine.prepare_character_anchors(
                plan.characters, job_dir / "metadata"
            )

            scene_clips: List[Path] = []
            narration_tracks: List[Path] = []
            sfx_tracks: List[Path] = []
            hero_image_path: Path | None = None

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
                if hero_image_path is None:
                    hero_image_path = img_path

                clip_path = job_dir / "clips" / f"scene_{scene.scene_number:02d}.mp4"
                clip_art = self.video_engine.generate_scene_clip(
                    scene=scene,
                    image_path=img_path,
                    width=width,
                    height=height,
                    output_path=clip_path,
                )
                artifacts.append(clip_art)
                scene_clips.append(clip_path)

                narration_path = job_dir / "audio" / f"narration_{scene.scene_number:02d}.wav"
                tts_art = self.tts_engine.synthesize_narration(
                    text=scene.narration_text,
                    language=plan.language,
                    target_duration=scene.duration_seconds,
                    output_path=narration_path,
                )
                artifacts.append(tts_art)
                narration_tracks.append(narration_path)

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
                plan=plan, width=width, height=height, output_dir=job_dir / "render"
            )
            artifacts.append(captions_art)

            # Step 5: FFmpeg Rendering + Thumbnail
            JobStateMachine.transition(job, JobState.RENDERING, "Compositing final video via FFmpeg.")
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
            )
            artifacts.append(final_art)

            thumb_w, thumb_h = (1080, 1920) if width < height else (1280, 720)
            thumb_path = job_dir / "render" / f"{job.id}_thumb.png"
            assert hero_image_path is not None
            thumb_art = self.thumbnail_engine.generate_thumbnail(
                plan=plan,
                hero_image_path=hero_image_path,
                output_path=thumb_path,
                width=thumb_w,
                height=thumb_h,
            )
            artifacts.append(thumb_art)

            # Persist provenance for every generated asset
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

            job.output_video_path = str(final_video_path)
            job.thumbnail_path = str(thumb_path)
            job.content_hash = final_art.sha256
            job.rendering_mode = "layered_2d_motion_fallback"
            render_manifest: Dict[str, object] = {
                "rendering_mode": "layered_2d_motion_fallback",
                "is_ai_video_generation": False,
                "disclosure": (
                    "Rendered locally using procedural 2D illustrations and FFmpeg zoompan motion "
                    "(explicit lightweight fallback; not neural diffusion video)."
                ),
                "width": width,
                "height": height,
                "duration_seconds": final_art.duration_seconds,
                "artifact_count": len(artifacts),
                "all_assets_commercial_safe": all(a.commercial_use_allowed for a in artifacts),
            }
            job.render_manifest_json = json.dumps(render_manifest, indent=2)

            JobStateMachine.transition(
                job, JobState.READY_FOR_REVIEW, "Production completed; awaiting human approval."
            )
            db.add(
                AnalyticsEvent(
                    job_id=job.id,
                    event_type="production_completed",
                    cost_usd=0.0,
                    duration_seconds=round(time.perf_counter() - t0, 3),
                    details_json=job.render_manifest_json,
                )
            )
            db.flush()
            return job

        except Exception as exc:
            job.error_message = str(exc)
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
