"""FastAPI router for NEXUS Multi-Channel Studio, Series Memory, Trends, Audio/Music, Benchmarks & YouTube Prep."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from agents.channel_series_engine import (
    MultiChannelSeriesManager,
    serialize_channel,
    serialize_episode,
    serialize_series,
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
    episode_count: int = Field(default=44, ge=30, le=50)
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
        out = []
        for ch in channels:
            data = serialize_channel(ch)
            data["credentials"] = yt.channel_credentials_status(ch)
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
            "horizontal_video": str(pilot_dir / "pilot_companion_1920x1080.mp4") if pilot_dir else None,
            "thumbnail_a": thumbs[0] if len(thumbs) > 0 else None,
            "thumbnail_b": thumbs[1] if len(thumbs) > 1 else None,
            "thumbnail_c": thumbs[2] if len(thumbs) > 2 else None,
            "thumbnail_comparison": str(pilot_dir / "thumbnails" / "thumbnail_comparison.png") if pilot_dir else None,
            "audio": str(pilot_dir / "mixed_master.wav") if pilot_dir else None,
            "captions_srt": str(pilot_dir / "captions_speaker.srt") if pilot_dir else None,
            "contact_sheet": str(pilot_dir / "pilot_contact_sheet.png") if pilot_dir else None,
        }
        target = mapping.get(artifact)
        if not target or not Path(target).exists():
            raise HTTPException(status_code=404, detail=f"Pilot artifact '{artifact}' not available.")
        return FileResponse(target)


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


@router.post("/channels/{channel_id}/publish")
def enqueue_channel_publish(channel_id: str, payload: ChannelPublishPayload, request: Request) -> Dict[str, Any]:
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
    return FileResponse(asset_path)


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
) -> Dict[str, Any]:
    from scheduler.daemon import MultiChannelProductionScheduler

    with _db(request) as db:
        return MultiChannelProductionScheduler(settings=_settings(request)).execute_cycle(
            db,
            force_channel_slug=force_channel_slug,
        )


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
        cred = MultiChannelYouTubeService.channel_credentials_status(ch)
        return {
            "channel": serialize_channel(ch),
            "credentials": cred,
            "snapshots": [serialize_analytics_snapshot(r) for r in rows],
            "recommendations": [
                "Connect per-channel YouTube Analytics OAuth tokens before running performance comparisons — zero synthetic views or revenue are ever generated."
                if not cred["oauth_configured"]
                else "Compare 45s vs 60s retention curves once 5+ private/published episodes report live watch time."
            ],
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
