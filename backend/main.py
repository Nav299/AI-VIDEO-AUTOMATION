"""FastAPI backend entrypoint for NEXUS AI Studio."""

from __future__ import annotations

import base64
import json
import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from agents.character_library import CharacterLibraryService
from agents.cinematic_director import CinematicDirectorAgent, DialogueCue
from agents.story_brain import compute_story_fingerprint
from analytics.service import AnalyticsService
from backend.config import Settings, load_settings
from backend.security_guard import (
    get_or_create_studio_admin_token,
    require_studio_admin,
    validate_trusted_local_origin,
)
from backend.database import DatabaseManager
from backend.db_models import (
    AssetProvenance,
    CinematicSceneCheckpoint,
    CinematicStoryProject,
    FreeNeuralRun,
    ProductionJob,
    PublishRecord,
)
from backend.schemas import (
    CinematicStoryComposeRequest,
    CinematicStoryCreateRequest,
    CinematicStoryRunRequest,
    FreeHFPauseToggleRequest,
    FreeNeuralComposeRequest,
    FreeNeuralRunCreateRequest,
    JobApprovalRequest,
    JobCreateRequest,
    JobDetailResponse,
    JobSummaryResponse,
    KagglePushRequest,
    NeuralBenchmarkPlanRequest,
    PublishRequest,
    Scene3DTestRequest,
    SceneVisualReviewRequest,
)
from backend.state_machine import JobState, JobStateMachine
from engines.blender_3d_engine import Blender3DProvider
from engines.character_intelligence import RigCompatibilityError
from engines.hardware_profiler import profile_hardware
from engines.lipsync_engine import FICTIONAL_VOICE_PROFILES, PhonemeLipSyncEngine
from engines.neural_adapters import get_all_provider_capabilities, get_free_gpu_and_min_cost_report
from engines.software_3d_renderer import Software3DRasterizerEngine
from engines.style_profiles import get_visual_style_profiles
from models.registry import load_model_catalog
from publishing.publishers import PublishingOrchestrator
from scheduler.daemon import AutonomousScheduler
from workflows.cinematic_neural_pipeline import CinematicNeuralPipeline
from workflows.free_execution import FreeExecutionManager
from workflows.production_pipeline import ProductionWorkflowRunner
from workflows.story_production_manager import StoryProductionManager


def _serialize_job_summary(job: ProductionJob) -> JobSummaryResponse:
    return JobSummaryResponse(
        id=job.id,
        title=job.title,
        mode=job.mode,
        language=job.language,
        target_format=job.target_format,
        user_prompt=job.user_prompt,
        state=job.state,
        rendering_mode=job.rendering_mode,
        visual_style=getattr(job, "visual_style", "2d_layered_animation"),
        render_quality=getattr(job, "render_quality", "standard_1080x1920"),
        approval_status=job.approval_status,
        approved_by=job.approved_by,
        output_video_path=job.output_video_path,
        thumbnail_path=job.thumbnail_path,
        contact_sheet_path=job.contact_sheet_path,
        narration_wav_path=job.narration_wav_path,
        captions_srt_path=job.captions_srt_path,
        content_hash=job.content_hash,
        story_fingerprint=job.story_fingerprint,
        error_message=job.error_message,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


def _serialize_job_detail(job: ProductionJob) -> JobDetailResponse:
    base = _serialize_job_summary(job)
    return JobDetailResponse(
        **base.model_dump(),
        state_history=json.loads(job.state_history_json or "[]"),
        generation_logs=json.loads(job.generation_logs_json or "[]"),
        story_plan=json.loads(job.story_plan_json) if job.story_plan_json else None,
        safety_report=json.loads(job.safety_report_json) if job.safety_report_json else None,
        render_manifest=json.loads(job.render_manifest_json) if job.render_manifest_json else None,
    )


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    """Application factory enabling clean unit/integration testing with isolated DBs."""
    settings = custom_settings or load_settings()
    db_manager = DatabaseManager.from_settings(settings)
    db_manager.create_tables()

    runner = ProductionWorkflowRunner(settings)
    publisher = PublishingOrchestrator(settings)
    analytics_service = AnalyticsService(settings)
    scheduler = AutonomousScheduler(settings)
    from scheduler.daemon import MultiChannelPeriodicRunner

    periodic_enabled = os.getenv("NEXUS_MULTI_CHANNEL_PERIODIC_ENABLED", "").strip().lower() in {"1", "true", "yes"}
    periodic_interval = max(1, int(os.getenv("NEXUS_MULTI_CHANNEL_PERIODIC_INTERVAL_S", "300") or "300"))
    mc_periodic_runner = MultiChannelPeriodicRunner(
        settings=settings,
        enabled=periodic_enabled,
        interval_seconds=periodic_interval,
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        db_manager.create_tables()
        if periodic_enabled:
            await mc_periodic_runner.start(db_manager)
        try:
            yield
        finally:
            await mc_periodic_runner.stop()

    app = FastAPI(
        title=settings.app_name,
        version="0.2.0",
        description="Private autonomous animated children's story creation and publishing system.",
        lifespan=lifespan,
    )
    app.state.db_manager = db_manager
    app.state.settings = settings
    app.state.mc_periodic_runner = mc_periodic_runner
    from backend.benchmark_samples_router import router as benchmark_samples_router
    from backend.multi_channel_router import router as multi_channel_router
    from backend.realism_router import router as realism_router
    app.include_router(benchmark_samples_router)
    app.include_router(multi_channel_router)
    app.include_router(realism_router)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def get_db():
        with db_manager.session() as db:
            yield db

    @app.get("/api/health")
    def health() -> Dict[str, Any]:
        return {
            "status": "ok",
            "app": settings.app_name,
            "env": settings.env,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    @app.get("/api/system/hardware")
    def hardware_audit() -> Dict[str, Any]:
        return profile_hardware()

    @app.get("/api/models/catalog")
    def model_catalog() -> Dict[str, Any]:
        items = load_model_catalog()
        return {"count": len(items), "models": items}

    @app.get("/api/security/status")
    def security_status() -> Dict[str, Any]:
        return settings.security_status()

    @app.get("/api/security/session-token")
    def studio_session_token(
        request: Request,
        response: Response,
        _: None = Depends(validate_trusted_local_origin),
    ) -> Dict[str, str]:
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        return {"admin_token": get_or_create_studio_admin_token(settings)}

    @app.get("/api/styles")
    def list_visual_styles() -> Dict[str, Any]:
        profiles = get_visual_style_profiles(settings)
        return {"count": len(profiles), "styles": profiles}

    @app.get("/api/characters")
    def list_characters(db: Session = Depends(get_db)) -> Dict[str, Any]:
        items = CharacterLibraryService.list_assets(db)
        return {"count": len(items), "characters": items}

    @app.get("/api/providers/capabilities")
    def provider_capabilities() -> Dict[str, Any]:
        return {
            "capabilities": get_all_provider_capabilities(settings),
            "voices": FICTIONAL_VOICE_PROFILES,
        }

    @app.get("/api/neural/research")
    def neural_research() -> Dict[str, Any]:
        return {
            "models": load_model_catalog(),
            "free_gpu_and_min_cost": get_free_gpu_and_min_cost_report(),
            "providers": get_all_provider_capabilities(settings)["neural_adapters"],
        }

    @app.post("/api/neural/benchmark-plan")
    def neural_benchmark_plan(payload: NeuralBenchmarkPlanRequest) -> Dict[str, Any]:
        pipeline = CinematicNeuralPipeline(settings)
        return pipeline.prepare_plan(
            visual_style=payload.visual_style,
            premise=payload.premise,
            scene_count=payload.scene_count,
            aspect_ratio=payload.aspect_ratio,
        )

    @app.post("/api/neural/benchmark-run")
    def neural_benchmark_run(payload: NeuralBenchmarkPlanRequest) -> Dict[str, Any]:
        pipeline = CinematicNeuralPipeline(settings)
        plan = pipeline.prepare_plan(
            visual_style=payload.visual_style,
            premise=payload.premise,
            scene_count=payload.scene_count,
            aspect_ratio=payload.aspect_ratio,
        )
        if not plan["execution_available"]:
            raise HTTPException(
                status_code=503,
                detail={
                    "status": "BLOCKED",
                    "reason": plan["blocker_reason"],
                    "minimum_cost_alternatives": plan["free_gpu_and_min_cost"]["minimum_cost_alternatives"],
                },
            )
        return plan

    @app.post("/api/scenes/3d-test")
    def run_3d_scene_test(payload: Scene3DTestRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
        """Produce a real 5-10s 3D animated scene with lip-sync, emotions, camera motion & Blender script."""
        if payload.visual_style in {
            "realistic_3d_animals",
            "realistic_fictional_humans",
            "neural_ai_video",
            "stylized_3d_blender",
        }:
            styles = {s["id"]: s for s in get_visual_style_profiles(settings)}
            selected = styles.get(payload.visual_style)
            if selected and not selected["available"]:
                raise HTTPException(
                    status_code=400,
                    detail=f"Style '{payload.visual_style}' unavailable: {selected['notes']}",
                )

        try:
            instruction = CinematicDirectorAgent.build_and_validate_scene(
                db=db,
                scene_id=f"3d_test_{uuid.uuid4().hex[:8]}",
                visual_style=payload.visual_style,
                character_ids=[payload.character_1_id, payload.character_2_id],
                character_emotions={
                    payload.character_1_id: payload.character_1_emotion_start,
                    payload.character_2_id: payload.character_2_emotion_start,
                },
                character_actions={
                    payload.character_1_id: payload.character_1_action,
                    payload.character_2_id: payload.character_2_action,
                },
                dialogue=[
                    DialogueCue(
                        speaker_id=payload.character_1_id,
                        voice_profile=payload.voice_id,
                        text=payload.dialogue_text,
                        emotion=payload.character_1_emotion_end,
                    )
                ],
                scene_environment=payload.environment_id,
            )
        except RigCompatibilityError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        test_id = instruction.scene_id
        out_dir = settings.storage_dir / "scenes_3d" / test_id
        out_dir.mkdir(parents=True, exist_ok=True)

        # 1. Real Piper TTS dialogue + phoneme/viseme extraction
        lipsync = PhonemeLipSyncEngine()
        wav_path = out_dir / "dialogue.wav"
        lip_data = lipsync.synthesize_dialogue_with_visemes(
            text=payload.dialogue_text,
            voice_profile=payload.voice_id,
            output_wav=wav_path,
            fps=24,
        )
        duration_s = max(5.5, float(lip_data["total_duration_s"]))
        width, height = (720, 1280) if payload.render_quality == "hd_720x1280" else (540, 960)

        # 2. Emit reproducible Blender bpy scene script
        blender_script = out_dir / "blender_scene.py"
        blender_out = out_dir / f"{test_id}_blender.mp4"
        Blender3DProvider.write_reproducible_scene_script(
            script_path=blender_script,
            scene_spec={
                "scene_id": test_id,
                "total_frames": int(round(duration_s * 24)),
                "instruction": instruction.model_dump(),
            },
            output_mp4=blender_out,
            width=width,
            height=height,
        )

        # 3. Render actual 3D MP4 using CPU-compatible Software3DRasterizerEngine
        renderer = Software3DRasterizerEngine()
        mp4_path = out_dir / f"{test_id}.mp4"
        metrics = renderer.render_scene_clip(
            output_mp4=mp4_path,
            duration_s=duration_s,
            viseme_frames=lip_data["viseme_frames"],
            rabbit_emotion_a=payload.character_1_emotion_start,
            rabbit_emotion_b=payload.character_1_emotion_end,
            elephant_emotion_a=payload.character_2_emotion_start,
            elephant_emotion_b=payload.character_2_emotion_end,
            width=width,
            height=height,
            fps=24,
            audio_wav=wav_path,
        )

        manifest = {
            "test_id": test_id,
            "instruction": instruction.model_dump(),
            "lip_sync": {
                "method": lip_data["lip_sync_method"],
                "voice_profile": lip_data["voice_profile"],
                "voice_license": lip_data["voice_license"],
                "phoneme_count": lip_data["phoneme_count"],
                "speech_duration_s": lip_data["speech_duration_s"],
                "total_duration_s": duration_s,
            },
            "render_metrics": metrics,
            "blender_script_path": str(blender_script),
            "blender_status": Blender3DProvider().capability_status(),
            "video_url": f"/api/scenes/3d-test/{test_id}/video",
            "blender_script_url": f"/api/scenes/3d-test/{test_id}/blender-script",
            "sample_frame_urls": [
                f"/api/scenes/3d-test/{test_id}/frame/{Path(p).name}"
                for p in metrics.get("sample_frames", [])
            ],
        }
        (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return manifest

    @app.get("/api/scenes/3d-test/{test_id}/video")
    def get_3d_test_video(test_id: str):
        mp4 = settings.storage_dir / "scenes_3d" / test_id / f"{test_id}.mp4"
        if not mp4.exists():
            raise HTTPException(status_code=404, detail="3D test video not found.")
        return FileResponse(mp4, media_type="video/mp4")

    @app.get("/api/scenes/3d-test/{test_id}/frame/{frame_name}")
    def get_3d_test_frame(test_id: str, frame_name: str):
        safe_name = Path(frame_name).name
        png = settings.storage_dir / "scenes_3d" / test_id / "3d_frames" / safe_name
        if not png.exists():
            raise HTTPException(status_code=404, detail="3D sample frame not found.")
        return FileResponse(png, media_type="image/png")

    @app.get("/api/scenes/3d-test/{test_id}/blender-script")
    def get_3d_blender_script(test_id: str):
        script = settings.storage_dir / "scenes_3d" / test_id / "blender_scene.py"
        if not script.exists():
            raise HTTPException(status_code=404, detail="Blender script not found.")
        return FileResponse(script, media_type="text/plain", filename=f"{test_id}_blender_scene.py")

    @app.get("/api/jobs", response_model=List[JobSummaryResponse])
    def list_jobs(db: Session = Depends(get_db)) -> List[JobSummaryResponse]:
        jobs = db.query(ProductionJob).order_by(ProductionJob.created_at.desc()).all()
        return [_serialize_job_summary(j) for j in jobs]

    @app.post("/api/jobs", response_model=JobDetailResponse, status_code=201)
    def create_job(payload: JobCreateRequest, db: Session = Depends(get_db)) -> JobDetailResponse:
        if payload.mode == "user_prompt" and not (payload.user_prompt and payload.user_prompt.strip()):
            raise HTTPException(
                status_code=422, detail="user_prompt is required when mode='user_prompt'."
            )

        styles_map = {s["id"]: s for s in get_visual_style_profiles(settings)}
        chosen_style = styles_map.get(payload.visual_style)
        if not chosen_style:
            raise HTTPException(status_code=422, detail=f"Unknown visual_style '{payload.visual_style}'.")
        if not chosen_style["available"]:
            raise HTTPException(
                status_code=400,
                detail=f"Visual style '{payload.visual_style}' is currently unavailable: {chosen_style['notes']}",
            )

        cleaned_prompt = payload.user_prompt.strip() if payload.user_prompt else None
        fingerprint = None
        if payload.mode == "user_prompt" and cleaned_prompt:
            fingerprint = compute_story_fingerprint(
                cleaned_prompt, payload.language, payload.target_format, cleaned_prompt
            )
            if not payload.allow_duplicate:
                dup = (
                    db.query(ProductionJob)
                    .filter(
                        ProductionJob.user_prompt == cleaned_prompt,
                        ProductionJob.language == payload.language,
                        ProductionJob.target_format == payload.target_format,
                        ProductionJob.state.notin_(["FAILED", "REJECTED", "SAFETY_REJECTED", "ARCHIVED"]),
                    )
                    .first()
                )
                if dup is not None:
                    raise HTTPException(
                        status_code=409,
                        detail=f"Duplicate story detected (existing job {dup.id} in state {dup.state}). Pass allow_duplicate=true to override.",
                    )

        job = ProductionJob(
            mode=payload.mode,
            language=payload.language,
            target_format=payload.target_format,
            user_prompt=cleaned_prompt,
            story_fingerprint=fingerprint,
            visual_style=payload.visual_style,
            render_quality=payload.render_quality,
            rendering_mode=chosen_style["rendering_engine"],
        )
        db.add(job)
        db.flush()
        if payload.auto_run:
            runner.run_job(db, job)
        return _serialize_job_detail(job)

    @app.get("/api/jobs/{job_id}", response_model=JobDetailResponse)
    def get_job(job_id: str, db: Session = Depends(get_db)) -> JobDetailResponse:
        job = db.get(ProductionJob, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found.")
        return _serialize_job_detail(job)

    @app.post("/api/jobs/{job_id}/run", response_model=JobDetailResponse)
    def run_job(job_id: str, db: Session = Depends(get_db)) -> JobDetailResponse:
        job = db.get(ProductionJob, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found.")
        if job.state not in {JobState.CREATED.value, JobState.FAILED.value}:
            raise HTTPException(
                status_code=409,
                detail=f"Job is in state '{job.state}'; duplicate execution blocked (only CREATED or FAILED jobs can run).",
            )
        runner.run_job(db, job)
        return _serialize_job_detail(job)

    @app.post("/api/jobs/{job_id}/retry", response_model=JobDetailResponse)
    def retry_job(job_id: str, db: Session = Depends(get_db)) -> JobDetailResponse:
        job = db.get(ProductionJob, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found.")
        if job.state != JobState.FAILED.value:
            raise HTTPException(
                status_code=409,
                detail=f"Only FAILED jobs can be retried (current state: {job.state}).",
            )
        runner.run_job(db, job)
        return _serialize_job_detail(job)

    @app.post("/api/jobs/{job_id}/approve", response_model=JobDetailResponse)
    def approve_job(
        job_id: str, payload: JobApprovalRequest, db: Session = Depends(get_db)
    ) -> JobDetailResponse:
        job = db.get(ProductionJob, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found.")
        if job.state != JobState.READY_FOR_REVIEW.value:
            raise HTTPException(
                status_code=409,
                detail=f"Job must be READY_FOR_REVIEW to approve (current: {job.state}).",
            )
        job.approval_status = "approved"
        job.approved_by = payload.reviewer
        job.approval_notes = payload.notes
        JobStateMachine.transition(job, JobState.APPROVED, f"Approved by {payload.reviewer}")
        return _serialize_job_detail(job)

    @app.post("/api/jobs/{job_id}/reject", response_model=JobDetailResponse)
    def reject_job(
        job_id: str, payload: JobApprovalRequest, db: Session = Depends(get_db)
    ) -> JobDetailResponse:
        job = db.get(ProductionJob, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found.")
        if job.state != JobState.READY_FOR_REVIEW.value:
            raise HTTPException(
                status_code=409,
                detail=f"Job must be READY_FOR_REVIEW to reject (current: {job.state}).",
            )
        job.approval_status = "rejected"
        job.approved_by = payload.reviewer
        job.approval_notes = payload.notes
        JobStateMachine.transition(job, JobState.REJECTED, f"Rejected by {payload.reviewer}")
        return _serialize_job_detail(job)

    @app.post("/api/jobs/{job_id}/publish")
    def publish_job(
        job_id: str,
        payload: PublishRequest,
        db: Session = Depends(get_db),
        _: None = Depends(require_studio_admin),
    ) -> Dict[str, Any]:
        job = db.get(ProductionJob, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found.")
        try:
            record = publisher.publish(
                db=db,
                job=job,
                platform=payload.platform,
                execute_live_api=payload.execute_live_api,
                made_for_kids=payload.made_for_kids,
                synthetic_media_disclosed=payload.synthetic_media_disclosed,
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {
            "id": record.id,
            "job_id": record.job_id,
            "platform": record.platform,
            "status": record.status,
            "external_post_id": record.external_post_id,
            "content_hash": record.content_hash,
            "made_for_kids": record.made_for_kids,
            "synthetic_media_disclosed": record.synthetic_media_disclosed,
            "error_message": record.error_message,
            "metadata": json.loads(record.metadata_json or "{}"),
        }

    @app.get("/api/jobs/{job_id}/provenance")
    def get_job_provenance(job_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
        job = db.get(ProductionJob, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found.")
        items = (
            db.query(AssetProvenance)
            .filter(AssetProvenance.job_id == job_id)
            .order_by(AssetProvenance.created_at.asc())
            .all()
        )
        return {
            "job_id": job_id,
            "count": len(items),
            "items": [
                {
                    "id": i.id,
                    "asset_type": i.asset_type,
                    "file_path": i.file_path,
                    "sha256": i.sha256,
                    "provider_name": i.provider_name,
                    "model_id": i.model_id,
                    "license_name": i.license_name,
                    "commercial_use_allowed": i.commercial_use_allowed,
                    "attribution_required": i.attribution_required,
                    "is_fallback": i.is_fallback,
                    "notes": i.notes,
                }
                for i in items
            ],
        }

    @app.get("/api/jobs/{job_id}/video")
    def stream_job_video(
        job_id: str, download: bool = Query(default=False), db: Session = Depends(get_db)
    ):
        job = db.get(ProductionJob, job_id)
        if not job or not job.output_video_path or not Path(job.output_video_path).exists():
            raise HTTPException(status_code=404, detail="Rendered video not found.")
        filename = f"{job.id}.mp4" if download else None
        return FileResponse(job.output_video_path, media_type="video/mp4", filename=filename)

    @app.get("/api/jobs/{job_id}/thumbnail")
    def get_job_thumbnail(job_id: str, db: Session = Depends(get_db)):
        job = db.get(ProductionJob, job_id)
        if not job or not job.thumbnail_path or not Path(job.thumbnail_path).exists():
            raise HTTPException(status_code=404, detail="Thumbnail not found.")
        return FileResponse(job.thumbnail_path, media_type="image/png")

    @app.get("/api/jobs/{job_id}/contact-sheet")
    def get_job_contact_sheet(job_id: str, db: Session = Depends(get_db)):
        job = db.get(ProductionJob, job_id)
        if not job or not job.contact_sheet_path or not Path(job.contact_sheet_path).exists():
            raise HTTPException(status_code=404, detail="Contact sheet not found.")
        return FileResponse(job.contact_sheet_path, media_type="image/png")

    @app.get("/api/jobs/{job_id}/narration")
    def get_job_narration(job_id: str, db: Session = Depends(get_db)):
        job = db.get(ProductionJob, job_id)
        if not job or not job.narration_wav_path or not Path(job.narration_wav_path).exists():
            raise HTTPException(status_code=404, detail="Narration WAV not found.")
        return FileResponse(job.narration_wav_path, media_type="audio/wav", filename=f"{job.id}_narration.wav")

    @app.get("/api/jobs/{job_id}/captions")
    def get_job_captions(job_id: str, db: Session = Depends(get_db)):
        job = db.get(ProductionJob, job_id)
        if not job or not job.captions_srt_path or not Path(job.captions_srt_path).exists():
            raise HTTPException(status_code=404, detail="Caption SRT not found.")
        return FileResponse(job.captions_srt_path, media_type="text/plain", filename=f"{job.id}_captions.srt")

    @app.get("/api/analytics/summary")
    def analytics_summary(db: Session = Depends(get_db)) -> Dict[str, Any]:
        return analytics_service.get_summary(db)

    @app.get("/api/publish/records")
    def list_publish_records(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
        rows = db.query(PublishRecord).order_by(PublishRecord.created_at.desc()).limit(50).all()
        return [
            {
                "id": r.id,
                "job_id": r.job_id,
                "platform": r.platform,
                "format_type": r.format_type,
                "status": r.status,
                "external_post_id": r.external_post_id,
                "content_hash": r.content_hash,
                "made_for_kids": r.made_for_kids,
                "synthetic_media_disclosed": r.synthetic_media_disclosed,
                "error_message": r.error_message,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]

    @app.get("/api/scheduler/status")
    def scheduler_status(db: Session = Depends(get_db)) -> Dict[str, Any]:
        return scheduler.status(db)

    @app.post("/api/scheduler/toggle")
    def scheduler_toggle(enabled: bool, _: None = Depends(require_studio_admin)) -> Dict[str, Any]:
        return scheduler.toggle(enabled)

    @app.post("/api/scheduler/tick")
    def scheduler_tick(
        force: bool = False,
        db: Session = Depends(get_db),
        _: None = Depends(require_studio_admin),
    ) -> Dict[str, Any]:
        return scheduler.tick(db, force=force)

    # ---------------- Zero-Cost Free Neural Execution Workflow ---------------- #

    free_exec = FreeExecutionManager(settings)

    async def _extract_uploaded_bytes(request: Request, default_name: str) -> tuple[str, bytes]:
        ctype = (request.headers.get("content-type") or "").lower()
        fname = request.headers.get("x-filename") or request.query_params.get("filename") or default_name
        if "application/json" in ctype:
            body = await request.json()
            fname = body.get("filename") or fname
            b64 = body.get("content_base64") or ""
            return str(fname), base64.b64decode(b64)
        return str(fname), await request.body()

    @app.get("/api/free-workflow/quotas")
    def free_workflow_quotas() -> Dict[str, Any]:
        return free_exec.get_quota_and_provider_status()

    @app.post("/api/free-workflow/quotas/hf-pause")
    def toggle_hf_pause(payload: FreeHFPauseToggleRequest) -> Dict[str, Any]:
        return free_exec.set_hf_pause(paused=payload.paused, reason=payload.reason)

    @app.get("/api/free-workflow/jobs")
    def list_free_workflow_jobs(db: Session = Depends(get_db)) -> Dict[str, Any]:
        rows = db.query(FreeNeuralRun).order_by(FreeNeuralRun.created_at.desc()).limit(30).all()
        return {"count": len(rows), "runs": [free_exec.serialize_run(r) for r in rows]}

    @app.post("/api/free-workflow/jobs")
    def create_free_workflow_job(
        payload: FreeNeuralRunCreateRequest, db: Session = Depends(get_db)
    ) -> Dict[str, Any]:
        run = free_exec.create_run(
            db=db,
            title=payload.title,
            premise=payload.premise,
            visual_style=payload.visual_style,
            provider=payload.provider,
            aspect_ratio=payload.aspect_ratio,
            scene_count=payload.scene_count,
            narration_text=payload.narration_text,
        )
        return free_exec.serialize_run(run)

    @app.post("/api/free-workflow/jobs/{run_id}/run-hf")
    def run_free_workflow_hf(run_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
        try:
            run = free_exec.execute_hf_zero_gpu(db, run_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return free_exec.serialize_run(run)

    @app.post("/api/free-workflow/jobs/{run_id}/import-reference-image")
    async def import_free_workflow_ref_image(
        run_id: str, request: Request, db: Session = Depends(get_db)
    ) -> Dict[str, Any]:
        try:
            fname, raw = await _extract_uploaded_bytes(request, "ref_scene_01.png")
            run = free_exec.import_reference_image(db, run_id, fname, raw)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return free_exec.serialize_run(run)

    @app.post("/api/free-workflow/jobs/{run_id}/import-video")
    async def import_free_workflow_video(
        run_id: str, request: Request, db: Session = Depends(get_db)
    ) -> Dict[str, Any]:
        try:
            fname, raw = await _extract_uploaded_bytes(request, "clip_scene_01.mp4")
            run = free_exec.import_neural_video(db, run_id, fname, raw)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return free_exec.serialize_run(run)

    @app.post("/api/free-workflow/jobs/{run_id}/compose")
    def compose_free_workflow_video(
        run_id: str,
        payload: FreeNeuralComposeRequest = FreeNeuralComposeRequest(),
        db: Session = Depends(get_db),
    ) -> Dict[str, Any]:
        try:
            run = free_exec.compose_final_video(
                db=db,
                run_id=run_id,
                target_width=payload.target_width,
                target_height=payload.target_height,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return free_exec.serialize_run(run)

    @app.get("/api/free-workflow/jobs/{run_id}/download/{artifact}")
    def download_free_workflow_artifact(
        run_id: str,
        artifact: str,
        download: bool = Query(default=False),
        db: Session = Depends(get_db),
    ):
        run = db.get(FreeNeuralRun, run_id)
        if not run:
            raise HTTPException(status_code=404, detail="Free neural run not found.")
        mapping = {
            "package_zip": (run.notebook_package_zip_path, "application/zip", f"nexus_free_package_{run_id[:8]}.zip"),
            "kaggle_notebook": (run.kaggle_notebook_path, "application/x-ipynb+json", f"nexus_kaggle_480p_{run_id[:8]}.ipynb"),
            "colab_notebook": (run.colab_notebook_path, "application/x-ipynb+json", f"nexus_colab_480p_{run_id[:8]}.ipynb"),
            "prompt_bundle": (run.prompt_bundle_path, "application/json", f"prompts_{run_id[:8]}.json"),
            "ref_image": (run.ref_image_path, "image/png", f"ref_{run_id[:8]}.png"),
            "raw_video": (run.imported_video_path, "video/mp4", f"raw_neural_{run_id[:8]}.mp4"),
            "composed_video": (run.composed_video_path, "video/mp4", f"composed_neural_{run_id[:8]}.mp4"),
            "thumbnail": (run.thumbnail_path, "image/png", f"thumb_{run_id[:8]}.png"),
            "captions": (run.captions_srt_path, "text/plain", f"captions_{run_id[:8]}.srt"),
        }
        if artifact not in mapping:
            raise HTTPException(status_code=404, detail=f"Unknown artifact '{artifact}'.")
        path_str, media_type, dl_name = mapping[artifact]
        if not path_str or not Path(path_str).exists():
            raise HTTPException(status_code=404, detail=f"Artifact '{artifact}' not yet generated.")
        return FileResponse(path_str, media_type=media_type, filename=dl_name if download else None)

    # ---------------- Multi-Scene (30-60s) Zero-Cost Story Production ---------------- #

    story_mgr = StoryProductionManager(settings)

    @app.get("/api/stories")
    def list_stories(db: Session = Depends(get_db)) -> Dict[str, Any]:
        rows = (
            db.query(CinematicStoryProject)
            .order_by(CinematicStoryProject.created_at.desc())
            .limit(20)
            .all()
        )
        return {"count": len(rows), "stories": [story_mgr.serialize_project(r) for r in rows]}

    @app.post("/api/stories")
    def create_story(
        payload: CinematicStoryCreateRequest, db: Session = Depends(get_db)
    ) -> Dict[str, Any]:
        try:
            proj = story_mgr.create_project(
                db=db,
                mode=payload.mode,
                visual_style=payload.visual_style,
                provider=payload.provider,
                aspect_ratio=payload.aspect_ratio,
                scene_count=payload.scene_count,
                user_prompt=payload.user_prompt,
                base_seed=payload.base_seed,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return story_mgr.serialize_project(proj)

    @app.get("/api/stories/{project_id}")
    def get_story(project_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
        proj = db.get(CinematicStoryProject, project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Story project not found.")
        return story_mgr.serialize_project(proj)

    @app.post("/api/stories/{project_id}/run")
    @app.post("/api/stories/{project_id}/resume")
    def run_or_resume_story(
        project_id: str,
        payload: CinematicStoryRunRequest = CinematicStoryRunRequest(),
        db: Session = Depends(get_db),
    ) -> Dict[str, Any]:
        try:
            proj = story_mgr.run_pending_scenes(
                db=db,
                project_id=project_id,
                max_scenes_this_batch=payload.max_scenes_this_batch,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return story_mgr.serialize_project(proj)

    @app.post("/api/stories/{project_id}/pause")
    def pause_story(project_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
        try:
            proj = story_mgr.request_pause(db, project_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return story_mgr.serialize_project(proj)

    @app.post("/api/stories/{project_id}/keyframes")
    def generate_story_keyframes(project_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
        try:
            proj = story_mgr.generate_pending_keyframes(db, project_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return story_mgr.serialize_project(proj)

    @app.post("/api/stories/{project_id}/scenes/{scene_index}/regenerate")
    def regenerate_story_scene(
        project_id: str, scene_index: int, db: Session = Depends(get_db)
    ) -> Dict[str, Any]:
        try:
            proj = story_mgr.regenerate_scene(db, project_id, scene_index)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return story_mgr.serialize_project(proj)

    @app.post("/api/stories/{project_id}/scenes/{scene_index}/import-clip")
    async def import_story_scene_clip(
        project_id: str, scene_index: int, request: Request, db: Session = Depends(get_db)
    ) -> Dict[str, Any]:
        try:
            fname, raw = await _extract_uploaded_bytes(request, f"clip_scene_{scene_index:02d}.mp4")
            proj = story_mgr.import_scene_clip(db, project_id, scene_index, fname, raw)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return story_mgr.serialize_project(proj)

    @app.post("/api/stories/{project_id}/compose")
    def compose_story_video(
        project_id: str,
        payload: CinematicStoryComposeRequest = CinematicStoryComposeRequest(),
        db: Session = Depends(get_db),
    ) -> Dict[str, Any]:
        try:
            proj = story_mgr.compose_story(
                db=db,
                project_id=project_id,
                target_width=payload.target_width,
                target_height=payload.target_height,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return story_mgr.serialize_project(proj)

    @app.get("/api/stories/{project_id}/download/{artifact}")
    def download_story_artifact(
        project_id: str,
        artifact: str,
        download: bool = Query(default=False),
        db: Session = Depends(get_db),
    ):
        proj = db.get(CinematicStoryProject, project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Story project not found.")
        mapping = {
            "composed_video": (proj.composed_video_path, "video/mp4", f"story_{project_id[:8]}_final.mp4"),
            "consistency_sheet": (proj.consistency_sheet_path, "image/png", f"consistency_{project_id[:8]}.png"),
            "thumbnail": (proj.thumbnail_path, "image/png", f"thumb_{project_id[:8]}.png"),
            "package_zip": (proj.notebook_package_zip_path, "application/zip", f"story_package_{project_id[:8]}.zip"),
            "captions": (proj.captions_srt_path, "text/plain", f"captions_{project_id[:8]}.srt"),
            "narration": (proj.narration_wav_path, "audio/wav", f"narration_{project_id[:8]}.wav"),
        }
        if artifact not in mapping:
            raise HTTPException(status_code=404, detail=f"Unknown artifact '{artifact}'.")
        path_str, media_type, dl_name = mapping[artifact]
        if not path_str or not Path(path_str).exists():
            raise HTTPException(status_code=404, detail=f"Artifact '{artifact}' not ready.")
        return FileResponse(path_str, media_type=media_type, filename=dl_name if download else None)

    @app.get("/api/stories/{project_id}/scenes/{scene_index}/{kind}")
    def get_story_scene_media(
        project_id: str,
        scene_index: int,
        kind: str,
        db: Session = Depends(get_db),
    ):
        sc = (
            db.query(CinematicSceneCheckpoint)
            .filter(
                CinematicSceneCheckpoint.project_id == project_id,
                CinematicSceneCheckpoint.scene_index == scene_index,
            )
            .first()
        )
        if not sc:
            raise HTTPException(status_code=404, detail="Scene checkpoint not found.")
        lookup = {
            "ref_image": (sc.ref_image_path, "image/png"),
            "last_frame": (sc.last_frame_path, "image/png"),
            "video_clip": (sc.video_clip_path, "video/mp4"),
        }
        if kind not in lookup:
            raise HTTPException(status_code=404, detail="Unknown scene media kind.")
        p, mtype = lookup[kind]
        if not p or not Path(p).exists():
            raise HTTPException(status_code=404, detail=f"Scene {scene_index} {kind} not generated yet.")
        return FileResponse(p, media_type=mtype)

    @app.post("/api/stories/{project_id}/scenes/{scene_index}/review")
    def review_story_scene(
        project_id: str,
        scene_index: int,
        payload: SceneVisualReviewRequest,
        db: Session = Depends(get_db),
    ) -> Dict[str, Any]:
        try:
            proj = story_mgr.review_scene(db, project_id, scene_index, payload.approved, payload.notes)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return story_mgr.serialize_project(proj)

    @app.get("/api/kaggle/status")
    def kaggle_auth_status() -> Dict[str, Any]:
        return story_mgr.kaggle.auth_status()

    @app.post("/api/stories/{project_id}/kaggle/push")
    def push_story_to_kaggle(
        project_id: str,
        payload: KagglePushRequest = KagglePushRequest(),
        db: Session = Depends(get_db),
    ) -> Dict[str, Any]:
        try:
            return story_mgr.push_to_kaggle(db, project_id, kaggle_username=payload.kaggle_username)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/stories/{project_id}/kaggle/status")
    def check_story_kaggle_status(kernel_id: str = Query(...)) -> Dict[str, Any]:
        return story_mgr.kaggle.get_kernel_status(kernel_id)

    @app.post("/api/stories/{project_id}/kaggle/pull")
    def pull_story_kaggle_output(
        project_id: str,
        kernel_id: str = Query(...),
        db: Session = Depends(get_db),
    ) -> Dict[str, Any]:
        try:
            return story_mgr.pull_kaggle_outputs(db, project_id, kernel_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    return app


app = create_app()
