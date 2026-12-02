"""Species-aware character movement, collision placement, and 10-emotion intelligence."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Tuple


ALL_ACTIONS = (
    "walk",
    "run",
    "jump",
    "sit",
    "sleep",
    "look_around",
    "wave",
    "talk",
    "interact",
    "trunk_greet",
)

ALL_EMOTIONS = (
    "happy",
    "sad",
    "fearful",
    "surprised",
    "excited",
    "curious",
    "angry",
    "calm",
    "crying",
    "laughing",
)


@dataclass(frozen=True)
class EmotionPoseSpec:
    emotion: str
    brow_tilt_deg: float
    eye_openness: float
    blink_interval_s: float
    mouth_curve: float  # -1.0 sad .. +1.0 big smile
    mouth_open_bias: float
    head_pitch_deg: float
    ear_droop_deg: float
    body_bounce: float
    tts_length_scale: float


EMOTION_TABLE: Dict[str, EmotionPoseSpec] = {
    "happy": EmotionPoseSpec("happy", 4.0, 1.0, 3.0, 0.85, 0.05, 3.0, 5.0, 0.08, 1.02),
    "sad": EmotionPoseSpec("sad", -18.0, 0.72, 3.6, -0.85, 0.0, -14.0, -28.0, 0.01, 1.18),
    "fearful": EmotionPoseSpec("fearful", 16.0, 1.25, 1.8, -0.45, 0.28, -8.0, -20.0, 0.04, 0.94),
    "surprised": EmotionPoseSpec("surprised", 22.0, 1.32, 4.2, 0.0, 0.55, 8.0, 18.0, 0.12, 0.96),
    "excited": EmotionPoseSpec("excited", 12.0, 1.15, 2.2, 1.0, 0.25, 6.0, 20.0, 0.18, 0.92),
    "curious": EmotionPoseSpec("curious", 10.0, 1.08, 2.8, 0.15, 0.12, 10.0, 14.0, 0.04, 1.04),
    "angry": EmotionPoseSpec("angry", -26.0, 0.85, 3.5, -0.75, 0.10, -10.0, -12.0, 0.05, 0.95),
    "calm": EmotionPoseSpec("calm", 0.0, 0.90, 3.8, 0.35, 0.0, 0.0, 0.0, 0.02, 1.10),
    "crying": EmotionPoseSpec("crying", -22.0, 0.45, 1.4, -1.0, 0.30, -18.0, -34.0, 0.03, 1.20),
    "laughing": EmotionPoseSpec("laughing", 10.0, 0.68, 1.6, 1.0, 0.60, 10.0, 24.0, 0.22, 0.94),
}


class RigCompatibilityError(ValueError):
    """Raised when an incompatible animation or emotion is requested for a character rig."""


class SpeciesMovementEngine:
    """Validates species-compatible actions and enforces collision-aware 3D placement."""

    RIG_SPECIES_ACTIONS: Dict[str, set[str]] = {
        "biped_stylized": {"walk", "run", "jump", "sit", "sleep", "look_around", "wave", "talk", "interact"},
        "biped_human": {"walk", "run", "jump", "sit", "sleep", "look_around", "wave", "talk", "interact"},
        "quadruped": {"walk", "run", "jump", "sit", "sleep", "look_around", "trunk_greet", "talk", "interact"},
        "avian": {"walk", "jump", "sit", "sleep", "look_around", "talk", "interact"},
    }

    @classmethod
    def validate_action(cls, asset: Dict[str, Any], action: str) -> str:
        """Validate action against rig species and verified asset capabilities.

        Blocks applying humanoid `wave` directly onto a quadruped rig without compatible mapping.
        """
        if not asset.get("is_verified_ready"):
            raise RigCompatibilityError(
                f"Character asset '{asset.get('character_key')}' is not verified ready for animation."
            )
        rig_type = asset.get("rig_type", "")
        allowed_for_rig = cls.RIG_SPECIES_ACTIONS.get(rig_type, set())
        caps = set(asset.get("animation_capabilities", []))

        if action == "wave" and rig_type == "quadruped":
            raise RigCompatibilityError(
                "Retargeting guard: humanoid 'wave' cannot be applied directly to a quadruped rig. "
                "Use 'trunk_greet' or 'interact' instead."
            )
        if action not in allowed_for_rig or action not in caps:
            raise RigCompatibilityError(
                f"Action '{action}' is not supported by rig '{rig_type}' on '{asset.get('character_key')}' "
                f"(supported: {sorted(caps)})."
            )
        return action

    @staticmethod
    def resolve_collision_placement(
        positions: List[Tuple[float, float, float]], radii: List[float], margin: float = 0.35
    ) -> List[Tuple[float, float, float]]:
        """Enforce non-overlapping XZ character spacing for collision-aware 3D placement."""
        resolved = [list(p) for p in positions]
        for i in range(len(resolved)):
            for j in range(i + 1, len(resolved)):
                dx = resolved[j][0] - resolved[i][0]
                dz = resolved[j][2] - resolved[i][2]
                dist = math.hypot(dx, dz)
                min_dist = radii[i] + radii[j] + margin
                if dist < min_dist:
                    if dist < 1e-4:
                        nx, nz = 1.0, 0.0
                    else:
                        nx, nz = dx / dist, dz / dist
                    push = (min_dist - dist) * 0.5
                    resolved[i][0] -= nx * push
                    resolved[i][2] -= nz * push
                    resolved[j][0] += nx * push
                    resolved[j][2] += nz * push
        return [(round(p[0], 3), round(p[1], 3), round(p[2], 3)) for p in resolved]


class EmotionIntelligenceEngine:
    """Translates storyboard emotions into verified facial & body rig parameters."""

    @staticmethod
    def resolve_emotion(asset: Dict[str, Any], emotion: str) -> EmotionPoseSpec:
        if not asset.get("is_verified_ready"):
            raise RigCompatibilityError(
                f"Asset '{asset.get('character_key')}' lacks verified facial/emotion controls."
            )
        available = set(asset.get("available_emotions", []))
        if emotion not in EMOTION_TABLE or emotion not in available:
            raise RigCompatibilityError(
                f"Emotion '{emotion}' is not verified on '{asset.get('character_key')}' "
                f"(available: {sorted(available)})."
            )
        return EMOTION_TABLE[emotion]
