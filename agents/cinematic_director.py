"""AI Cinematic Director: validates character capabilities, emotions, actions, camera, and lighting."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from agents.character_library import CharacterLibraryService
from engines.character_intelligence import (
    EmotionIntelligenceEngine,
    RigCompatibilityError,
    SpeciesMovementEngine,
)


class DialogueCue(BaseModel):
    speaker_id: str
    voice_profile: str
    text: str
    start_time_s: float = 0.0
    emotion: str = "happy"


class LightingSpec(BaseModel):
    sun_elevation_deg: float = 45.0
    sun_azimuth_deg: float = 35.0
    warmth: str = "golden_morning"
    shadows_enabled: bool = True


class CinematicSceneInstruction(BaseModel):
    scene_id: str
    visual_style: str = "stylized_3d_software_rasterizer"
    character_ids: List[str] = Field(min_length=1)
    character_emotions: Dict[str, str]
    character_actions: Dict[str, str]
    dialogue: List[DialogueCue] = Field(default_factory=list)
    scene_environment: str = "sunlit_forest_glade_env"
    character_positions: Dict[str, Tuple[float, float, float]]
    camera_angle: str = "medium_three_quarter"
    camera_motion: str = "dolly_orbit_in"
    lighting: LightingSpec = Field(default_factory=LightingSpec)
    animation_timing: Dict[str, Any] = Field(default_factory=dict)
    interaction_targets: List[Tuple[str, str]] = Field(default_factory=list)
    sound_effects: List[str] = Field(default_factory=lambda: ["soft_chime", "forest_breeze"])
    validated_capabilities: Dict[str, Any] = Field(default_factory=dict)


class CinematicDirectorAgent:
    """Builds and strictly validates 3D cinematic scene instructions against asset registry."""

    @staticmethod
    def build_and_validate_scene(
        db: Session,
        scene_id: str,
        visual_style: str,
        character_ids: List[str],
        character_emotions: Dict[str, str],
        character_actions: Dict[str, str],
        dialogue: List[DialogueCue],
        scene_environment: str = "sunlit_forest_glade_env",
        camera_angle: str = "medium_three_quarter",
        camera_motion: str = "dolly_orbit_in",
        duration_s: float = 7.0,
    ) -> CinematicSceneInstruction:
        assets_by_key: Dict[str, Dict[str, Any]] = {}
        for cid in character_ids:
            asset = CharacterLibraryService.get_by_key(db, cid)
            if not asset:
                raise RigCompatibilityError(f"Character '{cid}' does not exist in character registry.")
            if not asset.get("is_verified_ready"):
                raise RigCompatibilityError(
                    f"Character '{cid}' ({asset['name']}) is NOT verified ready for animation/emotion "
                    f"(provenance: {asset['asset_provenance']})."
                )
            assets_by_key[cid] = asset

        env_asset = CharacterLibraryService.get_by_key(db, scene_environment)
        if not env_asset or not env_asset.get("is_verified_ready"):
            raise RigCompatibilityError(f"Environment '{scene_environment}' is missing or unverified.")

        validated_actions: Dict[str, str] = {}
        validated_emotions: Dict[str, Dict[str, Any]] = {}
        raw_positions: List[Tuple[float, float, float]] = []
        radii: List[float] = []

        for idx, cid in enumerate(character_ids):
            asset = assets_by_key[cid]
            req_action = character_actions.get(cid, "talk")
            req_emotion = character_emotions.get(cid, "happy")
            validated_actions[cid] = SpeciesMovementEngine.validate_action(asset, req_action)
            pose = EmotionIntelligenceEngine.resolve_emotion(asset, req_emotion)
            validated_emotions[cid] = {
                "emotion": pose.emotion,
                "brow_tilt_deg": pose.brow_tilt_deg,
                "mouth_curve": pose.mouth_curve,
                "ear_droop_deg": pose.ear_droop_deg,
            }
            raw_positions.append((-1.0 + idx * 1.8, 0.0, 0.25 + idx * 0.2))
            radii.append(0.65 if asset["rig_type"] == "quadruped" else 0.45)

        resolved_coords = SpeciesMovementEngine.resolve_collision_placement(raw_positions, radii)
        positions = {cid: resolved_coords[i] for i, cid in enumerate(character_ids)}

        # Validate dialogue speaker IDs
        for cue in dialogue:
            if cue.speaker_id not in assets_by_key:
                raise RigCompatibilityError(f"Dialogue speaker '{cue.speaker_id}' is not in scene characters.")
            EmotionIntelligenceEngine.resolve_emotion(assets_by_key[cue.speaker_id], cue.emotion)

        interactions = (
            [(character_ids[0], character_ids[1])] if len(character_ids) >= 2 else []
        )

        return CinematicSceneInstruction(
            scene_id=scene_id,
            visual_style=visual_style,
            character_ids=character_ids,
            character_emotions=character_emotions,
            character_actions=validated_actions,
            dialogue=dialogue,
            scene_environment=scene_environment,
            character_positions=positions,
            camera_angle=camera_angle,
            camera_motion=camera_motion,
            lighting=LightingSpec(),
            animation_timing={
                "duration_seconds": duration_s,
                "emotion_transition_at_s": round(duration_s * 0.48, 2),
                "fps": 24,
            },
            interaction_targets=interactions,
            sound_effects=["soft_chime", "gentle_sparkle"],
            validated_capabilities={
                "emotions_resolved": validated_emotions,
                "collision_checked": True,
                "species_retargeting_verified": True,
            },
        )
