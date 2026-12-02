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
    visual_style: str = "2d_layered_animation"
    render_quality: str = "standard_1080x1920"
    character_ids: List[str] = Field(default_factory=list)
    environment_id: str = "sunlit_forest_glade_env"
    voice_id: str = "narrator_warm"


class Scene3DTestRequest(BaseModel):
    visual_style: str = "stylized_3d_software_rasterizer"
    character_1_id: str = "clover_rabbit_3d"
    character_2_id: str = "bobo_elephant_3d"
    character_1_emotion_start: str = "curious"
    character_1_emotion_end: str = "happy"
    character_2_emotion_start: str = "sad"
    character_2_emotion_end: str = "happy"
    character_1_action: str = "walk"
    character_2_action: str = "trunk_greet"
    environment_id: str = "sunlit_forest_glade_env"
    voice_id: str = "clover_rabbit"
    dialogue_text: str = (
        "Hello Bobo! Do not feel sad, I will help you follow the forest trail home!"
    )
    render_quality: Literal["draft_540x960", "hd_720x1280"] = "draft_540x960"


class NeuralBenchmarkPlanRequest(BaseModel):
    visual_style: str = "anthropomorphic_animals"
    premise: str = (
        "A small realistic baby monkey wearing a simple shirt discovers a frightened lion cub "
        "near a forest path. The monkey approaches gently and comforts the cub."
    )
    scene_count: int = Field(default=1, ge=1, le=8)
    aspect_ratio: Literal["9:16", "16:9"] = "9:16"


class FreeNeuralRunCreateRequest(BaseModel):
    title: str = Field(
        default="The Baby Monkey and the Frightened Lion Cub",
        min_length=2,
        max_length=200,
    )
    provider: Literal["hf_public_space", "kaggle_free_notebook", "colab_free_notebook"] = "hf_public_space"
    visual_style: str = "anthropomorphic_animals"
    premise: str = (
        "A small realistic baby monkey wearing a simple cream cloth shirt gently comforts "
        "a frightened lion cub beside mossy forest roots in warm morning sunlight."
    )
    narration_text: Optional[str] = Field(
        default=(
            "In the quiet morning woods, a kind little monkey in a soft shirt "
            "gently comforts a frightened lion cub until it feels safe."
        ),
        max_length=1500,
    )
    scene_count: int = Field(default=1, ge=1, le=4)
    aspect_ratio: Literal["9:16", "16:9"] = "9:16"


class FreeNeuralComposeRequest(BaseModel):
    target_width: int = Field(default=720, ge=360, le=1080)
    target_height: int = Field(default=1280, ge=480, le=1920)


class FreeHFPauseToggleRequest(BaseModel):
    paused: bool
    reason: Optional[str] = None


class CinematicStoryCreateRequest(BaseModel):
    mode: Literal["autonomous", "user_prompt"] = "user_prompt"
    visual_style: Literal[
        "anthropomorphic_animals",
        "photorealistic_animals",
        "photorealistic_humans",
        "cinematic_3d_cartoon",
    ] = "anthropomorphic_animals"
    provider: Literal["hf_public_space", "kaggle_free_notebook", "colab_free_notebook"] = "hf_public_space"
    aspect_ratio: Literal["9:16", "16:9"] = "9:16"
    scene_count: int = Field(default=6, ge=6, le=12)
    user_prompt: Optional[str] = (
        "A realistic baby monkey wearing a simple cream cloth shirt discovers a frightened lion cub "
        "in a sunlit forest, comforts him warmly, walks together, and celebrates peacefully."
    )
    base_seed: int = Field(default=4200, ge=1, le=2147483000)


class CinematicStoryRunRequest(BaseModel):
    max_scenes_this_batch: int = Field(default=12, ge=1, le=12)


class CinematicStoryComposeRequest(BaseModel):
    target_width: int = Field(default=1080, ge=480, le=1920)
    target_height: int = Field(default=1920, ge=480, le=1920)


class SceneVisualReviewRequest(BaseModel):
    approved: bool
    notes: str = Field(default="", max_length=500)


class KagglePushRequest(BaseModel):
    kaggle_username: Optional[str] = None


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
    visual_style: str = "2d_layered_animation"
    render_quality: str = "standard_1080x1920"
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
