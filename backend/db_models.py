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
