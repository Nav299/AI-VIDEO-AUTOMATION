"""FastAPI router for NEXUS AI Studio Realism & Quality Lab (Voice A/B, Lip-Sync Proof, 12-Dim Inspector, Retries)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from agents.intelligent_film_director import CHANNEL_DIRECTOR_POLICIES
from agents.realism_inspector import RealismInspector
from backend.config import load_settings
from backend.db_models import ChannelProfile, SeriesEpisode
from backend.security_guard import require_studio_admin
from engines.human_voice_engine import (
    LANGUAGE_CHANNEL_ENGINE_SELECTION,
    VOICE_ENGINE_EVALUATION_CATALOG,
    analyze_audio_realism_metrics,
    build_before_after_voice_comparison,
)
from engines.multi_voice_audio import evaluate_lipsync_capability


router = APIRouter(prefix="/api/realism", tags=["realism-quality-lab"])


def _get_db(request: Request):
    with request.app.state.db_manager.session() as db:
        yield db


class VoiceBenchmarkRequest(BaseModel):
    kabir_line: str = "[sigh] Wait... why is your coffee still warm on this table, Meera?"
    meera_line: str = "Because... I came back ten minutes after you walked out."


class VoiceEngineSelectRequest(BaseModel):
    engine_id: str = Field(..., min_length=2, max_length=64)


class SelectiveRegenerateRequest(BaseModel):
    scene_indices: List[int] = Field(default_factory=list)
    reason: str = "manual_realism_repair"


def _load_json_if_exists(path: Optional[Path]) -> Optional[Any]:
    if path and path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def _resolve_proof_asset(up_dir: Path, rel_path: str) -> Path:
    """Resolve Kaggle realism outputs preferring unified final pass (wh_origins_realism_v1) over v2/v1."""
    candidates = [
        up_dir / "wh_origins_realism_v1" / "realism_proof_outputs" / rel_path,
        up_dir / "realism_proof_v2" / "realism_proof_outputs" / rel_path,
        up_dir / "realism_proof_v2" / rel_path,
        up_dir / "realism_proof_v1" / "realism_proof_outputs" / rel_path,
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def _safe_filename(name: str) -> str:
    if not re.match(r"^[A-Za-z0-9_.\-]+$", name or "") or ".." in (name or ""):
        raise HTTPException(status_code=400, detail="Invalid filename.")
    return name


def _media_mime(p: Path) -> str:
    ext = p.suffix.lower()
    if ext == ".wav":
        return "audio/wav"
    if ext == ".mp4":
        return "video/mp4"
    if ext == ".png":
        return "image/png"
    if ext == ".json":
        return "application/json"
    return "application/octet-stream"


@router.get("/overview")
def get_realism_lab_overview(db: Session = Depends(_get_db)) -> Dict[str, Any]:
    """Return voice benchmarks, neural lip-sync proof, 4-channel comparison baselines, and rights audit."""
    settings = load_settings()
    storage = settings.storage_dir
    up_dir = storage / "upgrade_evidence"

    # Load voice A/B local + Kaggle GPU benchmark telemetry if retrieved
    voice_cmp_dir = up_dir / "voice_comparison"
    before_wav = voice_cmp_dir / "before_baseline_piper.wav"
    after_wav = voice_cmp_dir / "after_upgraded_kokoro_expressive.wav"
    gpu_voice_report = _load_json_if_exists(_resolve_proof_asset(up_dir, "voice_benchmark_report.json"))
    lipsync_proof = _load_json_if_exists(_resolve_proof_asset(up_dir, "lipsync_proof_report.json"))
    plates_manifest = _load_json_if_exists(_resolve_proof_asset(up_dir, "video_plates/plates_manifest.json"))

    ls_proof_mp4 = _resolve_proof_asset(up_dir, "lipsync_proof/nexus_2speaker_neural_lipsync_proof.mp4")
    ls_proof_grid = _resolve_proof_asset(up_dir, "lipsync_proof/musetalk_4turn_mouth_grid.png")

    channels = db.query(ChannelProfile).filter(ChannelProfile.slug != "nexus_cinema").order_by(ChannelProfile.name).all()
    channel_pilots: List[Dict[str, Any]] = []
    for ch in channels:
        ep1 = (
            db.query(SeriesEpisode)
            .filter(SeriesEpisode.channel_id == ch.id, SeriesEpisode.episode_number == 1)
            .first()
        )
        ep_dir = storage / "multi_channel" / ch.slug / "ep_01"
        base_mp4 = ep_dir / "baseline_original_1080x1920.mp4"
        if not base_mp4.exists():
            base_mp4 = ep_dir / "pilot_master_original_rollback_1080x1920.mp4"
        cur_mp4 = Path(ep1.pilot_video_path) if ep1 and ep1.pilot_video_path else (ep_dir / "pilot_master_1080x1920.mp4")
        base_wav = ep_dir / "baseline_mixed_master.wav"
        cur_wav = ep_dir / "mixed_master.wav"

        vp = json.loads(ch.voice_preferences_json or "{}")
        rr = _load_json_if_exists(ep_dir / "realism_report.json")
        qr = json.loads(ep1.quality_report_json or "{}") if ep1 and ep1.quality_report_json else {}
        channel_pilots.append({
            "channel_id": ch.id,
            "channel_slug": ch.slug,
            "channel_name": ch.name,
            "episode_id": ep1.id if ep1 else None,
            "episode_title": ep1.title if ep1 else "Ep 1",
            "approval_status": ep1.approval_status if ep1 else "pending",
            "status": ep1.status if ep1 else "PLANNED",
            "selected_voice_engine": vp.get("voice_engine") or LANGUAGE_CHANNEL_ENGINE_SELECTION.get(
                f"{ch.default_language}:{CHANNEL_DIRECTOR_POLICIES.get(ch.slug, {}).get('archetype', 'cinema_drama')}",
                {},
            ).get("local_fast", "kokoro_82m_expressive"),
            "has_baseline_video": base_mp4.exists(),
            "baseline_video_url": f"/api/realism/channel-media/{ch.slug}/baseline_video" if base_mp4.exists() else None,
            "upgraded_video_url": f"/api/episodes/{ep1.id}/pilot/video" if ep1 and cur_mp4.exists() else None,
            "baseline_audio_url": f"/api/realism/channel-media/{ch.slug}/baseline_audio" if base_wav.exists() else None,
            "upgraded_audio_url": f"/api/episodes/{ep1.id}/pilot/audio" if ep1 and cur_wav.exists() else None,
            "contact_sheet_url": f"/api/episodes/{ep1.id}/pilot/contact_sheet" if ep1 and (ep_dir / "pilot_contact_sheet.png").exists() else None,
            "pilot_sha256": ep1.pilot_video_sha256 if ep1 else None,
            "realism_report": rr,
            "quality_summary": {
                "overall_passed": qr.get("overall_passed"),
                "blockers": qr.get("blockers") or [],
            },
            "director_policy": CHANNEL_DIRECTOR_POLICIES.get(ch.slug, {}),
        })

    return {
        "voice_engines": VOICE_ENGINE_EVALUATION_CATALOG,
        "language_routing": LANGUAGE_CHANNEL_ENGINE_SELECTION,
        "local_voice_ab": {
            "before_url": "/api/realism/evidence/voice_before" if before_wav.exists() else None,
            "after_url": "/api/realism/evidence/voice_after" if after_wav.exists() else None,
            "before_metrics": analyze_audio_realism_metrics(before_wav) if before_wav.exists() else None,
            "after_metrics": analyze_audio_realism_metrics(after_wav) if after_wav.exists() else None,
        },
        "gpu_voice_benchmark": gpu_voice_report,
        "gpu_video_plates": plates_manifest,
        "two_speaker_lipsync_proof": {
            "report": lipsync_proof,
            "video_url": "/api/realism/evidence/lipsync_proof_mp4" if ls_proof_mp4.exists() else None,
            "grid_url": "/api/realism/evidence/lipsync_grid_png" if ls_proof_grid.exists() else None,
            "honest_capability": evaluate_lipsync_capability(
                "musetalk" if ls_proof_mp4.exists() else "timed_dialogue",
                gpu_available=ls_proof_mp4.exists(),
            ),
        },
        "channel_pilots": channel_pilots,
        "beyond_reality_paused": False,
        "nexus_cinema_paused": True,
        "active_channels": ["knowledgestream_ai", "origins_uncovered", "wildheart_stories", "beyond_reality"],
        "auto_publish_enabled": settings.auto_publish_enabled,
        "expenditure_inr": 0,
    }


@router.get("/evidence/{asset_key}")
def stream_realism_evidence(asset_key: str):
    settings = load_settings()
    up = settings.storage_dir / "upgrade_evidence"
    lut = {
        "voice_before": up / "voice_comparison" / "before_baseline_piper.wav",
        "voice_after": up / "voice_comparison" / "after_upgraded_kokoro_expressive.wav",
        "lipsync_proof_mp4": _resolve_proof_asset(up, "lipsync_proof/nexus_2speaker_neural_lipsync_proof.mp4"),
        "lipsync_grid_png": _resolve_proof_asset(up, "lipsync_proof/musetalk_4turn_mouth_grid.png"),
    }
    p = lut.get(asset_key)
    if not p or not p.exists():
        raise HTTPException(status_code=404, detail=f"Realism evidence asset '{asset_key}' not generated yet.")
    return FileResponse(str(p), media_type=_media_mime(p))


@router.get("/gpu-audio/{filename}")
def stream_gpu_audio_sample(filename: str):
    fn = _safe_filename(filename)
    settings = load_settings()
    up = settings.storage_dir / "upgrade_evidence"
    p = _resolve_proof_asset(up, f"audio_bench/{fn}")
    if not p.exists():
        raise HTTPException(status_code=404, detail=f"Audio sample '{fn}' not found.")
    return FileResponse(str(p), media_type=_media_mime(p))


@router.get("/channel-media/{channel_slug}/{kind}")
def stream_channel_baseline_media(channel_slug: str, kind: str):
    slug = _safe_filename(channel_slug)
    settings = load_settings()
    ep_dir = settings.storage_dir / "multi_channel" / slug / "ep_01"
    if kind == "baseline_video":
        p = ep_dir / "baseline_original_1080x1920.mp4"
        if not p.exists():
            p = ep_dir / "pilot_master_original_rollback_1080x1920.mp4"
    elif kind == "baseline_audio":
        p = ep_dir / "baseline_mixed_master.wav"
    else:
        raise HTTPException(status_code=404, detail="Unknown channel media kind.")
    if not p.exists():
        raise HTTPException(status_code=404, detail=f"Baseline media missing for {slug}/{kind}.")
    return FileResponse(str(p), media_type=_media_mime(p))


@router.post("/voice-benchmark")
def run_voice_ab_benchmark(payload: VoiceBenchmarkRequest) -> Dict[str, Any]:
    """Generate fresh before-vs-after audio samples locally (Piper raw vs Kokoro Expressive Blend)."""
    settings = load_settings()
    root = settings.storage_dir.parent
    out_dir = settings.storage_dir / "upgrade_evidence" / "voice_comparison"
    res = build_before_after_voice_comparison(
        output_dir=out_dir,
        piper_model_path=root / "models" / "weights" / "piper" / "en_US-ljspeech-medium.onnx",
        kokoro_model_path=root / "models" / "weights" / "kokoro" / "kokoro-v1.0.int8.onnx",
        kokoro_voices_path=root / "models" / "weights" / "kokoro" / "voices-v1.0.bin",
        turns=[
            {"speaker": "kabir", "voice_key": "kabir", "emotion": "vulnerable_tense", "text": payload.kabir_line},
            {"speaker": "meera", "voice_key": "meera", "emotion": "empathetic_soft", "text": payload.meera_line},
        ],
    )
    res["before_url"] = "/api/realism/evidence/voice_before"
    res["after_url"] = "/api/realism/evidence/voice_after"
    return res


@router.post("/channels/{channel_id}/select-voice-engine")
def select_channel_voice_engine(
    channel_id: str,
    payload: VoiceEngineSelectRequest,
    request: Request,
    db: Session = Depends(_get_db),
) -> Dict[str, Any]:
    require_studio_admin(request)
    valid_ids = {v["engine_id"] for v in VOICE_ENGINE_EVALUATION_CATALOG if v.get("commercial_ok")}
    if payload.engine_id not in valid_ids:
        raise HTTPException(status_code=400, detail=f"Engine '{payload.engine_id}' is missing or blocked by commercial license policy.")
    ch = db.query(ChannelProfile).filter(ChannelProfile.id == channel_id).first()
    if not ch:
        raise HTTPException(status_code=404, detail="Channel not found.")
    vp = json.loads(ch.voice_preferences_json or "{}")
    vp["voice_engine"] = payload.engine_id
    ch.voice_preferences_json = json.dumps(vp)
    db.commit()
    return {"channel_id": ch.id, "channel_slug": ch.slug, "selected_voice_engine": payload.engine_id}


@router.post("/episodes/{episode_id}/inspect")
def run_episode_realism_inspection(episode_id: str, db: Session = Depends(_get_db)) -> Dict[str, Any]:
    """Run live 12-dimension RealismInspector on an Episode's current master files."""
    ep = db.query(SeriesEpisode).filter(SeriesEpisode.id == episode_id).first()
    if not ep:
        raise HTTPException(status_code=404, detail="Episode not found.")
    ch = db.query(ChannelProfile).filter(ChannelProfile.id == ep.channel_id).first()
    if not ch:
        raise HTTPException(status_code=404, detail="Channel not found.")
    settings = load_settings()
    ep_dir = settings.storage_dir / "multi_channel" / ch.slug / f"ep_{ep.episode_number:02d}"
    master = Path(ep.pilot_video_path) if ep.pilot_video_path else (ep_dir / "pilot_master_1080x1920.mp4")
    if not master.exists():
        raise HTTPException(status_code=404, detail="Episode video master not generated yet.")

    sp = json.loads(ep.screenplay_json or "{}")
    qr = json.loads(ep.quality_report_json or "{}")
    existing_rr = _load_json_if_exists(ep_dir / "realism_report.json") or {}
    retry_used = int(existing_rr.get("free_compute_retry_budget", {}).get("retries_used", 0))
    ls_rep = existing_rr.get("lipsync_status") or _load_json_if_exists(ep_dir / "lipsync_report.json")
    models_used = qr.get("models_used") or ["Wan-AI/Wan2.2-TI2V-5B-Diffusers", "SG161222/RealVisXL_V4.0"]
    voice_ids = qr.get("voice_ids_used") or ["host_male", "scientist_female"]

    report = RealismInspector.inspect_episode_realism(
        channel_slug=ch.slug,
        episode_dir=ep_dir,
        master_video_path=master,
        screenplay=sp,
        models_used=models_used,
        voice_ids_used=voice_ids,
        native_generation_resolution=existing_rr.get("resolution_disclosure", {}).get("native_generation_resolution", "480x832"),
        lipsync_report=ls_rep,
        retry_count_used=retry_used,
    )
    (ep_dir / "realism_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


@router.post("/episodes/{episode_id}/regenerate-scenes")
def request_selective_scene_regeneration(
    episode_id: str,
    payload: SelectiveRegenerateRequest,
    request: Request,
    db: Session = Depends(_get_db),
) -> Dict[str, Any]:
    """Queue/record selective scene regeneration strictly within free-compute retry budget (no blind full-series rebuild)."""
    require_studio_admin(request)
    ep = db.query(SeriesEpisode).filter(SeriesEpisode.id == episode_id).first()
    if not ep:
        raise HTTPException(status_code=404, detail="Episode not found.")
    ch = db.query(ChannelProfile).filter(ChannelProfile.id == ep.channel_id).first()
    if not ch:
        raise HTTPException(status_code=404, detail="Channel not found.")
    settings = load_settings()
    ep_dir = settings.storage_dir / "multi_channel" / ch.slug / f"ep_{ep.episode_number:02d}"
    rr_path = ep_dir / "realism_report.json"
    existing_rr = _load_json_if_exists(rr_path) or {}
    used = int(existing_rr.get("free_compute_retry_budget", {}).get("retries_used", 0))
    budget = RealismInspector.FREE_COMPUTE_SCENE_RETRY_BUDGET
    if used >= budget:
        raise HTTPException(
            status_code=429,
            detail=f"Free-compute retry budget exhausted ({used}/{budget}). Inspect defective scenes before resetting budget.",
        )

    target_indices = payload.scene_indices or existing_rr.get("free_compute_retry_budget", {}).get("selective_retry_recommended_indices") or [1]
    existing_rr["free_compute_retry_budget"] = {
        "max_retries_per_episode": budget,
        "retries_used": used + 1,
        "retries_remaining": max(0, budget - (used + 1)),
        "last_queued_indices": target_indices,
        "last_reason": payload.reason,
    }
    ep_dir.mkdir(parents=True, exist_ok=True)
    rr_path.write_text(json.dumps(existing_rr, indent=2), encoding="utf-8")

    # Also invalidate approval if a scene retry is queued
    ep.approval_status = "pending_review"
    db.commit()
    return {
        "episode_id": ep.id,
        "channel_slug": ch.slug,
        "queued_scene_indices": target_indices,
        "retry_budget": existing_rr["free_compute_retry_budget"],
        "approval_reset_to": "pending_review",
    }
