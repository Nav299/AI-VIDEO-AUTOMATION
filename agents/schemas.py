"""Structured, validated JSON schemas for the AI content brain."""

from __future__ import annotations

from typing import List, Literal, Optional
from pydantic import BaseModel, Field, model_validator


LanguageCode = Literal["en", "te", "hi"]
StoryMode = Literal["autonomous", "user_prompt"]
TargetFormat = Literal["youtube_short", "youtube_long", "instagram_reel", "facebook_reel"]
RigType = Literal[
    "rabbit",
    "elephant",
    "bird",
    "squirrel",
    "turtle",
    "fox",
    "firefly",
    "storybook_character",
]
ExpressionType = Literal["happy", "sad", "curious", "hopeful", "celebrating"]
CharacterActionType = Literal[
    "walk_in",
    "walk_together",
    "look_around",
    "comfort",
    "search",
    "celebrate",
    "wave",
]


class TopicCandidate(BaseModel):
    topic_id: str
    title: str
    theme: str
    moral_lesson: str
    language: LanguageCode
    setting: str
    hero_archetype: str
    age_rating: str = "4-8"


class CharacterProfile(BaseModel):
    character_id: str
    name: str
    species_or_role: str
    rig_type: RigType = "storybook_character"
    age_group: str = "child"
    visual_traits: List[str] = Field(min_length=2)
    color_palette: List[str] = Field(min_length=2)
    clothing_or_accessories: str
    personality: str
    voice_style: str
    consistency_seed: int = Field(ge=1)
    reference_prompt_anchor: str


class DialogueLine(BaseModel):
    speaker: str
    text: str
    emotion: str = "cheerful"


class ScenePlan(BaseModel):
    scene_number: int = Field(ge=1)
    title: str
    duration_seconds: float = Field(ge=2.0, le=60.0)
    visual_prompt: str
    camera_motion: Literal[
        "slow_zoom_in", "slow_zoom_out", "pan_left", "pan_right", "gentle_float"
    ]
    background_mood: Literal[
        "sunny_meadow", "starry_night", "cozy_forest", "river_village", "golden_dawn"
    ]
    forest_backdrop: str = "sunlit_clearing"
    character_action: CharacterActionType = "walk_in"
    expression: ExpressionType = "happy"
    parallax_speed: float = Field(default=1.0, ge=0.2, le=2.5)
    characters_present: List[str]
    narration_text: str = Field(min_length=5)
    dialogue_lines: List[DialogueLine] = Field(default_factory=list)
    music_mood: str
    sfx_cues: List[str] = Field(default_factory=list)
    caption_text: str
    character_consistency_tokens: List[str] = Field(default_factory=list)


class StoryPlan(BaseModel):
    story_id: str
    title: str
    logline: str
    mode: StoryMode
    language: LanguageCode
    target_format: TargetFormat
    age_rating: str = "4-8"
    moral_lesson: str
    total_duration_seconds: float = Field(gt=0)
    characters: List[CharacterProfile] = Field(min_length=1)
    scenes: List[ScenePlan] = Field(min_length=3)
    made_for_kids: bool = True
    ai_disclosure_text: str
    tags: List[str] = Field(default_factory=list)
    generation_mode: Literal["live_llm", "deterministic_story_composer"] = (
        "deterministic_story_composer"
    )
    llm_provider_used: str = "deterministic_story_composer"
    llm_blocker_reason: Optional[str] = None
    story_fingerprint: Optional[str] = None

    @model_validator(mode="after")
    def validate_durations(self) -> "StoryPlan":
        scene_sum = round(sum(scene.duration_seconds for scene in self.scenes), 2)
        if abs(scene_sum - self.total_duration_seconds) > 0.5:
            self.total_duration_seconds = scene_sum
        return self


class SafetyValidationReport(BaseModel):
    passed: bool
    risk_score: float = Field(ge=0.0, le=1.0)
    flagged_terms: List[str] = Field(default_factory=list)
    age_appropriateness: Literal["safe_for_kids", "needs_review", "blocked"]
    moral_check: bool
    language_script_valid: bool
    format_duration_valid: bool
    reasons: List[str] = Field(default_factory=list)
    checked_text_excerpt: Optional[str] = None
