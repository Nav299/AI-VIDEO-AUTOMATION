"""FastAPI router for NEXUS Multi-Channel Studio, Series Memory, Trends, Audio/Music, Benchmarks & YouTube Prep."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from backend.security_guard import require_studio_admin

from agents.channel_series_engine import (
    MultiChannelSeriesManager,
    compute_episode_media_checksums,
    serialize_channel,
    serialize_episode,
    serialize_series,
    sync_and_invalidate_stale_approval,
)
from agents.dialogue_screenplay_engine import build_dialogue_screenplay
from agents.music_director import MusicDirectorAgent
from agents.quality_factual_gates import evaluate_channel_quality_gates
from agents.trend_intelligence import TrendIntelligenceAgent, serialize_trend
from backend.config import Settings
from backend.db_models import (
    ChannelAnalyticsSnapshot,
    ChannelProfile,
    ChannelPublishJob,
    GpuBenchmarkRun,
    PublishRecord,
    SeriesBible,
    SeriesEpisode,
    TrendSignal,
)
from engines.multi_voice_audio import MultiSpeakerAudioEngine, voice_inventory_status
from publishing.multi_channel_youtube import (
    MultiChannelYouTubeService,
    serialize_analytics_snapshot,
    serialize_publish_job,
)


router = APIRouter(prefix="/api", tags=["multi-channel"])


class ChannelUpdatePayload(BaseModel):
    name: Optional[str] = None
    tagline: Optional[str] = None
    niche: Optional[str] = None
    default_language: Optional[str] = None
    supported_languages: Optional[List[str]] = None
    audience_classification: Optional[str] = None
    made_for_kids_default: Optional[bool] = None
    visual_style_default: Optional[str] = None
    voice_preferences: Optional[Dict[str, Any]] = None
    music_style_default: Optional[str] = None
    publishing_schedule: Optional[Dict[str, Any]] = None
    metadata_defaults: Optional[Dict[str, Any]] = None
    branding: Optional[Dict[str, Any]] = None
    youtube_channel_ref: Optional[str] = None
    daily_quota_limit: Optional[int] = None
    emergency_stopped: Optional[bool] = None


class EmergencyStopPayload(BaseModel):
    stopped: bool = True


class SeasonCreatePayload(BaseModel):
    episode_count: int = Field(default=50, ge=30, le=50)
    season_number: int = Field(default=1, ge=1)
    title: Optional[str] = None


class EpisodePatchPayload(BaseModel):
    title: Optional[str] = None
    summary: Optional[str] = None
    cliffhanger: Optional[str] = None
    target_duration_seconds: Optional[int] = Field(default=None, ge=45, le=180)
    screenplay: Optional[Dict[str, Any]] = None


class GenerateScriptPayload(BaseModel):
    target_duration_seconds: Optional[int] = Field(default=None, ge=45, le=180)
    language: Optional[str] = None
    use_live_llm: bool = True


class ApproveEpisodePayload(BaseModel):
    approved: bool = True
    approved_by: str = "Human Studio Producer"
    notes: str = ""
    expected_video_sha256: Optional[str] = None


class TrendRefreshPayload(BaseModel):
    channel_id: Optional[str] = None
    region: str = "IN"


class LicenseAuditPayload(BaseModel):
    models_used: List[str] = Field(default_factory=list)
    voice_ids_used: List[str] = Field(default_factory=list)
    execution_providers_used: List[str] = Field(default_factory=list)
    track_restriction: str = "any_platform"
    track_commercial_ok: bool = True


class ChannelPublishPayload(BaseModel):
    target_channel_slug: str
    episode_id: Optional[str] = None
    story_project_id: Optional[str] = None
    title: str
    description: str = ""
    content_hash: str = ""
    video_path: Optional[str] = None
    playlist_name: str = "Season 1"
    scheduled_for: Optional[str] = None
    privacy_status: str = "private"
    execute_live_private_test: bool = False
    licensing_cleared: bool = False
    human_approved: bool = False
    attribution_footer: str = ""


class BenchmarkCreatePayload(BaseModel):
    provider: str
    model_id: str
    optimization_profile: str
    native_resolution: str
    inference_seconds: float
    load_seconds: float = 0.0
    peak_vram_gb: float = 0.0
    host_ram_free_gb: Optional[float] = None
    queue_delay_seconds: float = 0.0
    consistency_rating: str = "verified"
    motion_rating: str = "verified"
    failure_rate: float = 0.0
    free_quota_note: str = ""
    cost_inr: float = 0.0
    sample_video_path: Optional[str] = None
    license_name: str = "Apache-2.0"
    commercial_ok: bool = True
    notes: str = ""


class OAuthWizardStartPayload(BaseModel):
    client_id: Optional[str] = None
    client_secret: Optional[str] = None
    client_secret_json: Optional[str] = None
    redirect_uri: str = "http://127.0.0.1:8000/api/youtube/oauth/callback"


class ResumableInitPayload(BaseModel):
    target_channel_slug: str
    title: str
    description: str = ""
    tags: List[str] = Field(default_factory=list)
    category_id: str = "22"
    playlist_name: str = "Season 1"
    scheduled_for: Optional[str] = None
    privacy_status: str = "private"
    made_for_kids: bool = False
    contains_synthetic_media: bool = True
    file_name: str
    file_size_bytes: int = Field(gt=0)
    content_type: str = "video/mp4"
    content_hash: str = ""
    human_approved: bool = False
    licensing_cleared: bool = False
    approved_by: str = ""


class ResumableCompletePayload(BaseModel):
    external_video_id: str
    notes: str = ""


class PublishJobMetadataPatchPayload(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[List[str]] = None
    category_id: Optional[str] = None
    playlist_name: Optional[str] = None
    scheduled_for: Optional[str] = None
    made_for_kids: Optional[bool] = None
    contains_synthetic_media: Optional[bool] = None
    privacy_status: Optional[str] = None
    sync_youtube: bool = False


class MetaOAuthStartPayload(BaseModel):
    app_id: Optional[str] = None
    app_secret: Optional[str] = None
    config_id: Optional[str] = None
    redirect_uri: str = "http://127.0.0.1:8000/api/meta/oauth/callback"


class MetaSelectAssetsPayload(BaseModel):
    page_id: str
    ig_user_id: Optional[str] = None


class MetaStageReelPayload(BaseModel):
    target_channel_slug: str
    platform: str
    caption: str = ""
    video_path: Optional[str] = None
    content_hash: str = ""
    thumb_offset_ms: int = 1000
    share_to_feed: bool = True
    track_restriction: str = "any_platform"
    human_approved: bool = False
    licensing_cleared: bool = False
    execute_live_publish: bool = False


def _db(request: Request):
    return request.app.state.db_manager.SessionLocal()


def _settings(request: Request) -> Settings:
    return request.app.state.settings


@router.get("/channels")
def list_channels(request: Request) -> Dict[str, Any]:
    with _db(request) as db:
        mgr = MultiChannelSeriesManager()
        mgr.seed_default_channels_and_seasons(db, default_episodes_per_season=44)
        channels = db.query(ChannelProfile).order_by(ChannelProfile.created_at).all()
        yt = MultiChannelYouTubeService(_settings(request))
        from publishing.meta_oauth_wizard import MetaOAuthWizard

        meta_wiz = MetaOAuthWizard(_settings(request))
        out = []
        for ch in channels:
            data = serialize_channel(ch)
            data["credentials"] = yt.channel_credentials_status(ch)
            data["meta_credentials"] = meta_wiz.connection_status(ch)
            data["series_count"] = db.query(SeriesBible).filter(SeriesBible.channel_id == ch.id).count()
            data["episodes_planned"] = db.query(SeriesEpisode).filter(SeriesEpisode.channel_id == ch.id).count()
            data["episodes_ready"] = (
                db.query(SeriesEpisode)
                .filter(SeriesEpisode.channel_id == ch.id, SeriesEpisode.pilot_video_path.isnot(None))
                .count()
            )
            out.append(data)
        return {"channels": out, "global_auto_publish_enabled": _settings(request).auto_publish_enabled}


@router.patch("/channels/{channel_id}")
def patch_channel(channel_id: str, payload: ChannelUpdatePayload, request: Request) -> Dict[str, Any]:
    with _db(request) as db:
        mgr = MultiChannelSeriesManager()
        try:
            ch = mgr.update_channel(db, channel_id, payload.model_dump(exclude_unset=True))
            return serialize_channel(ch)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))


@router.post("/channels/{channel_id}/emergency-stop")
def toggle_channel_emergency_stop(channel_id: str, payload: EmergencyStopPayload, request: Request) -> Dict[str, Any]:
    with _db(request) as db:
        mgr = MultiChannelSeriesManager()
        try:
            ch = mgr.update_channel(db, channel_id, {"emergency_stopped": payload.stopped})
            return serialize_channel(ch)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))


@router.get("/channels/{channel_id}/series")
def get_channel_series(channel_id: str, request: Request) -> Dict[str, Any]:
    with _db(request) as db:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Channel not found.")
        series_list = db.query(SeriesBible).filter(SeriesBible.channel_id == channel_id).order_by(SeriesBible.season_number).all()
        episodes = (
            db.query(SeriesEpisode)
            .filter(SeriesEpisode.channel_id == channel_id)
            .order_by(SeriesEpisode.episode_number)
            .all()
        )
        for ep_item in episodes:
            sync_and_invalidate_stale_approval(db, ep_item)
        return {
            "channel": serialize_channel(ch),
            "series": [serialize_series(s) for s in series_list],
            "episodes": [serialize_episode(e) for e in episodes],
        }


@router.post("/channels/{channel_id}/seasons")
def create_season(channel_id: str, payload: SeasonCreatePayload, request: Request) -> Dict[str, Any]:
    with _db(request) as db:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Channel not found.")
        mgr = MultiChannelSeriesManager()
        sr = mgr.create_proposed_season(
            db, ch, episode_count=payload.episode_count, season_number=payload.season_number, custom_title=payload.title
        )
        db.commit()
        return serialize_series(sr)


@router.patch("/episodes/{episode_id}")
def patch_episode(episode_id: str, payload: EpisodePatchPayload, request: Request) -> Dict[str, Any]:
    with _db(request) as db:
        ep = db.get(SeriesEpisode, episode_id)
        if not ep:
            raise HTTPException(status_code=404, detail="Episode not found.")
        if payload.title is not None:
            ep.title = payload.title[:200]
        if payload.summary is not None:
            ep.summary = payload.summary
        if payload.cliffhanger is not None:
            ep.cliffhanger = payload.cliffhanger
        if payload.target_duration_seconds is not None:
            ep.target_duration_seconds = payload.target_duration_seconds
        if payload.screenplay is not None:
            ep.screenplay_json = json.dumps(payload.screenplay)
            if ep.status == "OUTLINE_ONLY":
                ep.status = "SCRIPT_READY"
        db.commit()
        db.refresh(ep)
        return serialize_episode(ep)


@router.post("/episodes/{episode_id}/generate-script")
def generate_episode_script(episode_id: str, payload: GenerateScriptPayload, request: Request) -> Dict[str, Any]:
    with _db(request) as db:
        ep = db.get(SeriesEpisode, episode_id)
        if not ep:
            raise HTTPException(status_code=404, detail="Episode not found.")
        ch = db.get(ChannelProfile, ep.channel_id)
        sr = db.get(SeriesBible, ep.series_id)
        if not ch or not sr:
            raise HTTPException(status_code=404, detail="Parent channel or series not found.")

        dur = payload.target_duration_seconds or ep.target_duration_seconds or 45
        lang = payload.language or ch.default_language or "en"
        chars = json.loads(sr.character_registry_json or "[]")
        locs = json.loads(sr.locations_json or "[]")
        prev_ep = (
            db.query(SeriesEpisode)
            .filter(SeriesEpisode.series_id == sr.id, SeriesEpisode.episode_number == ep.episode_number - 1)
            .first()
            if ep.episode_number > 1
            else None
        )
        prev_sum = f"{prev_ep.title}: {prev_ep.summary}" if prev_ep else ""
        try:
            screenplay = build_dialogue_screenplay(
                channel_slug=ch.slug,
                channel_name=ch.name,
                visual_style=ch.visual_style_default,
                episode_title=ep.title,
                premise=ep.summary,
                characters=chars,
                locations=locs,
                target_duration_seconds=dur,
                language=lang,
                use_live_llm=payload.use_live_llm,
                seed_root=5100 + ep.episode_number * 50,
                episode_number=ep.episode_number,
                previous_episode_summary=prev_sum,
                series_memory=json.loads(sr.story_bible_json or "{}"),
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

        mgr = MultiChannelSeriesManager()
        continuity = mgr.validate_episode_continuity(db, sr, ep, screenplay)
        screenplay["continuity_check"] = continuity
        ep.screenplay_json = json.dumps(screenplay)
        ep.target_duration_seconds = screenplay["target_duration_seconds"]
        ep.status = "SCRIPT_READY"
        db.commit()
        db.refresh(ep)
        return serialize_episode(ep)


@router.post("/episodes/{episode_id}/approve")
def approve_episode(episode_id: str, payload: ApproveEpisodePayload, request: Request) -> Dict[str, Any]:
    with _db(request) as db:
        ep = db.get(SeriesEpisode, episode_id)
        if not ep:
            raise HTTPException(status_code=404, detail="Episode not found.")
        sync_and_invalidate_stale_approval(db, ep)
        if payload.approved:
            qr = json.loads(ep.quality_report_json or "{}")
            checks = compute_episode_media_checksums(ep)
            if not checks["video_exists"] or not checks["current_video_sha256"]:
                raise HTTPException(status_code=400, detail="DEFECTIVE_OR_MISSING_MEDIA: Rendered pilot video does not exist on disk.")
            if checks["is_defective"]:
                blockers = qr.get("blockers") or [f"Episode status is '{ep.status}'"]
                raise HTTPException(status_code=400, detail=f"DEFECTIVE_EPISODE_BLOCKED: {'; '.join(str(b) for b in blockers)}")
            if payload.expected_video_sha256 and payload.expected_video_sha256 != checks["current_video_sha256"]:
                raise HTTPException(
                    status_code=409,
                    detail=f"CHECKSUM_MISMATCH: Previewed video hash {payload.expected_video_sha256[:12]} differs from current revision {checks['current_video_sha256'][:12]}. Refresh preview before approving.",
                )
            if ep.pilot_video_sha256 and ep.pilot_video_sha256 != checks["current_video_sha256"]:
                raise HTTPException(
                    status_code=409,
                    detail="CHECKSUM_MISMATCH: Video bytes on disk differ from recorded pilot_video_sha256. Re-validate before approval.",
                )
            ep.pilot_video_sha256 = checks["current_video_sha256"]
            qr["approved_video_sha256"] = checks["current_video_sha256"]
            qr["approved_audio_sha256"] = checks["current_audio_sha256"]
            qr["approved_media_bundle_sha256"] = checks["media_bundle_sha256"]
            ep.quality_report_json = json.dumps(qr)
        ep.approval_status = "approved" if payload.approved else "rejected"
        ep.approved_by = payload.approved_by
        ep.approval_notes = payload.notes
        if payload.approved and ep.pilot_video_path:
            ep.status = "APPROVED"
        elif not payload.approved:
            ep.status = "REJECTED"
        db.commit()
        db.refresh(ep)
        return serialize_episode(ep)


@router.get("/episodes/{episode_id}/pilot/{artifact}")
def download_episode_pilot_artifact(episode_id: str, artifact: str, request: Request):
    with _db(request) as db:
        ep = db.get(SeriesEpisode, episode_id)
        if not ep:
            raise HTTPException(status_code=404, detail="Episode not found.")
        thumbs = json.loads(ep.thumbnail_paths_json or "[]")
        pilot_dir = Path(ep.pilot_video_path).parent if ep.pilot_video_path else None
        mapping = {
            "video": ep.pilot_video_path,
            "horizontal_video": str(
                next(
                    (
                        p
                        for p in (
                            pilot_dir / "pilot_companion_1920x1080.mp4",
                            pilot_dir / "the_future_of_education_starts_here_1920x1080.mp4",
                        )
                        if p.exists()
                    ),
                    pilot_dir / "pilot_companion_1920x1080.mp4",
                )
            )
            if pilot_dir
            else None,
            "thumbnail_a": thumbs[0] if len(thumbs) > 0 else None,
            "thumbnail_b": thumbs[1] if len(thumbs) > 1 else None,
            "thumbnail_c": thumbs[2] if len(thumbs) > 2 else None,
            "thumbnail_comparison": str(pilot_dir / "thumbnails" / "thumbnail_comparison.png") if pilot_dir else None,
            "audio": str(pilot_dir / "mixed_master.wav") if pilot_dir else None,
            "captions_srt": str(pilot_dir / "captions_speaker.srt") if pilot_dir else None,
            "contact_sheet": str(
                next(
                    (
                        p
                        for p in (
                            pilot_dir / "pilot_contact_sheet.png",
                            pilot_dir / "flagship_contact_sheet.png",
                        )
                        if p.exists()
                    ),
                    pilot_dir / "pilot_contact_sheet.png",
                )
            )
            if pilot_dir
            else None,
        }
        target = mapping.get(artifact)
        if not target or not Path(target).exists():
            raise HTTPException(status_code=404, detail=f"Pilot artifact '{artifact}' not available.")
        sync_and_invalidate_stale_approval(db, ep)
        return FileResponse(target, headers={"Cache-Control": "no-store, no-cache, must-revalidate"})


@router.get("/trends")
def list_trends(channel_id: Optional[str] = None, request: Request = None) -> Dict[str, Any]:
    with _db(request) as db:
        q = db.query(TrendSignal)
        if channel_id:
            q = q.filter(TrendSignal.channel_id == channel_id)
        rows = q.order_by(TrendSignal.priority_score.desc(), TrendSignal.retrieved_at.desc()).limit(60).all()
        return {"trends": [serialize_trend(r) for r in rows]}


@router.post("/trends/refresh")
def refresh_trends(payload: TrendRefreshPayload, request: Request) -> Dict[str, Any]:
    with _db(request) as db:
        agent = TrendIntelligenceAgent()
        try:
            return agent.refresh_trends_for_channel(db, channel_id=payload.channel_id, region=payload.region)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))


@router.get("/audio/voices-and-lipsync")
def get_audio_and_lipsync_status() -> Dict[str, Any]:
    return voice_inventory_status()


@router.get("/audio/dialogue-sample")
def get_or_build_human_dialogue_sample(request: Request) -> Dict[str, Any]:
    out_dir = _settings(request).storage_dir / "multi_channel_pilots" / "dialogue_test"
    return MultiSpeakerAudioEngine().build_realistic_human_dialogue_sample(out_dir)


@router.get("/music/recommendations")
def get_music_recommendations(channel_slug: str = "wildheart_stories", mood: str = "warm", request: Request = None) -> Dict[str, Any]:
    with _db(request) as db:
        return MusicDirectorAgent().recommend_for_channel(db, channel_slug=channel_slug, mood=mood)


@router.post("/license-audit")
def run_license_audit(payload: LicenseAuditPayload) -> Dict[str, Any]:
    return MusicDirectorAgent.audit_project_licensing(
        models_used=payload.models_used,
        voice_ids_used=payload.voice_ids_used,
        execution_providers_used=payload.execution_providers_used,
        track_restriction=payload.track_restriction,
        track_commercial_ok=payload.track_commercial_ok,
    )


@router.get("/benchmarks/gpu")
def list_gpu_benchmarks(request: Request) -> Dict[str, Any]:
    with _db(request) as db:
        rows = db.query(GpuBenchmarkRun).order_by(GpuBenchmarkRun.created_at.desc()).all()
        return {
            "benchmarks": [
                {
                    "id": r.id,
                    "provider": r.provider,
                    "model_id": r.model_id,
                    "optimization_profile": r.optimization_profile,
                    "native_resolution": r.native_resolution,
                    "inference_seconds": r.inference_seconds,
                    "load_seconds": r.load_seconds,
                    "peak_vram_gb": r.peak_vram_gb,
                    "host_ram_free_gb": r.host_ram_free_gb,
                    "queue_delay_seconds": r.queue_delay_seconds,
                    "consistency_rating": r.consistency_rating,
                    "motion_rating": r.motion_rating,
                    "failure_rate": r.failure_rate,
                    "free_quota_note": r.free_quota_note,
                    "cost_inr": r.cost_inr,
                    "sample_video_path": r.sample_video_path,
                    "license_name": r.license_name,
                    "commercial_ok": r.commercial_ok,
                    "notes": r.notes,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ]
        }


@router.post("/benchmarks/gpu")
def record_gpu_benchmark(payload: BenchmarkCreatePayload, request: Request) -> Dict[str, Any]:
    with _db(request) as db:
        row = GpuBenchmarkRun(id=str(uuid.uuid4()), **payload.model_dump())
        db.add(row)
        db.commit()
        return {"id": row.id, "recorded": True}


@router.get("/publish-jobs")
def list_all_publish_jobs(request: Request, limit: int = Query(default=50, ge=1, le=200)) -> Dict[str, Any]:
    with _db(request) as db:
        rows = (
            db.query(ChannelPublishJob)
            .order_by(ChannelPublishJob.created_at.desc())
            .limit(limit)
            .all()
        )
        return {"publish_jobs": [serialize_publish_job(r) for r in rows]}


@router.get("/channels/{channel_id}/publish-jobs")
def list_channel_publish_jobs(channel_id: str, request: Request) -> Dict[str, Any]:
    with _db(request) as db:
        rows = (
            db.query(ChannelPublishJob)
            .filter(ChannelPublishJob.channel_id == channel_id)
            .order_by(ChannelPublishJob.created_at.desc())
            .all()
        )
        return {"publish_jobs": [serialize_publish_job(r) for r in rows]}


@router.post("/channels/{channel_id}/resumable-upload/init")
def init_channel_resumable_upload(
    channel_id: str,
    payload: ResumableInitPayload,
    request: Request,
    _: None = Depends(require_studio_admin),
) -> Dict[str, Any]:
    with _db(request) as db:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Channel not found.")
        svc = MultiChannelYouTubeService(_settings(request))
        try:
            res = svc.init_resumable_upload(
                db=db,
                channel=ch,
                target_channel_slug=payload.target_channel_slug,
                title=payload.title,
                description=payload.description,
                tags=payload.tags,
                category_id=payload.category_id,
                playlist_name=payload.playlist_name,
                scheduled_for=payload.scheduled_for,
                privacy_status=payload.privacy_status,
                made_for_kids=payload.made_for_kids,
                contains_synthetic_media=payload.contains_synthetic_media,
                file_name=payload.file_name,
                file_size_bytes=payload.file_size_bytes,
                content_type=payload.content_type,
                content_hash=payload.content_hash,
                human_approved=payload.human_approved,
                licensing_cleared=payload.licensing_cleared,
                approved_by=payload.approved_by,
                browser_origin=request.headers.get("origin"),
            )
            return res
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put("/publish-jobs/{job_id}/chunk")
async def upload_publish_job_chunk(
    job_id: str,
    request: Request,
    start_byte: int = Query(ge=0),
    total_bytes: int = Query(gt=0),
    _: None = Depends(require_studio_admin),
) -> Dict[str, Any]:
    raw = await request.body()
    with _db(request) as db:
        job = db.get(ChannelPublishJob, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Publish job not found.")
        svc = MultiChannelYouTubeService(_settings(request))
        try:
            return svc.upload_resumable_chunk(
                db=db,
                job=job,
                chunk_bytes=raw,
                start_byte=start_byte,
                total_bytes=total_bytes,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/publish-jobs/{job_id}/complete")
def complete_publish_job_resumable(
    job_id: str,
    payload: ResumableCompletePayload,
    request: Request,
    _: None = Depends(require_studio_admin),
) -> Dict[str, Any]:
    with _db(request) as db:
        job = db.get(ChannelPublishJob, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Publish job not found.")
        svc = MultiChannelYouTubeService(_settings(request))
        try:
            updated = svc.complete_resumable_upload(db=db, job=job, external_video_id=payload.external_video_id, notes=payload.notes)
            return serialize_publish_job(updated)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/publish-jobs/{job_id}/thumbnail")
async def upload_publish_job_thumbnail(
    job_id: str,
    request: Request,
    _: None = Depends(require_studio_admin),
) -> Dict[str, Any]:
    raw = await request.body()
    ctype = request.headers.get("content-type") or "image/jpeg"
    with _db(request) as db:
        job = db.get(ChannelPublishJob, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Publish job not found.")
        ch = db.get(ChannelProfile, job.channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Parent channel not found.")
        svc = MultiChannelYouTubeService(_settings(request))
        try:
            return svc.set_video_thumbnail(db=db, channel=ch, job=job, image_bytes=raw, content_type=ctype)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/publish-jobs/{job_id}/captions")
async def upload_publish_job_captions(
    job_id: str,
    request: Request,
    language: str = Query(default="en"),
    name: Optional[str] = Query(default=None),
    _: None = Depends(require_studio_admin),
) -> Dict[str, Any]:
    import tempfile

    raw = await request.body()
    if not raw:
        raise HTTPException(status_code=400, detail="SRT subtitle payload is empty.")
    with _db(request) as db:
        job = db.get(ChannelPublishJob, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Publish job not found.")
        ch = db.get(ChannelProfile, job.channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Parent channel not found.")
        svc = MultiChannelYouTubeService(_settings(request))
        try:
            with tempfile.NamedTemporaryFile(suffix=".srt", delete=False) as tf:
                tf.write(raw)
                tmp_srt = Path(tf.name)
            try:
                return svc.upload_video_captions(
                    db=db,
                    channel=ch,
                    job=job,
                    language=language,
                    srt_path=tmp_srt,
                    name=name,
                )
            finally:
                tmp_srt.unlink(missing_ok=True)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch("/publish-jobs/{job_id}/metadata")
def patch_publish_job_metadata(
    job_id: str,
    payload: PublishJobMetadataPatchPayload,
    request: Request,
    _: None = Depends(require_studio_admin),
) -> Dict[str, Any]:
    with _db(request) as db:
        job = db.get(ChannelPublishJob, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Publish job not found.")
        ch = db.get(ChannelProfile, job.channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Parent channel not found.")
        svc = MultiChannelYouTubeService(_settings(request))
        try:
            updated = svc.update_publish_job_metadata(
                db=db,
                channel=ch,
                job=job,
                title=payload.title,
                description=payload.description,
                tags=payload.tags,
                category_id=payload.category_id,
                playlist_name=payload.playlist_name,
                scheduled_for=payload.scheduled_for,
                made_for_kids=payload.made_for_kids,
                contains_synthetic_media=payload.contains_synthetic_media,
                privacy_status=payload.privacy_status,
                sync_youtube=payload.sync_youtube,
            )
            return serialize_publish_job(updated)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/channels/{channel_id}/publish")
def enqueue_channel_publish(
    channel_id: str,
    payload: ChannelPublishPayload,
    request: Request,
    _: None = Depends(require_studio_admin),
) -> Dict[str, Any]:
    with _db(request) as db:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Channel not found.")
        svc = MultiChannelYouTubeService(_settings(request))
        job = svc.enqueue_channel_upload(
            db=db,
            channel=ch,
            target_channel_slug=payload.target_channel_slug,
            title=payload.title,
            description=payload.description,
            content_hash=payload.content_hash,
            video_path=payload.video_path,
            episode_id=payload.episode_id,
            story_project_id=payload.story_project_id,
            playlist_name=payload.playlist_name,
            scheduled_for=payload.scheduled_for,
            privacy_status=payload.privacy_status,
            execute_live_private_test=payload.execute_live_private_test,
            licensing_cleared=payload.licensing_cleared,
            human_approved=payload.human_approved,
            attribution_footer=payload.attribution_footer,
        )
        return serialize_publish_job(job)


@router.get("/channels/branding-kits")
def get_all_channel_branding_kits(request: Request) -> Dict[str, Any]:
    with _db(request) as db:
        mgr = MultiChannelSeriesManager()
        mgr.seed_default_channels_and_seasons(db, default_episodes_per_season=44)
        channels = db.query(ChannelProfile).order_by(ChannelProfile.created_at).all()
        svc = MultiChannelYouTubeService(_settings(request))
        kits = [svc.generate_channel_branding_kit(db, ch) for ch in channels]
        return {"branding_kits": kits}


@router.get("/channels/{channel_id}/verify-identity")
def verify_channel_youtube_identity(channel_id: str, request: Request) -> Dict[str, Any]:
    with _db(request) as db:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Channel not found.")
        return MultiChannelYouTubeService(_settings(request)).verify_channel_identity(ch)


@router.get("/channels/branding-assets/{slug}/{asset_kind}")
def get_channel_branding_asset(slug: str, asset_kind: str):
    if asset_kind not in {"logo", "banner"}:
        raise HTTPException(status_code=400, detail="asset_kind must be 'logo' or 'banner'.")
    safe_slug = "".join(c for c in slug if c.isalnum() or c == "_")
    asset_path = Path(__file__).resolve().parent.parent / "assets" / "branding" / f"{safe_slug}_{asset_kind}.png"
    if not asset_path.exists():
        raise HTTPException(status_code=404, detail="Branding asset not generated yet.")
    return FileResponse(asset_path, headers={"Cache-Control": "no-store, no-cache, must-revalidate"})


@router.get("/oauth-setup-guide")
def get_oauth_setup_guide() -> Dict[str, Any]:
    guide_path = Path(__file__).resolve().parent.parent / "documentation" / "YOUTUBE_OAUTH_SETUP.md"
    if not guide_path.exists():
        raise HTTPException(status_code=404, detail="OAuth setup guide missing.")
    return {"path": str(guide_path), "markdown": guide_path.read_text(encoding="utf-8")}


@router.get("/scheduler/multi-channel/plan")
def get_multi_channel_scheduler_plan(request: Request) -> Dict[str, Any]:
    from scheduler.daemon import MultiChannelProductionScheduler

    with _db(request) as db:
        return MultiChannelProductionScheduler(settings=_settings(request)).plan_next_batch(db)


@router.post("/scheduler/multi-channel/execute")
def execute_multi_channel_scheduler_cycle(
    request: Request,
    force_channel_slug: Optional[str] = Query(default=None),
    _: None = Depends(require_studio_admin),
) -> Dict[str, Any]:
    from scheduler.daemon import MultiChannelProductionScheduler

    with _db(request) as db:
        return MultiChannelProductionScheduler(settings=_settings(request)).execute_cycle(
            db,
            force_channel_slug=force_channel_slug,
        )


@router.get("/scheduler/multi-channel/periodic-status")
def get_periodic_scheduler_status(request: Request) -> Dict[str, Any]:
    runner = getattr(request.app.state, "mc_periodic_runner", None)
    if runner is None:
        return {"enabled": False, "running": False, "execution_mode": "unavailable"}
    return runner.status()


@router.post("/scheduler/multi-channel/periodic-toggle")
async def toggle_periodic_scheduler(
    request: Request,
    enabled: bool = Query(...),
    interval_seconds: Optional[int] = Query(default=None),
    _: None = Depends(require_studio_admin),
) -> Dict[str, Any]:
    runner = getattr(request.app.state, "mc_periodic_runner", None)
    if runner is None:
        raise HTTPException(status_code=503, detail="Periodic runner not initialized.")
    if interval_seconds is not None:
        runner.interval_seconds = max(1, int(interval_seconds))
    if enabled:
        await runner.start(request.app.state.db_manager)
    else:
        await runner.stop()
    return runner.status()


@router.get("/channels/{channel_id}/oauth/status")
def get_channel_oauth_status(channel_id: str, request: Request) -> Dict[str, Any]:
    with _db(request) as db:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Channel not found.")
        return MultiChannelYouTubeService(_settings(request)).channel_credentials_status(ch)


@router.post("/channels/{channel_id}/oauth/start")
def start_channel_oauth_wizard(
    channel_id: str,
    payload: OAuthWizardStartPayload,
    request: Request,
    _: None = Depends(require_studio_admin),
) -> Dict[str, Any]:
    with _db(request) as db:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Channel not found.")
        svc = MultiChannelYouTubeService(_settings(request))
        try:
            return svc.oauth_wizard.start_authorization(
                channel=ch,
                client_id=payload.client_id,
                client_secret=payload.client_secret,
                client_secret_json=payload.client_secret_json,
                redirect_uri=payload.redirect_uri,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/youtube/oauth/callback", response_class=HTMLResponse)
def youtube_oauth_loopback_callback(
    request: Request,
    state: str = Query(default=""),
    code: str = Query(default=""),
    error: str = Query(default=""),
) -> HTMLResponse:
    if error:
        return HTMLResponse(
            status_code=400,
            content=f"<html><body style='font-family:sans-serif;padding:24px;background:#0b1120;color:#fca5a5'><h2>YouTube Authorization Cancelled / Error</h2><p>{error}</p></body></html>",
        )
    if not code or not state:
        return HTMLResponse(
            status_code=400,
            content="<html><body style='font-family:sans-serif;padding:24px;background:#0b1120;color:#fca5a5'><h2>Missing OAuth code or state.</h2></body></html>",
        )
    with _db(request) as db:
        svc = MultiChannelYouTubeService(_settings(request))
        try:
            res = svc.oauth_wizard.complete_callback(db=db, code=code, state=state)
            return HTMLResponse(
                content=(
                    "<html><body style='font-family:sans-serif;padding:28px;background:#0b1120;color:#e2e8f0'>"
                    f"<h2 style='color:#34d399'>YouTube Connected: {res['channel_slug']}</h2>"
                    f"<p>Verified Channel: <strong>{res['verified_channel_title']}</strong> ({res.get('verified_channel_handle') or 'no-handle'}, <code>{res['verified_channel_id']}</code>)</p>"
                    "<p>Tokens stored locally in your isolated channel vault. You can close this window and refresh the NEXUS Dashboard.</p>"
                    "</body></html>"
                )
            )
        except Exception as exc:
            return HTMLResponse(
                status_code=400,
                content=f"<html><body style='font-family:sans-serif;padding:24px;background:#0b1120;color:#fca5a5'><h2>OAuth Verification Failed</h2><p>{exc}</p></body></html>",
            )


@router.post("/channels/{channel_id}/oauth/refresh")
def refresh_channel_oauth_token(
    channel_id: str,
    request: Request,
    _: None = Depends(require_studio_admin),
) -> Dict[str, Any]:
    with _db(request) as db:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Channel not found.")
        return MultiChannelYouTubeService(_settings(request)).oauth_wizard.refresh_channel_token(ch)


@router.delete("/channels/{channel_id}/oauth/disconnect")
def disconnect_channel_oauth(
    channel_id: str,
    request: Request,
    _: None = Depends(require_studio_admin),
) -> Dict[str, Any]:
    with _db(request) as db:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Channel not found.")
        return MultiChannelYouTubeService(_settings(request)).oauth_wizard.disconnect_channel(ch)


@router.get("/channels/{channel_id}/meta/oauth/status")
def get_channel_meta_oauth_status(channel_id: str, request: Request) -> Dict[str, Any]:
    from publishing.meta_oauth_wizard import MetaOAuthWizard

    with _db(request) as db:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Channel not found.")
        return MetaOAuthWizard(_settings(request)).connection_status(ch)


@router.post("/channels/{channel_id}/meta/oauth/start")
def start_channel_meta_oauth(
    channel_id: str,
    payload: MetaOAuthStartPayload,
    request: Request,
    _: None = Depends(require_studio_admin),
) -> Dict[str, Any]:
    from publishing.meta_oauth_wizard import MetaOAuthWizard

    with _db(request) as db:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Channel not found.")
        try:
            return MetaOAuthWizard(_settings(request)).start_authorization(
                channel=ch,
                app_id=payload.app_id,
                app_secret=payload.app_secret,
                config_id=payload.config_id,
                redirect_uri=payload.redirect_uri,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/meta/oauth/callback", response_class=HTMLResponse)
def meta_oauth_loopback_callback(
    request: Request,
    state: str = Query(default=""),
    code: str = Query(default=""),
    error: str = Query(default=""),
    error_description: str = Query(default=""),
) -> HTMLResponse:
    import html as _html
    from publishing.meta_oauth_wizard import MetaOAuthWizard

    if error:
        msg = _html.escape(error_description or error)
        return HTMLResponse(
            status_code=400,
            content=f"<html><body style='font-family:sans-serif;padding:24px;background:#0b1120;color:#fca5a5'><h2>Meta Authorization Cancelled / Error</h2><p>{msg}</p></body></html>",
        )
    if not code or not state:
        return HTMLResponse(
            status_code=400,
            content="<html><body style='font-family:sans-serif;padding:24px;background:#0b1120;color:#fca5a5'><h2>Missing Meta OAuth code or state.</h2></body></html>",
        )
    with _db(request) as db:
        try:
            res = MetaOAuthWizard(_settings(request)).complete_callback(db=db, code=code, state=state)
            slug_s = _html.escape(str(res["channel_slug"]))
            count_s = len(res.get("discovered_accounts") or [])
            return HTMLResponse(
                content=(
                    "<html><body style='font-family:sans-serif;padding:28px;background:#0b1120;color:#e2e8f0'>"
                    f"<h2 style='color:#34d399'>Meta Business Login Connected: {slug_s}</h2>"
                    f"<p>Discovered <strong>{count_s}</strong> Facebook Page / Instagram Professional account mapping(s) in isolated vault.</p>"
                    "<p>You can close this window and select your target Page / Instagram account in NEXUS Dashboard.</p>"
                    "</body></html>"
                )
            )
        except Exception as exc:
            return HTMLResponse(
                status_code=400,
                content=f"<html><body style='font-family:sans-serif;padding:24px;background:#0b1120;color:#fca5a5'><h2>Meta OAuth Failed</h2><p>{_html.escape(str(exc))}</p></body></html>",
            )


@router.get("/channels/{channel_id}/meta/accounts")
def discover_channel_meta_accounts(channel_id: str, request: Request) -> Dict[str, Any]:
    from publishing.meta_oauth_wizard import MetaOAuthWizard

    with _db(request) as db:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Channel not found.")
        return MetaOAuthWizard(_settings(request)).discover_accounts(ch)


@router.post("/channels/{channel_id}/meta/select-assets")
def bind_channel_meta_assets(
    channel_id: str,
    payload: MetaSelectAssetsPayload,
    request: Request,
    _: None = Depends(require_studio_admin),
) -> Dict[str, Any]:
    from publishing.meta_oauth_wizard import MetaOAuthWizard

    with _db(request) as db:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Channel not found.")
        try:
            return MetaOAuthWizard(_settings(request)).select_bound_assets(
                db=db, channel=ch, page_id=payload.page_id, ig_user_id=payload.ig_user_id
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/channels/{channel_id}/meta/oauth/disconnect")
def disconnect_channel_meta_oauth(
    channel_id: str,
    request: Request,
    _: None = Depends(require_studio_admin),
) -> Dict[str, Any]:
    from publishing.meta_oauth_wizard import MetaOAuthWizard

    with _db(request) as db:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Channel not found.")
        return MetaOAuthWizard(_settings(request)).disconnect_channel(ch)


@router.post("/channels/{channel_id}/meta/stage-reel")
def stage_channel_meta_reel(
    channel_id: str,
    payload: MetaStageReelPayload,
    request: Request,
    _: None = Depends(require_studio_admin),
) -> Dict[str, Any]:
    from publishing.multi_channel_meta import MultiChannelMetaService

    with _db(request) as db:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Channel not found.")
        try:
            return MultiChannelMetaService(_settings(request)).stage_or_publish_reel(
                db=db,
                channel=ch,
                target_channel_slug=payload.target_channel_slug,
                platform=payload.platform,
                caption=payload.caption,
                video_path=payload.video_path,
                content_hash=payload.content_hash,
                thumb_offset_ms=payload.thumb_offset_ms,
                share_to_feed=payload.share_to_feed,
                track_restriction=payload.track_restriction,
                human_approved=payload.human_approved,
                licensing_cleared=payload.licensing_cleared,
                execute_live_publish=payload.execute_live_publish,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/meta/data-deletion")
async def meta_user_data_deletion_callback(request: Request) -> Dict[str, Any]:
    from urllib.parse import parse_qs
    from publishing.meta_oauth_wizard import MetaOAuthWizard

    raw_body = (await request.body()).decode("utf-8", errors="ignore")
    signed_req = ""
    ctype = (request.headers.get("content-type") or "").lower()
    if "application/json" in ctype:
        try:
            signed_req = str((json.loads(raw_body) if raw_body else {}).get("signed_request") or "")
        except Exception:
            signed_req = ""
    else:
        parsed = parse_qs(raw_body)
        if parsed.get("signed_request"):
            signed_req = str(parsed["signed_request"][0] or "")
    if not signed_req:
        raise HTTPException(status_code=400, detail="signed_request is required.")
    try:
        base_url = str(request.base_url).rstrip("/")
        return MetaOAuthWizard(_settings(request)).handle_data_deletion_callback(signed_req, base_url=base_url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/channels/{channel_id}/meta/publish-records")
def list_channel_meta_publish_records(channel_id: str, request: Request) -> Dict[str, Any]:
    with _db(request) as db:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Channel not found.")
        rows = (
            db.query(PublishRecord)
            .filter(PublishRecord.platform.in_(["facebook", "instagram"]))
            .order_by(PublishRecord.created_at.desc())
            .limit(100)
            .all()
        )
        items = []
        for r in rows:
            meta = {}
            try:
                meta = json.loads(r.metadata_json or "{}")
            except Exception:
                meta = {}
            if meta.get("channel_slug") != ch.slug and not str(r.content_hash or "").startswith(f"{r.platform}:{ch.slug}:"):
                continue
            items.append(
                {
                    "id": r.id,
                    "platform": r.platform,
                    "format_type": r.format_type,
                    "status": r.status,
                    "external_post_id": r.external_post_id,
                    "content_hash": r.content_hash,
                    "error_message": r.error_message,
                    "caption": meta.get("caption", ""),
                    "bound_page_id": meta.get("bound_page_id"),
                    "bound_ig_user_id": meta.get("bound_ig_user_id"),
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
            )
        return {"records": items[:30]}


@router.get("/meta/deletion-status")
def meta_deletion_status(request: Request, code: str = Query(...)) -> Dict[str, Any]:
    from publishing.meta_oauth_wizard import MetaOAuthWizard

    wiz = MetaOAuthWizard(_settings(request))
    if not wiz.deletions_path.exists():
        raise HTTPException(status_code=404, detail="Deletion confirmation code not found.")
    data = json.loads(wiz.deletions_path.read_text(encoding="utf-8"))
    if code not in data:
        raise HTTPException(status_code=404, detail="Deletion confirmation code not found.")
    return {"confirmation_code": code, **data[code]}


@router.get("/production/capacity")
def get_production_capacity_estimate() -> Dict[str, Any]:
    """Return realistic daily/weekly production capacity grounded in measured Kaggle T4x2 & local timings."""
    return {
        "strict_budget_inr": 0,
        "free_gpu_quotas": {
            "kaggle_free_t4x2_weekly_hours": 30.0,
            "kaggle_max_concurrent_gpu_sessions": 2,
            "kaggle_max_single_session_hours": 12.0,
            "huggingface_zerogpu_tier": "burst_supplement_only",
        },
        "measured_generation_speeds_9_scenes_45s": {
            "knowledgestream_ai_local_ffmpeg": {
                "episode_runtime_minutes": 1.2,
                "daily_sustainable_episodes": 12,
                "gpu_hours_used": 0.0,
            },
            "ltx_video_0_9_5_t4_fp16": {
                "seconds_per_clip_measured": "132.04s - 146.72s",
                "minutes_per_9_scene_episode_with_setup": 24.0,
                "weekly_capacity_within_30h_quota_episodes": 75,
                "recommended_daily_mix_episodes": "2-3 episodes/day (1.0 hr/day GPU) across Cinema/Origins/Beyond",
            },
            "wan2_2_ti2v_5b_int8_t4": {
                "seconds_per_clip_measured": "587.0s - 588.5s",
                "minutes_per_9_scene_episode_with_setup": 92.0,
                "weekly_capacity_if_dedicated_episodes": 19,
                "recommended_daily_mix_episodes": "1 episode every 2 days (or 3-4/week) for WildHeart Tales",
            },
        },
        "sustainable_weekly_initial_queue": {
            "total_episodes_per_week": 14,
            "breakdown": {
                "knowledgestream_ai": "4/week (local 3D + FFmpeg/UI, 0 GPU hrs)",
                "nexus_cinema": "0/week (TEMPORARILY PAUSED — animal canon & existing assets preserved)",
                "origins_uncovered": "3/week (LTX-Video-0.9.5 / hybrid 3D, ~1.2 GPU hrs/week)",
                "beyond_reality": "3/week (LTX-Video-0.9.5 / hybrid 3D, ~1.2 GPU hrs/week)",
                "wildheart_stories": "2/week (Wan2.2-TI2V-5B INT8 / hybrid 3D, ~3.1 GPU hrs/week)",
            },
            "total_weekly_kaggle_gpu_hours_estimated": 6.3,
            "safety_margin_within_30h_quota_hours": 23.7,
        },
        "youtube_api_limits_and_ypp_policy": {
            "videos_insert_daily_bucket_calls": 100,
            "videos_insert_cost_units_per_call": 1,
            "general_data_api_daily_quota_units": 10000,
            "unverified_app_private_lock_status": "Lifted by YouTube for standard privacyStatus uploads (NEXUS keeps NEXUS_AUTO_PUBLISH_ENABLED=false locally until explicit approval).",
            "api_compliance_audit_required_when": "Requesting quota increases (>100 uploads/day) or when contacted by YouTube API Services.",
            "testing_mode_refresh_token_expiry_days": 7,
            "ypp_eligibility_long_form": "1,000 subscribers + 4,000 valid public watch hours (12 months)",
            "ypp_eligibility_shorts": "1,000 subscribers + 10,000,000 valid public Shorts views (90 days)",
            "synthetic_media_disclosure_required": True,
            "inauthentic_content_rule": "Mass templated automation without human-directed originality risks YPP rejection; human review & bespoke scripts enforced.",
        },
    }


@router.get("/channels/{channel_id}/analytics")
def get_channel_analytics(channel_id: str, request: Request) -> Dict[str, Any]:
    with _db(request) as db:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Channel not found.")
        rows = (
            db.query(ChannelAnalyticsSnapshot)
            .filter(ChannelAnalyticsSnapshot.channel_id == channel_id)
            .order_by(ChannelAnalyticsSnapshot.fetched_at.desc())
            .limit(20)
            .all()
        )
        cred = MultiChannelYouTubeService(_settings(request)).channel_credentials_status(ch)
        recs = [
            "Connect per-channel YouTube OAuth via the Connection Wizard before running performance comparisons — zero synthetic views or revenue are ever generated."
        ]
        if cred["oauth_configured"]:
            latest_breakdown = json.loads(rows[0].traffic_sources_json or "{}") if rows else {}
            recs = latest_breakdown.get("data_driven_recommendations") or [
                "OAuth connected! Click 'Check Live YT Analytics' to fetch verified views, retention, watch time & episode comparisons."
            ]
        return {
            "channel": serialize_channel(ch),
            "credentials": cred,
            "snapshots": [serialize_analytics_snapshot(r) for r in rows],
            "recommendations": recs,
        }


@router.post("/channels/{channel_id}/analytics/refresh")
def refresh_channel_analytics(channel_id: str, request: Request) -> Dict[str, Any]:
    with _db(request) as db:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Channel not found.")
        svc = MultiChannelYouTubeService(_settings(request))
        snap = svc.fetch_channel_analytics(db, ch)
        return serialize_analytics_snapshot(snap)


@router.post("/channels/{channel_id}/frequency")
def configure_channel_weekly_frequency(
    channel_id: str,
    weekly_target_videos: int = Query(...),
    ready_buffer_target: Optional[int] = Query(default=None),
    request: Request = None,
    _: None = Depends(require_studio_admin),
) -> Dict[str, Any]:
    with _db(request) as db:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Channel not found.")
        try:
            sched = MultiChannelSeriesManager.update_weekly_frequency(db, ch, weekly_target_videos, ready_buffer_target)
            return {"channel_slug": ch.slug, "publishing_schedule": sched}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/channels/{channel_id}/frequency/recommendation")
def get_channel_frequency_recommendation(channel_id: str, request: Request) -> Dict[str, Any]:
    with _db(request) as db:
        ch = db.get(ChannelProfile, channel_id)
        if not ch:
            raise HTTPException(status_code=404, detail="Channel not found.")
        latest = (
            db.query(ChannelAnalyticsSnapshot)
            .filter(ChannelAnalyticsSnapshot.channel_id == channel_id)
            .order_by(ChannelAnalyticsSnapshot.fetched_at.desc())
            .first()
        )
        return MultiChannelSeriesManager.recommend_adaptive_frequency(db, ch, latest)


@router.get("/channels/language-profiles/preview")
def preview_future_telugu_channel_profiles(request: Request) -> Dict[str, Any]:
    with _db(request) as db:
        mgr = MultiChannelSeriesManager()
        mgr.seed_default_channels_and_seasons(db)
        return {
            "active_channel_count": db.query(ChannelProfile).count(),
            "future_telugu_blueprints": mgr.get_telugu_channel_blueprints(db),
        }


@router.post("/episodes/{episode_id}/localize-mla")
def localize_episode_en_te_and_export_mla(
    episode_id: str,
    request: Request,
    languages: Optional[str] = Query(default=None),
    _: None = Depends(require_studio_admin),
) -> Dict[str, Any]:
    from publishing.localization_mla import export_episode_localization_and_mla

    with _db(request) as db:
        ep = db.get(SeriesEpisode, episode_id)
        if not ep:
            raise HTTPException(status_code=404, detail="Episode not found.")
        ch = db.get(ChannelProfile, ep.channel_id)
        sr = db.get(SeriesBible, ep.series_id)
        langs = (
            [x.strip().lower() for x in languages.split(",") if x.strip()]
            if languages
            else json.loads((ch.supported_languages_json if ch else None) or '["en", "te", "hi"]')
        )
        return export_episode_localization_and_mla(_settings(request), ch, sr, ep, languages=langs)


@router.post("/episodes/{episode_id}/instagram-prepare")
def prepare_episode_instagram_reel(
    episode_id: str,
    request: Request,
    track_restriction: str = Query(default="any_platform"),
    _: None = Depends(require_studio_admin),
) -> Dict[str, Any]:
    from publishing.instagram_reels import InstagramReelsPrepService

    with _db(request) as db:
        ep = db.get(SeriesEpisode, episode_id)
        if not ep:
            raise HTTPException(status_code=404, detail="Episode not found.")
        ch = db.get(ChannelProfile, ep.channel_id)
        return InstagramReelsPrepService.prepare_reel_package(
            db=db,
            channel=ch,
            episode=ep,
            storage_dir=_settings(request).storage_dir,
            track_restriction=track_restriction,
        )


@router.post("/episodes/{episode_id}/character-packs")
def build_episode_character_packs(
    episode_id: str,
    request: Request,
    _: None = Depends(require_studio_admin),
) -> Dict[str, Any]:
    from engines.character_consistency import CharacterConsistencyManager

    with _db(request) as db:
        ep = db.get(SeriesEpisode, episode_id)
        if not ep:
            raise HTTPException(status_code=404, detail="Episode not found.")
        ch = db.get(ChannelProfile, ep.channel_id)
        sr = db.get(SeriesBible, ep.series_id)
        chars = json.loads((sr.character_registry_json if sr else "[]") or "[]")
        mgr = CharacterConsistencyManager(_settings(request).storage_dir)
        ep_dir = _settings(request).storage_dir / "multi_channel" / ch.slug / f"ep_{ep.episode_number:02d}"
        portrait_cands = sorted(ep_dir.glob("*.png"))
        src = portrait_cands[0] if portrait_cands else None
        packs = [mgr.build_character_reference_pack(ch.slug, c, src) for c in chars]
        return {"channel_slug": ch.slug, "character_packs": packs}


@router.get("/pilot-review-wall", response_class=HTMLResponse)
def get_four_channel_pilot_review_wall(request: Request) -> HTMLResponse:
    """Interactive 4-channel Episode 1 video review wall, YouTube Studio setup checklist & copy helper."""
    import html as _html

    priority = ("knowledgestream_ai", "nexus_cinema", "origins_uncovered", "wildheart_stories")
    with _db(request) as db:
        svc = MultiChannelYouTubeService(_settings(request))
        cards: List[str] = []
        for slug in priority:
            ch = db.query(ChannelProfile).filter(ChannelProfile.slug == slug).first()
            if not ch:
                continue
            eps = (
                db.query(SeriesEpisode)
                .filter(SeriesEpisode.channel_id == ch.id, SeriesEpisode.episode_number == 1, SeriesEpisode.status == "PILOT_READY")
                .all()
            )
            for ep in eps:
                kit = svc.generate_channel_branding_kit(db, ch)
                st = svc.channel_credentials_status(ch)
                qr = json.loads(ep.quality_report_json or "{}")
                lic = (qr.get("checks") or {}).get("licensing") or {}
                dur = ((qr.get("checks") or {}).get("duration") or {}).get("actual_seconds") or qr.get("duration_seconds") or ep.target_duration_seconds or 45
                uc_id = ch.youtube_channel_ref
                studio_img_url = f"https://studio.youtube.com/channel/{uc_id}/editing/images"
                studio_info_url = f"https://studio.youtube.com/channel/{uc_id}/editing/details"
                desc_text = kit.get("editable_description_template") or ""
                kw_text = ", ".join(kit.get("keywords") or [])
                pl_text = " | ".join(kit.get("playlists") or [])
                logo_file = Path(kit["logo_png"])
                banner_file = Path(kit["banner_png"])
                attr_footer = lic.get("attribution_footer") or "None required (Apache-2.0 / CC0 / MIT)"
                kids_flag = "Yes — Made for Kids" if ch.made_for_kids_default else "No — General Audience"
                cards.append(
                    f"""
                    <section class="card" data-ep-id="{_html.escape(ep.id)}" data-sha="{_html.escape(ep.pilot_video_sha256 or '')}">
                      <div class="hdr">
                        <div>
                          <h2>{_html.escape(ch.name)} <span class="hdl">{_html.escape(st.get('verified_channel_handle') or kit.get('youtube_handle') or '')}</span></h2>
                          <div class="sub">Channel ID: <code>{_html.escape(uc_id)}</code> • Audience: <strong>{_html.escape(kids_flag)}</strong></div>
                        </div>
                        <span class="badge {'ok' if ep.approval_status == 'approved' else 'warn'}" id="app-{_html.escape(ep.id)}">{_html.escape(ep.approval_status.upper())}</span>
                      </div>
                      <h3>Ep 1: {_html.escape(ep.title)} ({dur}s)</h3>
                      <div class="media-grid">
                        <video controls preload="none" poster="/api/episodes/{_html.escape(ep.id)}/pilot/thumbnail_a">
                          <source src="/api/episodes/{_html.escape(ep.id)}/pilot/video" type="video/mp4" />
                        </video>
                        <div class="thumbs">
                          <img src="/api/episodes/{_html.escape(ep.id)}/pilot/thumbnail_a" alt="Thumb A" />
                          <img src="/api/channels/branding-assets/{_html.escape(ch.slug)}/logo" alt="Logo 1024x1024" />
                          <img src="/api/channels/branding-assets/{_html.escape(ch.slug)}/banner" alt="Banner 2560x1440" />
                        </div>
                      </div>
                      <div class="meta">
                        <div><strong>Video SHA-256:</strong> <code>{_html.escape((ep.pilot_video_sha256 or '')[:24])}...</code> • <strong>Rights:</strong> Commercial Cleared • <strong>Attribution:</strong> {_html.escape(attr_footer)}</div>
                        <div><strong>Playlists:</strong> {_html.escape(pl_text)}</div>
                        <div><strong>Logo File:</strong> <code>{_html.escape(str(logo_file))}</code></div>
                        <div><strong>Banner File:</strong> <code>{_html.escape(str(banner_file))}</code></div>
                      </div>
                      <div class="copy-box">
                        <label>Channel Description (YouTube Studio -&gt; Customization -&gt; Basic info)</label>
                        <textarea readonly id="desc-{_html.escape(ch.slug)}">{_html.escape(desc_text)}</textarea>
                        <label>Channel Keywords (YouTube Studio -&gt; Settings -&gt; Channel -&gt; Basic info)</label>
                        <input readonly id="kw-{_html.escape(ch.slug)}" value="{_html.escape(kw_text)}" />
                      </div>
                      <div class="actions">
                        <a class="btn" href="{_html.escape(studio_img_url)}" target="_blank" rel="noopener">Open Studio Branding (Logo/Banner)</a>
                        <a class="btn" href="{_html.escape(studio_info_url)}" target="_blank" rel="noopener">Open Studio Basic Info (Description)</a>
                        <button type="button" onclick="copyEl('desc-{_html.escape(ch.slug)}')">Copy Description</button>
                        <button type="button" onclick="copyEl('kw-{_html.escape(ch.slug)}')">Copy Keywords</button>
                        <button type="button" class="approve" onclick="approveEp('{_html.escape(ep.id)}', '{_html.escape(ep.pilot_video_sha256 or '')}')">Approve Ep 1</button>
                      </div>
                    </section>
                    """
                )
    body_html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>NEXUS AI Studio — 4-Channel Episode 1 Review &amp; Launch Console</title>
<style>
  body {{ margin:0; font-family: system-ui, -apple-system, Segoe UI, sans-serif; background:#070d1a; color:#e2e8f0; padding:20px; }}
  h1 {{ margin:0 0 6px; font-size:1.35rem; }}
  .topbar {{ display:flex; flex-wrap:wrap; gap:10px; justify-content:space-between; align-items:center; padding:14px 16px; background:#0f172a; border:1px solid #1e293b; border-radius:12px; margin-bottom:16px; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(460px, 1fr)); gap:16px; }}
  .card {{ background:#0b1426; border:1px solid #1e3a5f; border-radius:12px; padding:14px; display:flex; flex-direction:column; gap:10px; }}
  .hdr {{ display:flex; justify-content:space-between; align-items:flex-start; gap:8px; }}
  h2 {{ margin:0; font-size:1.05rem; }}
  h3 {{ margin:0; font-size:0.92rem; color:#93c5fd; }}
  .hdl {{ color:#34d399; font-size:0.88rem; font-weight:600; }}
  .sub {{ font-size:0.75rem; color:#94a3b8; margin-top:2px; }}
  .badge {{ padding:3px 9px; border-radius:999px; font-size:0.72rem; font-weight:700; }}
  .badge.ok {{ background:#065f46; color:#a7f3d0; }}
  .badge.warn {{ background:#78350f; color:#fde68a; }}
  .media-grid {{ display:grid; grid-template-columns:220px 1fr; gap:10px; align-items:start; }}
  video {{ width:220px; height:391px; border-radius:10px; background:#000; object-fit:cover; }}
  .thumbs {{ display:flex; flex-direction:column; gap:8px; }}
  .thumbs img {{ width:100%; max-height:124px; object-fit:contain; border-radius:8px; border:1px solid #1e293b; background:#020617; }}
  .meta {{ font-size:0.74rem; color:#cbd5e1; display:flex; flex-direction:column; gap:3px; background:#081020; padding:8px; border-radius:8px; }}
  .copy-box {{ display:flex; flex-direction:column; gap:5px; font-size:0.74rem; color:#94a3b8; }}
  textarea, input {{ background:#020617; color:#e2e8f0; border:1px solid #334155; border-radius:6px; padding:6px; font-size:0.75rem; width:100%; box-sizing:border-box; }}
  textarea {{ min-height:68px; resize:vertical; }}
  .actions {{ display:flex; flex-wrap:wrap; gap:6px; }}
  .btn, button {{ background:#1d4ed8; color:#fff; border:none; border-radius:7px; padding:7px 10px; font-size:0.74rem; text-decoration:none; cursor:pointer; font-weight:600; }}
  button.approve {{ background:#059669; }}
  .btn.alt {{ background:#334155; }}
</style>
</head>
<body>
  <div class="topbar">
    <div>
      <h1>NEXUS AI Studio — 4-Channel Episode 1 Review &amp; YouTube Setup Wall</h1>
      <div class="sub">Global Auto-Publish: <strong>DISABLED (Private Test Only)</strong> • Active Channels: <strong>4 (KnowledgeStream AI, Origins Uncovered, WildHeart Tales, Beyond Reality Studio)</strong> • NEXUS Cinema: <strong>PAUSED (Assets Preserved)</strong> • Strict ₹0 Policy</div>
    </div>
    <div class="actions">
      <a class="btn alt" href="http://127.0.0.1:3000" target="_blank" rel="noopener">Open Full NEXUS Dashboard</a>
      <a class="btn" href="https://console.cloud.google.com/apis/credentials/consent?project=nexus-ai-studio-516618" target="_blank" rel="noopener">Open Google Cloud OAuth Consent Screen</a>
    </div>
  </div>
  <div id="status-msg" class="sub" style="margin-bottom:10px;color:#38bdf8;"></div>
  <div class="grid">{''.join(cards)}</div>
<script>
async function copyEl(id) {{
  const el = document.getElementById(id);
  el.select();
  await navigator.clipboard.writeText(el.value);
  document.getElementById('status-msg').textContent = 'Copied ' + id + ' to clipboard.';
}}
async function approveEp(epId, expectedSha) {{
  const tokRes = await fetch('/api/security/session-token');
  const tok = (await tokRes.json()).admin_token;
  const res = await fetch('/api/episodes/' + epId + '/approve', {{
    method: 'POST',
    headers: {{ 'Content-Type': 'application/json', 'X-Nexus-Admin-Token': tok }},
    body: JSON.stringify({{ approved: true, approved_by: 'Naveen Roman', expected_video_sha256: expectedSha, notes: 'Approved via 4-Channel Review Wall' }})
  }});
  const data = await res.json();
  if (res.ok) {{
    const b = document.getElementById('app-' + epId);
    b.textContent = 'APPROVED';
    b.className = 'badge ok';
    document.getElementById('status-msg').textContent = 'Approved episode ' + epId + ' cleanly (ready for private upload testing).';
  }} else {{
    document.getElementById('status-msg').textContent = 'Approval failed: ' + (data.detail || JSON.stringify(data));
  }}
}}
</script>
</body>
</html>"""
    return HTMLResponse(content=body_html, headers={"Cache-Control": "no-store"})
