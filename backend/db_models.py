"""SQLAlchemy ORM models for production jobs, provenance, publishing, and analytics."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


class ProductionJob(Base):
    """Persistent record of an animated children's story production job."""

    __tablename__ = "production_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(200), default="Untitled Story")
    mode: Mapped[str] = mapped_column(String(32), default="autonomous")  # autonomous | user_prompt
    language: Mapped[str] = mapped_column(String(10), default="en")  # en | te | hi
    target_format: Mapped[str] = mapped_column(String(32), default="youtube_short")
    user_prompt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    state: Mapped[str] = mapped_column(String(32), default="CREATED", index=True)
    state_history_json: Mapped[str] = mapped_column(Text, default="[]")

    story_plan_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    safety_report_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    render_manifest_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    output_video_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    thumbnail_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    contact_sheet_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    narration_wav_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    captions_srt_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    content_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    story_fingerprint: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    visual_style: Mapped[str] = mapped_column(String(64), default="2d_layered_animation")
    render_quality: Mapped[str] = mapped_column(String(32), default="draft_540x960")
    rendering_mode: Mapped[str] = mapped_column(
        String(64), default="procedural_layered_2d_animation"
    )
    generation_logs_json: Mapped[str] = mapped_column(Text, default="[]")

    approval_status: Mapped[str] = mapped_column(String(32), default="pending")
    approved_by: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    approval_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    provenance_items: Mapped[list["AssetProvenance"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )
    publish_records: Mapped[list["PublishRecord"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )


class AssetProvenance(Base):
    """Tracks provenance, model origin, and licensing for every generated asset."""

    __tablename__ = "asset_provenance"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    job_id: Mapped[str] = mapped_column(ForeignKey("production_jobs.id"), index=True)
    asset_type: Mapped[str] = mapped_column(String(32))
    file_path: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(String(64))
    provider_name: Mapped[str] = mapped_column(String(100))
    model_id: Mapped[str] = mapped_column(String(120))
    license_name: Mapped[str] = mapped_column(String(120))
    commercial_use_allowed: Mapped[bool] = mapped_column(Boolean, default=True)
    attribution_required: Mapped[bool] = mapped_column(Boolean, default=False)
    is_fallback: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    job: Mapped["ProductionJob"] = relationship(back_populates="provenance_items")


class PublishRecord(Base):
    """Tracks publishing attempts, safety blocks, deduplication hashes, and API IDs."""

    __tablename__ = "publish_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    job_id: Mapped[str] = mapped_column(ForeignKey("production_jobs.id"), index=True)
    platform: Mapped[str] = mapped_column(String(32), index=True)
    format_type: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(32), index=True)
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    external_post_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    made_for_kids: Mapped[bool] = mapped_column(Boolean, default=True)
    synthetic_media_disclosed: Mapped[bool] = mapped_column(Boolean, default=True)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    job: Mapped["ProductionJob"] = relationship(back_populates="publish_records")


class AnalyticsEvent(Base):
    """Records production timings, estimated costs, and system events."""

    __tablename__ = "analytics_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    job_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    details_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class CharacterAsset(Base):
    """Reusable database-backed character & environment asset registry."""

    __tablename__ = "character_assets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    character_key: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(32), index=True)  # animal | human | fantasy | environment
    species: Mapped[str] = mapped_column(String(80))
    visual_style: Mapped[str] = mapped_column(String(64))
    appearance: Mapped[str] = mapped_column(Text)
    model_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rig_type: Mapped[str] = mapped_column(String(48))  # quadruped | biped_stylized | biped_human | avian | environment
    animation_capabilities_json: Mapped[str] = mapped_column(Text, default="[]")
    facial_controls_json: Mapped[str] = mapped_column(Text, default="[]")
    available_emotions_json: Mapped[str] = mapped_column(Text, default="[]")
    material_properties_json: Mapped[str] = mapped_column(Text, default="{}")
    commercial_use_license: Mapped[str] = mapped_column(String(120))
    commercial_use_allowed: Mapped[bool] = mapped_column(Boolean, default=True)
    asset_provenance: Mapped[str] = mapped_column(Text)
    source_url: Mapped[str] = mapped_column(Text)
    is_verified_ready: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class FreeNeuralRun(Base):
    """Tracks zero-cost neural video workflows across Kaggle, Colab, and Hugging Face."""

    __tablename__ = "free_neural_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(200), default="Zero-Cost Neural Run")
    provider: Mapped[str] = mapped_column(String(48), default="hf_public_space", index=True)
    visual_style: Mapped[str] = mapped_column(String(64), default="anthropomorphic_animals")
    aspect_ratio: Mapped[str] = mapped_column(String(16), default="9:16")
    resolution: Mapped[str] = mapped_column(String(32), default="480x832")
    scene_count: Mapped[int] = mapped_column(Integer, default=1)
    premise: Mapped[str] = mapped_column(Text)
    narration_text: Mapped[str] = mapped_column(Text, default="")
    state: Mapped[str] = mapped_column(String(48), default="PACKAGE_READY", index=True)
    prompt_bundle_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notebook_package_zip_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    kaggle_notebook_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    colab_notebook_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ref_image_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ref_image_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    imported_video_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    imported_video_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    composed_video_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    composed_video_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    thumbnail_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    captions_srt_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    narration_wav_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    provenance_json: Mapped[str] = mapped_column(Text, default="{}")
    logs_json: Mapped[str] = mapped_column(Text, default="[]")
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class CinematicStoryProject(Base):
    """Multi-scene (30-60s) zero-cost neural story production project with pause/resume state."""

    __tablename__ = "cinematic_story_projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(200), index=True)
    mode: Mapped[str] = mapped_column(String(32), default="user_prompt")  # autonomous | user_prompt
    premise: Mapped[str] = mapped_column(Text)
    visual_style: Mapped[str] = mapped_column(String(64), default="anthropomorphic_animals")
    provider: Mapped[str] = mapped_column(String(48), default="hf_public_space")
    aspect_ratio: Mapped[str] = mapped_column(String(16), default="9:16")
    target_duration_seconds: Mapped[int] = mapped_column(Integer, default=30)
    scene_count: Mapped[int] = mapped_column(Integer, default=6)
    base_seed: Mapped[int] = mapped_column(Integer, default=4200)
    state: Mapped[str] = mapped_column(String(48), default="SCREENPLAY_READY", index=True)
    pause_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    screenplay_json: Mapped[str] = mapped_column(Text, default="{}")
    character_bible_json: Mapped[str] = mapped_column(Text, default="[]")
    consistency_sheet_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notebook_package_zip_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    composed_video_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    composed_video_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    composed_meta_json: Mapped[str] = mapped_column(Text, default="{}")
    thumbnail_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    captions_srt_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    narration_wav_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    total_generation_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    channel_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    episode_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    logs_json: Mapped[str] = mapped_column(Text, default="[]")
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    scenes: Mapped[list["CinematicSceneCheckpoint"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="CinematicSceneCheckpoint.scene_index",
    )


class CinematicSceneCheckpoint(Base):
    """Persistent checkpoint for each individual neural scene clip in a 30-60s story."""

    __tablename__ = "cinematic_scene_checkpoints"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("cinematic_story_projects.id"), index=True)
    scene_index: Mapped[int] = mapped_column(Integer, index=True)
    title: Mapped[str] = mapped_column(String(160))
    target_duration_seconds: Mapped[float] = mapped_column(Float, default=5.0)
    narration_text: Mapped[str] = mapped_column(Text)
    emotion: Mapped[str] = mapped_column(String(64), default="curious")
    action_type: Mapped[str] = mapped_column(String(64), default="walk")
    camera_motion: Mapped[str] = mapped_column(String(120), default="slow push-in")
    lighting: Mapped[str] = mapped_column(String(160), default="warm golden forest light")
    t2i_prompt: Mapped[str] = mapped_column(Text)
    i2v_prompt: Mapped[str] = mapped_column(Text)
    negative_prompt: Mapped[str] = mapped_column(Text)
    seed: Mapped[int] = mapped_column(Integer, default=4201)
    conditioning_mode: Mapped[str] = mapped_column(String(48), default="anchor_t2i_plus_i2v")
    ref_image_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ref_image_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    last_frame_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    video_clip_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    video_clip_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    video_width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    video_height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    video_duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    video_fps: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    generation_time_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    provider_used: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    model_t2i: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    model_i2v: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="PENDING", index=True)
    quality_check_json: Mapped[str] = mapped_column(Text, default="{}")
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    project: Mapped["CinematicStoryProject"] = relationship(back_populates="scenes")


class ChannelProfile(Base):
    """Independent configurable YouTube/Reels channel profile with isolated branding & credentials."""

    __tablename__ = "channels"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    niche: Mapped[str] = mapped_column(String(120))
    tagline: Mapped[str] = mapped_column(String(240), default="")
    branding_json: Mapped[str] = mapped_column(Text, default="{}")
    default_language: Mapped[str] = mapped_column(String(10), default="en")
    supported_languages_json: Mapped[str] = mapped_column(Text, default='["en"]')
    audience_classification: Mapped[str] = mapped_column(String(32), default="general")  # general | family_safe | made_for_kids
    made_for_kids_default: Mapped[bool] = mapped_column(Boolean, default=False)
    visual_style_default: Mapped[str] = mapped_column(String(64), default="photorealistic_humans")
    voice_preferences_json: Mapped[str] = mapped_column(Text, default="{}")
    music_style_default: Mapped[str] = mapped_column(String(64), default="cinematic_ambient")
    publishing_schedule_json: Mapped[str] = mapped_column(Text, default="{}")
    metadata_defaults_json: Mapped[str] = mapped_column(Text, default="{}")
    youtube_channel_ref: Mapped[str] = mapped_column(String(128), default="UNCONFIGURED")
    credential_env_prefix: Mapped[str] = mapped_column(String(64), default="YT_CH1")
    daily_quota_limit: Mapped[int] = mapped_column(Integer, default=2)
    emergency_stopped: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class SeriesBible(Base):
    """Persistent series season outline, story bible, character registry, locations & timeline (30-50 eps)."""

    __tablename__ = "channel_series"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    channel_id: Mapped[str] = mapped_column(ForeignKey("channels.id"), index=True)
    season_number: Mapped[int] = mapped_column(Integer, default=1)
    title: Mapped[str] = mapped_column(String(200))
    premise: Mapped[str] = mapped_column(Text)
    planned_episode_count: Mapped[int] = mapped_column(Integer, default=40)
    season_outline_json: Mapped[str] = mapped_column(Text, default="{}")
    story_bible_json: Mapped[str] = mapped_column(Text, default="{}")
    character_registry_json: Mapped[str] = mapped_column(Text, default="[]")
    relationships_json: Mapped[str] = mapped_column(Text, default="[]")
    locations_json: Mapped[str] = mapped_column(Text, default="[]")
    timeline_json: Mapped[str] = mapped_column(Text, default="[]")
    emotional_arcs_json: Mapped[str] = mapped_column(Text, default="[]")
    continuity_rules_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class SeriesEpisode(Base):
    """Individual episode outline & lazy-generated screenplay/assets inside a series."""

    __tablename__ = "series_episodes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    series_id: Mapped[str] = mapped_column(ForeignKey("channel_series.id"), index=True)
    channel_id: Mapped[str] = mapped_column(ForeignKey("channels.id"), index=True)
    episode_number: Mapped[int] = mapped_column(Integer, index=True)
    title: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str] = mapped_column(Text)
    cliffhanger: Mapped[str] = mapped_column(Text, default="")
    emotional_beat: Mapped[str] = mapped_column(String(80), default="curiosity")
    continuity_tags_json: Mapped[str] = mapped_column(Text, default="[]")
    target_duration_seconds: Mapped[int] = mapped_column(Integer, default=60)
    status: Mapped[str] = mapped_column(String(32), default="OUTLINE_ONLY", index=True)
    screenplay_json: Mapped[str] = mapped_column(Text, default="{}")
    story_project_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    pilot_video_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pilot_video_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    thumbnail_paths_json: Mapped[str] = mapped_column(Text, default="[]")
    quality_report_json: Mapped[str] = mapped_column(Text, default="{}")
    licensing_report_json: Mapped[str] = mapped_column(Text, default="{}")
    approval_status: Mapped[str] = mapped_column(String(32), default="pending")
    approved_by: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    approval_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class TrendSignal(Base):
    """Legitimate retrieved public trend signals with source attribution, confidence & feasibility."""

    __tablename__ = "trend_signals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    channel_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    source_name: Mapped[str] = mapped_column(String(80))
    source_url: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(32), default="topic")
    topic: Mapped[str] = mapped_column(String(240))
    suggested_idea: Mapped[str] = mapped_column(Text, default="")
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0)
    priority_score: Mapped[float] = mapped_column(Float, default=0.0)
    feasibility_score: Mapped[float] = mapped_column(Float, default=0.0)
    is_live_verified: Mapped[bool] = mapped_column(Boolean, default=True)
    raw_metrics_json: Mapped[str] = mapped_column(Text, default="{}")
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class GpuBenchmarkRun(Base):
    """Recorded real hardware benchmarks for free/open-weight video & audio generators."""

    __tablename__ = "gpu_benchmark_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    provider: Mapped[str] = mapped_column(String(64), index=True)
    model_id: Mapped[str] = mapped_column(String(120))
    optimization_profile: Mapped[str] = mapped_column(String(120))
    native_resolution: Mapped[str] = mapped_column(String(32))
    inference_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    load_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    peak_vram_gb: Mapped[float] = mapped_column(Float, default=0.0)
    host_ram_free_gb: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    queue_delay_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    consistency_rating: Mapped[str] = mapped_column(String(32), default="unverified")
    motion_rating: Mapped[str] = mapped_column(String(32), default="unverified")
    failure_rate: Mapped[float] = mapped_column(Float, default=0.0)
    free_quota_note: Mapped[str] = mapped_column(String(200), default="")
    cost_inr: Mapped[float] = mapped_column(Float, default=0.0)
    sample_video_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    license_name: Mapped[str] = mapped_column(String(120), default="Apache-2.0")
    commercial_ok: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class MusicTrackEntry(Base):
    """Catalog of copyright-safe original, YouTube Audio Library, and native Shorts audio recommendations."""

    __tablename__ = "music_tracks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(160))
    source: Mapped[str] = mapped_column(String(80))
    license_name: Mapped[str] = mapped_column(String(120))
    attribution_required: Mapped[bool] = mapped_column(Boolean, default=False)
    attribution_text: Mapped[str] = mapped_column(Text, default="")
    commercial_use_allowed: Mapped[bool] = mapped_column(Boolean, default=True)
    platform_restriction: Mapped[str] = mapped_column(String(48), default="any_platform")  # any_platform | youtube_shorts_native_only
    mood: Mapped[str] = mapped_column(String(64), default="warm")
    bpm: Mapped[int] = mapped_column(Integer, default=96)
    file_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    usage_notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ChannelPublishJob(Base):
    """Channel-isolated YouTube publishing queue & audit log with strict cross-channel guard."""

    __tablename__ = "channel_publish_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    channel_id: Mapped[str] = mapped_column(ForeignKey("channels.id"), index=True)
    episode_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    story_project_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    target_channel_slug: Mapped[str] = mapped_column(String(64), index=True)
    verified_channel_match: Mapped[bool] = mapped_column(Boolean, default=False)
    privacy_status: Mapped[str] = mapped_column(String(24), default="private")
    title: Mapped[str] = mapped_column(String(140))
    description: Mapped[str] = mapped_column(Text, default="")
    tags_json: Mapped[str] = mapped_column(Text, default="[]")
    playlist_name: Mapped[str] = mapped_column(String(120), default="")
    scheduled_for: Mapped[Optional[str]] = mapped_column(String(48), nullable=True)
    made_for_kids: Mapped[bool] = mapped_column(Boolean, default=False)
    contains_synthetic_media: Mapped[bool] = mapped_column(Boolean, default=True)
    content_hash: Mapped[str] = mapped_column(String(64), default="", index=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(32), default="QUEUED", index=True)
    external_video_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    blocker_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    audit_log_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class ChannelAnalyticsSnapshot(Base):
    """Verified YouTube Analytics measurements (never fabricated when API credentials are unconfigured)."""

    __tablename__ = "channel_analytics_snapshots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    channel_id: Mapped[str] = mapped_column(ForeignKey("channels.id"), index=True)
    episode_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    source: Mapped[str] = mapped_column(String(48), default="not_connected")
    views: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    watch_time_minutes: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    avg_view_duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    retention_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    subscribers_gained: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    likes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    comments: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    traffic_sources_json: Mapped[str] = mapped_column(Text, default="{}")
    estimated_revenue_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_verified_live: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[str] = mapped_column(Text, default="")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
