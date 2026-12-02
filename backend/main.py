"""FastAPI backend entrypoint for NEXUS AI Studio."""

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from agents.story_brain import compute_story_fingerprint
from analytics.service import AnalyticsService
from backend.config import Settings, load_settings
from backend.database import DatabaseManager
from backend.db_models import AssetProvenance, ProductionJob, PublishRecord
from backend.schemas import (
    JobApprovalRequest,
    JobCreateRequest,
    JobDetailResponse,
    JobSummaryResponse,
    PublishRequest,
)
from backend.state_machine import JobState, JobStateMachine
from engines.hardware_profiler import profile_hardware
from models.registry import load_model_catalog
from publishing.publishers import PublishingOrchestrator
from scheduler.daemon import AutonomousScheduler
from workflows.production_pipeline import ProductionWorkflowRunner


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

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        db_manager.create_tables()
        yield

    app = FastAPI(
        title=settings.app_name,
        version="0.2.0",
        description="Private autonomous animated children's story creation and publishing system.",
        lifespan=lifespan,
    )
    app.state.db_manager = db_manager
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
            rendering_mode="procedural_layered_2d_animation",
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
        job_id: str, payload: PublishRequest, db: Session = Depends(get_db)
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
    def scheduler_toggle(enabled: bool) -> Dict[str, Any]:
        return scheduler.toggle(enabled)

    @app.post("/api/scheduler/tick")
    def scheduler_tick(force: bool = False, db: Session = Depends(get_db)) -> Dict[str, Any]:
        return scheduler.tick(db, force=force)

    return app


app = create_app()
