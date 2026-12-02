"""Pydantic API schemas for NEXUS AI Studio."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


LanguageCode = Literal["en", "te", "hi"]
StoryMode = Literal["autonomous", "user_prompt"]
TargetFormat = Literal["youtube_short", "youtube_long", "instagram_reel", "facebook_reel"]
PlatformName = Literal["youtube", "instagram", "facebook"]


class JobCreateRequest(BaseModel):
    mode: StoryMode = "autonomous"
    language: LanguageCode = "en"
    target_format: TargetFormat = "youtube_short"
    user_prompt: Optional[str] = Field(default=None, max_length=1500)
    auto_run: bool = False
    allow_duplicate: bool = False


class JobApprovalRequest(BaseModel):
    reviewer: str = Field(default="studio_operator", min_length=1, max_length=120)
    notes: str = Field(default="", max_length=500)


class PublishRequest(BaseModel):
    platform: PlatformName
    execute_live_api: bool = False
    made_for_kids: bool = True
    synthetic_media_disclosed: bool = True


class JobSummaryResponse(BaseModel):
    id: str
    title: str
    mode: str
    language: str
    target_format: str
    user_prompt: Optional[str]
    state: str
    rendering_mode: str
    approval_status: str
    approved_by: Optional[str]
    output_video_path: Optional[str]
    thumbnail_path: Optional[str]
    contact_sheet_path: Optional[str] = None
    narration_wav_path: Optional[str] = None
    captions_srt_path: Optional[str] = None
    content_hash: Optional[str]
    story_fingerprint: Optional[str] = None
    error_message: Optional[str]
    created_at: datetime
    updated_at: datetime


class JobDetailResponse(JobSummaryResponse):
    state_history: List[Dict[str, Any]]
    generation_logs: List[str] = Field(default_factory=list)
    story_plan: Optional[Dict[str, Any]]
    safety_report: Optional[Dict[str, Any]]
    render_manifest: Optional[Dict[str, Any]]
