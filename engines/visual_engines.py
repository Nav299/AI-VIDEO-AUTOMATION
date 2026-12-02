"""Visual, character consistency, and video motion fallback engines."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List

import httpx
from PIL import Image, ImageDraw, ImageFont

from agents.schemas import CharacterProfile, ScenePlan
from engines.interfaces import (
    CharacterConsistencyEngine,
    EngineArtifact,
    ImageGeneratorEngine,
    VideoGeneratorEngine,
)


_MOOD_PALETTES = {
    "sunny_meadow": ((135, 206, 250), (254, 243, 199), (74, 222, 128), (22, 163, 74)),
    "starry_night": ((15, 23, 42), (49, 46, 129), (30, 41, 59), (15, 118, 110)),
    "cozy_forest": ((167, 243, 208), (254, 240, 138), (52, 211, 153), (6, 95, 70)),
    "river_village": ((125, 211, 252), (253, 230, 138), (56, 189, 248), (21, 128, 61)),
    "golden_dawn": ((251, 146, 60), (254, 240, 138), (134, 239, 172), (22, 101, 52)),
}


def _hex_to_rgb(hex_color: str, fallback: tuple[int, int, int]) -> tuple[int, int, int]:
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) == 6:
        try:
            return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))
        except ValueError:
            pass
    return fallback


class LocalCharacterConsistencyManager(CharacterConsistencyEngine):
    """Stores deterministic character seeds, palettes, and prompt anchors (CLIP-only safe)."""

    def prepare_character_anchors(
        self, characters: List[CharacterProfile], output_dir: Path
    ) -> Dict[str, Any]:
        output_dir.mkdir(parents=True, exist_ok=True)
        anchors: Dict[str, Any] = {
            "consistency_strategy": "deterministic_seed_plus_clip_prompt_anchor",
            "insightface_blocked_for_commercial": True,
            "characters": {},
        }
        for char in characters:
            anchors["characters"][char.character_id] = {
                "name": char.name,
                "seed": char.consistency_seed,
                "color_palette": char.color_palette,
                "anchor": char.reference_prompt_anchor,
            }
        manifest_path = output_dir / "character_anchors.json"
        manifest_path.write_text(json.dumps(anchors, indent=2, ensure_ascii=False), encoding="utf-8")
        return anchors


class Procedural2DIllustratorEngine(ImageGeneratorEngine):
    """Generates clean, high-resolution 2D storybook illustrations using Pillow.

    Zero downloaded weights, deterministic character palettes, 100% commercial-safe.
    """

    def generate_scene_image(
        self,
        scene: ScenePlan,
        characters: List[CharacterProfile],
        width: int,
        height: int,
        output_path: Path,
        consistency_tokens: Dict[str, Any],
    ) -> EngineArtifact:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        top_sky, bot_sky, hill_fg, hill_bg = _MOOD_PALETTES.get(
            scene.background_mood, _MOOD_PALETTES["sunny_meadow"]
        )

        img = Image.new("RGB", (width, height), top_sky)
        draw = ImageDraw.Draw(img)

        # Smooth vertical sky gradient
        for y in range(height):
            t = y / max(1, height - 1)
            r = int(top_sky[0] * (1 - t) + bot_sky[0] * t)
            g = int(top_sky[1] * (1 - t) + bot_sky[1] * t)
            b = int(top_sky[2] * (1 - t) + bot_sky[2] * t)
            draw.line([(0, y), (width, y)], fill=(r, g, b))

        # Sun or moon
        celestial_color = (254, 249, 195) if scene.background_mood == "starry_night" else (253, 224, 71)
        cx, cy = int(width * 0.78), int(height * 0.18)
        cr = int(min(width, height) * 0.08)
        draw.ellipse([cx - cr, cy - cr, cx + cr, cy + cr], fill=celestial_color)

        # Background hills
        draw.ellipse(
            [-int(width * 0.2), int(height * 0.56), int(width * 0.85), int(height * 1.15)],
            fill=hill_bg,
        )
        draw.ellipse(
            [int(width * 0.25), int(height * 0.62), int(width * 1.25), int(height * 1.2)],
            fill=hill_fg,
        )

        # Storybook characters positioned symmetrically
        char_count = max(1, len(characters))
        for idx, char in enumerate(characters):
            primary = _hex_to_rgb(char.color_palette[0], (245, 158, 11))
            accent = _hex_to_rgb(char.color_palette[1] if len(char.color_palette) > 1 else "#38BDF8", (56, 189, 248))
            offset_x = int(width * (0.34 + idx * 0.32)) if char_count > 1 else int(width * 0.5)
            offset_y = int(height * 0.66)
            radius = int(min(width, height) * 0.11)

            # Body
            draw.ellipse(
                [offset_x - radius, offset_y - radius, offset_x + radius, offset_y + radius],
                fill=primary,
                outline=(255, 255, 255),
                width=4,
            )
            # Scarf / badge accent
            draw.rounded_rectangle(
                [
                    offset_x - int(radius * 0.7),
                    offset_y + int(radius * 0.25),
                    offset_x + int(radius * 0.7),
                    offset_y + int(radius * 0.55),
                ],
                radius=14,
                fill=accent,
            )
            # Expressive eyes
            eye_r = max(6, int(radius * 0.14))
            for ex in (offset_x - int(radius * 0.32), offset_x + int(radius * 0.32)):
                ey = offset_y - int(radius * 0.18)
                draw.ellipse([ex - eye_r, ey - eye_r, ex + eye_r, ey + eye_r], fill=(15, 23, 42))
                draw.ellipse(
                    [ex - eye_r // 2, ey - eye_r // 2, ex, ey], fill=(255, 255, 255)
                )
            # Gentle smile
            draw.arc(
                [
                    offset_x - int(radius * 0.32),
                    offset_y - int(radius * 0.05),
                    offset_x + int(radius * 0.32),
                    offset_y + int(radius * 0.22),
                ],
                start=15,
                end=165,
                fill=(15, 23, 42),
                width=4,
            )

        # Top scene badge (ASCII-safe badge label so default font never drops Indic glyphs)
        badge_text = f"SCENE {scene.scene_number}  |  {scene.background_mood.replace('_', ' ').upper()}"
        font = ImageFont.load_default()
        draw.rounded_rectangle([32, 32, 460, 76], radius=12, fill=(15, 23, 42))
        draw.text((48, 46), badge_text, fill=(248, 250, 252), font=font)

        img.save(output_path, format="PNG")
        return EngineArtifact(
            asset_type="image",
            file_path=output_path,
            provider_name="procedural_2d_illustrator",
            model_id="pillow_vector_storybook_v1",
            license_name="MIT (NEXUS Original Code)",
            commercial_use_allowed=True,
            is_fallback=True,
            fallback_disclosure="Procedural 2D illustration fallback used (no local CUDA GPU for FLUX/SDXL).",
            metadata={"width": width, "height": height, "scene": scene.scene_number},
        )


class ComfyUIRemoteImageEngine(ImageGeneratorEngine):
    """HTTP adapter for an external/remote ComfyUI GPU server (FLUX.1-schnell / SDXL)."""

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def health_check(self) -> bool:
        if not self.base_url:
            return False
        try:
            resp = httpx.get(f"{self.base_url}/system_stats", timeout=3.0)
            return resp.status_code == 200
        except Exception:
            return False

    def generate_scene_image(
        self,
        scene: ScenePlan,
        characters: List[CharacterProfile],
        width: int,
        height: int,
        output_path: Path,
        consistency_tokens: Dict[str, Any],
    ) -> EngineArtifact:
        raise RuntimeError(
            "ComfyUI remote GPU endpoint is not active/reachable. Configure NEXUS_COMFYUI_URL with a running ComfyUI server."
        )


class Layered2DMotionFallbackVideoEngine(VideoGeneratorEngine):
    """Creates smooth animated 2D Ken Burns / pan-zoom clips using FFmpeg.

    HONESTY GUARANTEE: Explicitly flagged is_fallback=True and is_ai_video_generation=False.
    Never presented as neural diffusion video generation (Wan2.1/LTX-Video).
    """

    def generate_scene_clip(
        self,
        scene: ScenePlan,
        image_path: Path,
        width: int,
        height: int,
        output_path: Path,
    ) -> EngineArtifact:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        fps = 24
        frames = max(24, int(round(scene.duration_seconds * fps)))
        # Scale up slightly then apply smooth zoompan for genuine 2D camera motion
        if scene.camera_motion == "slow_zoom_out":
            z_expr = "if(lte(zoom,1.0),1.12,max(1.0,zoom-0.0008))"
            x_expr = "iw/2-(iw/zoom/2)"
            y_expr = "ih/2-(ih/zoom/2)"
        elif scene.camera_motion == "pan_right":
            z_expr = "1.10"
            x_expr = "min(iw-iw/zoom, on*1.2)"
            y_expr = "ih/2-(ih/zoom/2)"
        elif scene.camera_motion == "pan_left":
            z_expr = "1.10"
            x_expr = "max(0, (iw-iw/zoom) - on*1.2)"
            y_expr = "ih/2-(ih/zoom/2)"
        else:
            z_expr = "min(zoom+0.0008,1.12)"
            x_expr = "iw/2-(iw/zoom/2)"
            y_expr = "ih/2-(ih/zoom/2)"

        vf = (
            f"scale={width * 2}:{height * 2}:flags=lanczos,"
            f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d={frames}:s={width}x{height}:fps={fps},"
            f"format=yuv420p"
        )
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(image_path),
            "-vf",
            vf,
            "-t",
            f"{scene.duration_seconds:.2f}",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            str(output_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg 2D motion fallback failed: {proc.stderr[-400:]}")

        return EngineArtifact(
            asset_type="video",
            file_path=output_path,
            provider_name="layered_2d_motion_fallback",
            model_id="ffmpeg_zoompan_2d_compositor",
            license_name="GPL-3.0/LGPL (FFmpeg Runtime)",
            commercial_use_allowed=True,
            is_fallback=True,
            fallback_disclosure=(
                "Honest Fallback: 2D Ken Burns pan/zoom motion rendered via FFmpeg, NOT neural AI video diffusion."
            ),
            duration_seconds=scene.duration_seconds,
            metadata={
                "is_ai_video_generation": False,
                "rendering_mode": "layered_2d_motion_fallback",
                "camera_motion": scene.camera_motion,
                "width": width,
                "height": height,
            },
        )


class RemoteAIVideoEngine(VideoGeneratorEngine):
    """Adapter interface for remote Wan2.1 / Wan2.2 / LTX-Video GPU worker."""

    def __init__(self, endpoint_url: str) -> None:
        self.endpoint_url = endpoint_url.strip()

    def generate_scene_clip(
        self,
        scene: ScenePlan,
        image_path: Path,
        width: int,
        height: int,
        output_path: Path,
    ) -> EngineArtifact:
        raise RuntimeError(
            "Remote AI video worker is not configured. Run Wan2.1/LTX-Video on a CUDA GPU >=12 GB VRAM."
        )
