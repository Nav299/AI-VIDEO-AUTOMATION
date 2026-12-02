"""Modular abstract interfaces for the NEXUS AI Studio production pipeline."""

from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from agents.schemas import CharacterProfile, LanguageCode, ScenePlan, StoryPlan


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


@dataclass
class EngineArtifact:
    """Standard provenance-aware output artifact returned by every engine."""

    asset_type: str
    file_path: Path
    provider_name: str
    model_id: str
    license_name: str
    commercial_use_allowed: bool
    attribution_required: bool = False
    is_fallback: bool = False
    fallback_disclosure: Optional[str] = None
    duration_seconds: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def sha256(self) -> str:
        return sha256_file(self.file_path) if self.file_path.exists() else ""


class ImageGeneratorEngine(ABC):
    @abstractmethod
    def generate_scene_image(
        self,
        scene: ScenePlan,
        characters: List[CharacterProfile],
        width: int,
        height: int,
        output_path: Path,
        consistency_tokens: Dict[str, Any],
    ) -> EngineArtifact:
        """Generate or illustrate a single scene frame."""


class VideoGeneratorEngine(ABC):
    @abstractmethod
    def generate_scene_clip(
        self,
        scene: ScenePlan,
        image_path: Path,
        width: int,
        height: int,
        output_path: Path,
    ) -> EngineArtifact:
        """Produce a video clip for a scene (AI video or explicit 2D motion fallback)."""


class CharacterConsistencyEngine(ABC):
    @abstractmethod
    def prepare_character_anchors(
        self, characters: List[CharacterProfile], output_dir: Path
    ) -> Dict[str, Any]:
        """Prepare deterministic character seeds, palettes, and prompt anchors."""


class TTSEngine(ABC):
    @abstractmethod
    def synthesize_narration(
        self,
        text: str,
        language: LanguageCode,
        target_duration: float,
        output_path: Path,
        voice_style: str = "warm_storyteller",
    ) -> EngineArtifact:
        """Synthesize narration speech audio to WAV."""


class MusicEngine(ABC):
    @abstractmethod
    def generate_background_music(
        self, mood: str, duration_seconds: float, output_path: Path
    ) -> EngineArtifact:
        """Generate background music track to WAV."""


class SFXEngine(ABC):
    @abstractmethod
    def generate_sfx(
        self, cue: str, duration_seconds: float, output_path: Path
    ) -> EngineArtifact:
        """Generate or retrieve a sound effect WAV."""


class CaptionsEngine(ABC):
    @abstractmethod
    def generate_captions(
        self, plan: StoryPlan, width: int, height: int, output_dir: Path
    ) -> EngineArtifact:
        """Generate SRT/ASS timed captions for the story."""


class FFmpegRendererEngine(ABC):
    @abstractmethod
    def render_final_video(
        self,
        scene_clips: List[Path],
        narration_tracks: List[Path],
        music_track: Path,
        sfx_tracks: List[Path],
        captions_path: Path,
        output_path: Path,
        width: int,
        height: int,
    ) -> EngineArtifact:
        """Composite clips, mixed audio, and captions into final deliverable MP4."""


class ThumbnailEngine(ABC):
    @abstractmethod
    def generate_thumbnail(
        self,
        plan: StoryPlan,
        hero_image_path: Path,
        output_path: Path,
        width: int,
        height: int,
    ) -> EngineArtifact:
        """Create branded thumbnail image."""
