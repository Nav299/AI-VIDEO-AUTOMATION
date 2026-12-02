"""Procedural Layered 2D Character Animation Engine (CPU-friendly, 24 fps).

Renders reusable character rigs with separate layers:
  - Body (torso, tail, scarf/bandana)
  - Arms and legs (independent stride/wave kinematics)
  - Head (independent nod/tilt)
  - Ears (independent rabbit ear sway / elephant ear flap)
  - Eyes (periodic blinking + pupil look-around)
  - Facial expressions (happy, sad, curious, hopeful, celebrating)
Plus 3-plane parallax forest backgrounds piped directly via RGB24 to FFmpeg.

HONESTY POLICY: Labeled `procedural_layered_2d_animation` (NOT neural AI video generation).
"""

from __future__ import annotations

import math
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

from PIL import Image, ImageDraw

from agents.schemas import CharacterProfile, ScenePlan
from engines.interfaces import EngineArtifact, VideoGeneratorEngine


_BACKDROP_THEMES: Dict[str, Tuple[Tuple[int, int, int], Tuple[int, int, int], Tuple[int, int, int], Tuple[int, int, int], str]] = {
    "sunlit_clearing": ((110, 200, 250), (254, 243, 199), (34, 197, 94), (21, 128, 61), "sun"),
    "mossy_trail": ((125, 211, 252), (220, 252, 231), (74, 222, 128), (22, 101, 52), "trees"),
    "misty_bamboo_creek": ((165, 243, 252), (236, 253, 245), (52, 211, 153), (6, 95, 70), "creek"),
    "whispering_pines": ((96, 165, 250), (224, 242, 254), (22, 163, 74), (20, 83, 45), "pines"),
    "golden_hollow": ((251, 146, 60), (254, 240, 138), (132, 204, 22), (63, 98, 18), "sun"),
    "rainbow_fern_glade": ((147, 197, 253), (253, 230, 138), (74, 222, 128), (15, 118, 110), "rainbow"),
    "meadow_bridge": ((103, 232, 249), (254, 249, 195), (52, 211, 153), (21, 128, 61), "bridge"),
    "sunset_grove": ((244, 114, 182), (253, 186, 116), (74, 222, 128), (22, 101, 52), "sunset"),
}


def _hex_to_rgb(hex_color: str, fallback: Tuple[int, int, int]) -> Tuple[int, int, int]:
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) == 6:
        try:
            return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))
        except ValueError:
            pass
    return fallback


@dataclass
class CharacterRigLayers:
    """Reusable separated RGBA layers for a character."""

    rig_type: str
    primary: Tuple[int, int, int]
    secondary: Tuple[int, int, int]
    accent: Tuple[int, int, int]
    body: Image.Image
    head: Image.Image
    ear_left: Image.Image
    ear_right: Image.Image
    leg: Image.Image
    arm: Image.Image
    trunk: Image.Image | None = None


def _make_rig_layers(char: CharacterProfile, scale: float = 1.0) -> CharacterRigLayers:
    primary = _hex_to_rgb(char.color_palette[0], (248, 250, 252))
    secondary = _hex_to_rgb(char.color_palette[1] if len(char.color_palette) > 1 else "#F9A8D4", (249, 168, 212))
    accent = _hex_to_rgb(char.color_palette[2] if len(char.color_palette) > 2 else "#38BDF8", (56, 189, 248))
    rig = char.rig_type

    def s(v: int) -> int:
        return max(4, int(round(v * scale)))

    # Body layer (240x240 base)
    body = Image.new("RGBA", (s(240), s(240)), (0, 0, 0, 0))
    bd = ImageDraw.Draw(body)
    if rig == "rabbit":
        # Fluffy cotton tail
        bd.ellipse([s(24), s(135), s(74), s(185)], fill=(255, 255, 255, 255), outline=(203, 213, 225), width=3)
        # Oval torso
        bd.ellipse([s(58), s(65), s(182), s(205)], fill=primary + (255,), outline=(51, 65, 85), width=4)
        # Belly patch
        bd.ellipse([s(82), s(96), s(158), s(188)], fill=(255, 251, 235, 255))
        # Sky-blue scarf
        bd.rounded_rectangle([s(70), s(62), s(170), s(96)], radius=s(14), fill=accent + (255,), outline=(30, 41, 59), width=3)
        bd.polygon([(s(138), s(88)), (s(164), s(132)), (s(136), s(126))], fill=accent + (255,), outline=(30, 41, 59))
    elif rig == "elephant":
        # Cute little tail
        bd.line([(s(48), s(142)), (s(24), s(172))], fill=(51, 65, 85), width=5)
        # Rounded body
        bd.ellipse([s(46), s(58), s(196), s(206)], fill=primary + (255,), outline=(30, 41, 59), width=4)
        # Sunny bandana
        bd.polygon([(s(80), s(72)), (s(160), s(72)), (s(120), s(116))], fill=accent + (255,), outline=(30, 41, 59))
    elif rig == "turtle":
        # Dome shell
        bd.pieslice([s(46), s(68), s(194), s(204)], start=180, end=360, fill=secondary + (255,), outline=(20, 83, 45), width=4)
        bd.ellipse([s(56), s(118), s(184), s(198)], fill=primary + (255,), outline=(20, 83, 45), width=4)
        bd.ellipse([s(92), s(84), s(148), s(122)], fill=accent + (255,))
    else:
        # Generic woodland friend (bird/squirrel/fox/firefly)
        bd.ellipse([s(56), s(64), s(184), s(202)], fill=primary + (255,), outline=(30, 41, 59), width=4)
        bd.rounded_rectangle([s(74), s(70), s(166), s(98)], radius=s(12), fill=accent + (255,))

    # Head layer (200x190 base)
    head = Image.new("RGBA", (s(200), s(190)), (0, 0, 0, 0))
    hd = ImageDraw.Draw(head)
    hd.ellipse([s(26), s(24), s(174), s(166)], fill=primary + (255,), outline=(30, 41, 59), width=4)
    if rig == "rabbit":
        hd.ellipse([s(56), s(98), s(144), s(152)], fill=(255, 251, 235, 255))
        hd.polygon([(s(92), s(106)), (s(108), s(106)), (s(100), s(118))], fill=secondary + (255,))
    elif rig == "bird":
        hd.polygon([(s(90), s(102)), (s(114), s(102)), (s(102), s(124))], fill=(251, 191, 36, 255), outline=(30, 41, 59))

    # Ears (separate layers for independent sway/flap!)
    ear_l = Image.new("RGBA", (s(96), s(140)), (0, 0, 0, 0))
    ear_r = Image.new("RGBA", (s(96), s(140)), (0, 0, 0, 0))
    el = ImageDraw.Draw(ear_l)
    er = ImageDraw.Draw(ear_r)
    if rig == "rabbit":
        el.ellipse([s(24), s(8), s(72), s(132)], fill=primary + (255,), outline=(30, 41, 59), width=4)
        el.ellipse([s(36), s(28), s(60), s(118)], fill=secondary + (255,))
        er.ellipse([s(24), s(8), s(72), s(132)], fill=primary + (255,), outline=(30, 41, 59), width=4)
        er.ellipse([s(36), s(28), s(60), s(118)], fill=secondary + (255,))
    elif rig == "elephant":
        el.ellipse([s(6), s(16), s(88), s(124)], fill=secondary + (255,), outline=(30, 41, 59), width=4)
        el.ellipse([s(22), s(34), s(74), s(106)], fill=(249, 168, 212, 220))
        er.ellipse([s(8), s(16), s(90), s(124)], fill=secondary + (255,), outline=(30, 41, 59), width=4)
        er.ellipse([s(22), s(34), s(74), s(106)], fill=(249, 168, 212, 220))
    else:
        el.polygon([(s(20), s(110)), (s(48), s(26)), (s(76), s(110))], fill=primary + (255,), outline=(30, 41, 59))
        er.polygon([(s(20), s(110)), (s(48), s(26)), (s(76), s(110))], fill=primary + (255,), outline=(30, 41, 59))

    # Trunk layer for elephant
    trunk = None
    if rig == "elephant":
        trunk = Image.new("RGBA", (s(80), s(110)), (0, 0, 0, 0))
        td = ImageDraw.Draw(trunk)
        td.rounded_rectangle([s(24), s(6), s(52), s(82)], radius=s(14), fill=primary + (255,), outline=(30, 41, 59), width=4)
        td.ellipse([s(26), s(64), s(66), s(98)], fill=primary + (255,), outline=(30, 41, 59), width=4)

    # Leg & Arm layers
    leg = Image.new("RGBA", (s(56), s(76)), (0, 0, 0, 0))
    ld = ImageDraw.Draw(leg)
    ld.rounded_rectangle([s(12), s(6), s(44), s(68)], radius=s(14), fill=primary + (255,), outline=(30, 41, 59), width=4)

    arm = Image.new("RGBA", (s(72), s(44)), (0, 0, 0, 0))
    ad = ImageDraw.Draw(arm)
    ad.rounded_rectangle([s(6), s(10), s(66), s(34)], radius=s(12), fill=primary + (255,), outline=(30, 41, 59), width=4)

    return CharacterRigLayers(
        rig_type=rig,
        primary=primary,
        secondary=secondary,
        accent=accent,
        body=body,
        head=head,
        ear_left=ear_left if False else ear_l,
        ear_right=ear_r,
        leg=leg,
        arm=arm,
        trunk=trunk,
    )


def _render_parallax_layers(
    scene: ScenePlan, width: int, height: int
) -> Tuple[Image.Image, Image.Image, Image.Image]:
    """Build 3 parallax layers: static/slow sky, wider midground forest, wider foreground foliage."""
    top_sky, bot_sky, hill_fg, hill_bg, feature = _BACKDROP_THEMES.get(
        scene.forest_backdrop, _BACKDROP_THEMES["sunlit_clearing"]
    )

    # Layer 1: Sky + Sun/Rainbow + Distant Hills (1080x1920)
    sky = Image.new("RGB", (width, height), top_sky)
    sd = ImageDraw.Draw(sky)
    for y in range(0, height, 4):
        t = y / max(1, height - 1)
        r = int(top_sky[0] * (1 - t) + bot_sky[0] * t)
        g = int(top_sky[1] * (1 - t) + bot_sky[1] * t)
        b = int(top_sky[2] * (1 - t) + bot_sky[2] * t)
        sd.rectangle([0, y, width, min(height, y + 4)], fill=(r, g, b))

    # Sun or Sunset orb
    sun_y = int(height * (0.28 if feature == "sunset" else 0.16))
    sun_r = int(width * 0.11)
    sd.ellipse(
        [int(width * 0.72) - sun_r, sun_y - sun_r, int(width * 0.72) + sun_r, sun_y + sun_r],
        fill=(254, 240, 138),
    )
    if feature == "rainbow":
        for idx, col in enumerate([(248, 113, 113), (251, 191, 36), (74, 222, 128), (56, 189, 248)]):
            pad = idx * 18
            sd.arc([80 + pad, 260 + pad, width - 80 - pad, 920 - pad], start=185, end=355, fill=col, width=12)

    # Soft drifting clouds
    for cx, cy, cw in [(220, 260, 180), (560, 340, 220), (840, 220, 160)]:
        sd.ellipse([cx, cy, cx + cw, cy + 72], fill=(255, 255, 255))
        sd.ellipse([cx + 35, cy - 28, cx + cw - 20, cy + 56], fill=(255, 255, 255))

    # Distant mountain/hill silhouette
    sd.ellipse([-200, int(height * 0.50), int(width * 0.9), int(height * 0.95)], fill=hill_bg)
    sd.ellipse([int(width * 0.2), int(height * 0.53), int(width * 1.25), int(height * 0.98)], fill=hill_fg)

    # Layer 2: Midground forest trees + winding path (wider 1360x1920 for horizontal parallax)
    mid_w = width + 280
    mid = Image.new("RGBA", (mid_w, height), (0, 0, 0, 0))
    md = ImageDraw.Draw(mid)

    # Winding warm forest trail
    md.polygon(
        [
            (0, int(height * 0.70)),
            (mid_w, int(height * 0.69)),
            (mid_w, height),
            (0, height),
        ],
        fill=hill_fg + (255,),
    )
    md.polygon(
        [
            (int(mid_w * 0.08), int(height * 0.75)),
            (int(mid_w * 0.92), int(height * 0.74)),
            (int(mid_w * 0.98), int(height * 0.92)),
            (int(mid_w * 0.02), int(height * 0.93)),
        ],
        fill=(253, 230, 138, 220),
    )

    if feature in {"creek", "bridge"}:
        md.rectangle([0, int(height * 0.65), mid_w, int(height * 0.73)], fill=(56, 189, 248, 230))
    if feature == "bridge":
        md.rounded_rectangle([int(mid_w * 0.25), int(height * 0.63), int(mid_w * 0.75), int(height * 0.75)], radius=18, fill=(180, 83, 9, 255))

    # Trees across midground
    tree_xs = [120, 340, 620, 880, 1140, 1280]
    for i, tx in enumerate(tree_xs):
        trunk_top = int(height * (0.36 + (i % 2) * 0.05))
        ground_y = int(height * 0.71)
        md.rounded_rectangle([tx - 24, trunk_top, tx + 24, ground_y], radius=10, fill=(120, 53, 15, 255))
        if feature == "pines":
            md.polygon([(tx, trunk_top - 220), (tx - 130, trunk_top + 40), (tx + 130, trunk_top + 40)], fill=(21, 128, 61, 255))
            md.polygon([(tx, trunk_top - 320), (tx - 105, trunk_top - 70), (tx + 105, trunk_top - 70)], fill=(22, 163, 74, 255))
        else:
            md.ellipse([tx - 135, trunk_top - 180, tx + 135, trunk_top + 60], fill=(34, 197, 94, 245))
            md.ellipse([tx - 95, trunk_top - 230, tx + 105, trunk_top - 20], fill=(74, 222, 128, 245))

    # Layer 3: Foreground framing grass & ferns (wider 1520x1920 moving faster in parallax)
    fg_w = width + 440
    fg = Image.new("RGBA", (fg_w, height), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fg)
    for gx in range(40, fg_w, 120):
        fd.pieslice([gx - 70, height - 220, gx + 70, height + 60], start=195, end=345, fill=(20, 83, 45, 235))
        fd.ellipse([gx + 20, height - 110, gx + 42, height - 88], fill=(250, 204, 21, 240))

    return sky, mid, fg


def _paste_rotated(
    canvas: Image.Image, part: Image.Image, center_xy: Tuple[int, int], angle_deg: float
) -> None:
    rotated = part.rotate(angle_deg, resample=Image.Resampling.BILINEAR, expand=True)
    x = int(center_xy[0] - rotated.width // 2)
    y = int(center_xy[1] - rotated.height // 2)
    canvas.paste(rotated, (x, y), rotated)


def _draw_eyes_and_expression(
    canvas: Image.Image,
    head_cx: int,
    head_cy: int,
    scale: float,
    blinking: bool,
    look_offset_x: float,
    expression: str,
) -> None:
    d = ImageDraw.Draw(canvas, "RGBA")
    eye_dx = int(34 * scale)
    eye_y = head_cy - int(10 * scale)
    eye_r = max(5, int(14 * scale))

    for sx in (-1, 1):
        ex = head_cx + sx * eye_dx
        if blinking:
            d.arc([ex - eye_r, eye_y - 4, ex + eye_r, eye_y + 10], start=10, end=170, fill=(15, 23, 42, 255), width=4)
        else:
            d.ellipse([ex - eye_r, eye_y - eye_r, ex + eye_r, eye_y + eye_r], fill=(255, 255, 255, 255), outline=(15, 23, 42, 255), width=2)
            pr = max(3, int(eye_r * 0.55))
            px = int(ex + look_offset_x * eye_r * 0.45)
            d.ellipse([px - pr, eye_y - pr, px + pr, eye_y + pr], fill=(15, 23, 42, 255))
            d.ellipse([px - pr // 2, eye_y - pr // 2, px, eye_y], fill=(255, 255, 255, 255))

    # Mouth & cheeks based on expression
    my = head_cy + int(28 * scale)
    mw = int(26 * scale)
    if expression == "sad":
        d.arc([head_cx - mw, my, head_cx + mw, my + int(22 * scale)], start=195, end=345, fill=(15, 23, 42, 255), width=4)
        d.line([(head_cx - eye_dx - 12, eye_y - eye_r - 6), (head_cx - eye_dx + 10, eye_y - eye_r - 12)], fill=(15, 23, 42, 255), width=3)
        d.line([(head_cx + eye_dx - 10, eye_y - eye_r - 12), (head_cx + eye_dx + 12, eye_y - eye_r - 6)], fill=(15, 23, 42, 255), width=3)
    elif expression == "curious":
        d.ellipse([head_cx - int(8 * scale), my - int(4 * scale), head_cx + int(8 * scale), my + int(12 * scale)], outline=(15, 23, 42, 255), width=4)
    else:
        d.arc([head_cx - mw, my - int(10 * scale), head_cx + mw, my + int(18 * scale)], start=15, end=165, fill=(15, 23, 42, 255), width=4)
        cheek_r = max(4, int(10 * scale))
        for sx in (-1, 1):
            cx = head_cx + sx * int(46 * scale)
            d.ellipse([cx - cheek_r, my - cheek_r, cx + cheek_r, my + cheek_r], fill=(251, 113, 133, 150))


class Layered2DCharacterAnimator(VideoGeneratorEngine):
    """Genuine procedural layered 2D character animation engine (24 fps, FFmpeg raw pipe).

    Labeled explicitly as `procedural_layered_2d_animation` (is_ai_video_generation=False).
    """

    def generate_scene_clip(
        self,
        scene: ScenePlan,
        image_path: Path,
        width: int,
        height: int,
        output_path: Path,
        characters: List[CharacterProfile] | None = None,
    ) -> EngineArtifact:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        fps = 24
        total_frames = max(24, int(round(scene.duration_seconds * fps)))

        # Render animation canvas at 720x1280 (or scaled 2/3) then scale cleanly to 1080x1920 in FFmpeg
        # OR render natively when <=720p for 3x faster CPU throughput with identical sharp vector art!
        render_w = min(width, 720) if width >= 1080 and height > width else (min(width, 1280) if width >= 1920 else width)
        render_h = int(round(render_w * (height / float(width))))
        scale_factor = render_w / 1080.0 if height > width else render_w / 1920.0

        sky_layer, mid_layer, fg_layer = _render_parallax_layers(scene, render_w, render_h)
        active_chars = characters or []
        rigs = [
            _make_rig_layers(
                c,
                scale=(1.28 if c.rig_type == "elephant" else 1.12) * scale_factor,
            )
            for c in active_chars
        ]

        stderr_path = output_path.with_suffix(".ffmpeg.log")
        vf_scale = f"scale={width}:{height}:flags=lanczos" if (render_w != width or render_h != height) else "null"
        cmd = [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-vcodec",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{render_w}x{render_h}",
            "-r",
            str(fps),
            "-i",
            "pipe:0",
            "-vf",
            vf_scale,
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            str(output_path),
        ]

        with stderr_path.open("w", encoding="utf-8") as log_f:
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=log_f)
            assert proc.stdin is not None
            try:
                for frame_idx in range(total_frames):
                    t = frame_idx / float(fps)
                    progress = frame_idx / float(max(1, total_frames - 1))

                    pan_dir = -1.0 if scene.camera_motion == "pan_left" else 1.0
                    mid_span = max(0, mid_layer.width - render_w)
                    fg_span = max(0, fg_layer.width - render_w)
                    mid_crop_x = int(mid_span * 0.5 - pan_dir * (mid_span * 0.38) * (progress - 0.5))
                    fg_crop_x = int(fg_span * 0.5 - pan_dir * (fg_span * 0.42) * (progress - 0.5))
                    mid_crop_x = max(0, min(mid_span, mid_crop_x))
                    fg_crop_x = max(0, min(fg_span, fg_crop_x))

                    frame = sky_layer.copy()
                    mid_view = mid_layer.crop((mid_crop_x, 0, mid_crop_x + render_w, render_h))
                    frame.paste(mid_view, (0, 0), mid_view)

                    present_set = set(scene.characters_present)
                    char_slots = [
                        (idx, char, rig)
                        for idx, (char, rig) in enumerate(zip(active_chars, rigs))
                        if not present_set or char.name in present_set
                    ]
                    if not char_slots and active_chars:
                        char_slots = [(0, active_chars[0], rigs[0])]

                    for slot_idx, (orig_idx, char, rig) in enumerate(char_slots):
                        scale = (1.28 if rig.rig_type == "elephant" else 1.12) * scale_factor
                        base_y = int(render_h * (0.71 if rig.rig_type == "elephant" else 0.74))

                        if scene.character_action == "walk_in":
                            cx = int(render_w * (0.18 + 0.34 * progress))
                            stride = math.sin(2.0 * math.pi * 2.2 * t)
                            bob = abs(stride) * 14.0 * scale_factor
                        elif scene.character_action == "walk_together":
                            spacing = int(240 * scale_factor) if len(char_slots) > 1 else 0
                            offset_s = -spacing // 2 if slot_idx == 0 else spacing // 2
                            cx = int(render_w * (0.28 + 0.44 * progress)) + offset_s
                            stride = math.sin(2.0 * math.pi * 2.0 * t + slot_idx * 0.8)
                            bob = abs(stride) * 12.0 * scale_factor
                        elif scene.character_action == "comfort":
                            cx = int(render_w * (0.37 if slot_idx == 0 else 0.61))
                            stride = 0.2 * math.sin(2.0 * math.pi * 1.1 * t)
                            bob = 4.0 * scale_factor * math.sin(2.0 * math.pi * 1.1 * t)
                        elif scene.character_action == "celebrate":
                            cx = int(render_w * (0.35 + slot_idx * 0.30)) if len(char_slots) > 1 else int(render_w * 0.5)
                            stride = math.sin(2.0 * math.pi * 3.0 * t + slot_idx)
                            bob = abs(stride) * 24.0 * scale_factor
                        else:
                            cx = int(render_w * (0.35 + slot_idx * 0.30)) if len(char_slots) > 1 else int(render_w * 0.5)
                            stride = 0.35 * math.sin(2.0 * math.pi * 1.4 * t + slot_idx)
                            bob = 6.0 * scale_factor * abs(math.sin(2.0 * math.pi * 1.2 * t))

                        cy = int(base_y - bob)

                        blink_phase = (t + orig_idx * 1.1) % 3.1
                        blinking = blink_phase < 0.16

                        if scene.character_action in {"look_around", "search"}:
                            look_x = math.sin(2.0 * math.pi * 0.65 * t)
                            head_tilt = 7.0 * math.sin(2.0 * math.pi * 0.65 * t)
                        else:
                            look_x = 0.25 * math.sin(2.0 * math.pi * 0.4 * t)
                            head_tilt = 4.0 * math.sin(2.0 * math.pi * 1.2 * t)

                        ear_flap = 12.0 * math.sin(2.0 * math.pi * 2.4 * t + orig_idx)
                        if scene.expression == "sad":
                            ear_flap -= 18.0

                        leg_angle = stride * 26.0
                        _paste_rotated(frame, rig.leg, (cx - int(32 * scale), cy + int(76 * scale)), leg_angle)
                        _paste_rotated(frame, rig.leg, (cx + int(32 * scale), cy + int(76 * scale)), -leg_angle)

                        _paste_rotated(frame, rig.body, (cx, cy), stride * 3.0)

                        arm_angle = (
                            35.0 + 22.0 * math.sin(2.0 * math.pi * 2.8 * t)
                            if scene.character_action in {"celebrate", "wave", "comfort"}
                            else -stride * 22.0
                        )
                        _paste_rotated(frame, rig.arm, (cx + int(72 * scale), cy - int(6 * scale)), arm_angle)

                        head_cx = cx
                        head_cy = cy - int(112 * scale)
                        if rig.rig_type == "elephant":
                            _paste_rotated(frame, rig.ear_left, (head_cx - int(84 * scale), head_cy), ear_flap)
                            _paste_rotated(frame, rig.ear_right, (head_cx + int(84 * scale), head_cy), -ear_flap)
                        elif rig.rig_type == "rabbit":
                            _paste_rotated(frame, rig.ear_left, (head_cx - int(30 * scale), head_cy - int(94 * scale)), 10.0 + ear_flap * 0.5)
                            _paste_rotated(frame, rig.ear_right, (head_cx + int(30 * scale), head_cy - int(94 * scale)), -10.0 - ear_flap * 0.5)

                        _paste_rotated(frame, rig.head, (head_cx, head_cy), head_tilt)

                        if rig.trunk is not None:
                            trunk_angle = 12.0 * math.sin(2.0 * math.pi * 1.5 * t)
                            _paste_rotated(frame, rig.trunk, (head_cx + int(12 * scale), head_cy + int(56 * scale)), trunk_angle)

                        char_expr = (
                            "sad"
                            if (scene.expression == "sad" and rig.rig_type == "elephant")
                            else ("curious" if (scene.expression == "sad" and rig.rig_type == "rabbit") else scene.expression)
                        )
                        _draw_eyes_and_expression(
                            frame,
                            head_cx=head_cx,
                            head_cy=head_cy,
                            scale=scale,
                            blinking=blinking,
                            look_offset_x=look_x,
                            expression=char_expr,
                        )

                    fg_view = fg_layer.crop((fg_crop_x, 0, fg_crop_x + render_w, render_h))
                    frame.paste(fg_view, (0, 0), fg_view)
                    proc.stdin.write(frame.tobytes())
            finally:
                proc.stdin.close()

        ret = proc.wait(timeout=180)
        stderr_out = stderr_path.read_text(encoding="utf-8", errors="ignore") if stderr_path.exists() else ""
        stderr_path.unlink(missing_ok=True)
        if ret != 0:
            raise RuntimeError(f"FFmpeg layered 2D animation encoding failed: {stderr_out[-400:]}")

        return EngineArtifact(
            asset_type="video",
            file_path=output_path,
            provider_name="procedural_layered_2d_animator",
            model_id="nexus_layered_rig_2d_v1",
            license_name="MIT (NEXUS Original Code)",
            commercial_use_allowed=True,
            is_fallback=True,
            fallback_disclosure=(
                "Procedural layered 2D character animation (body/head/ears/eyes/limbs/expression layers + 3-plane parallax), "
                "NOT neural AI video generation."
            ),
            duration_seconds=scene.duration_seconds,
            metadata={
                "is_ai_video_generation": False,
                "rendering_mode": "procedural_layered_2d_animation",
                "camera_motion": scene.camera_motion,
                "character_action": scene.character_action,
                "expression": scene.expression,
                "forest_backdrop": scene.forest_backdrop,
                "width": width,
                "height": height,
                "fps": fps,
                "total_frames": total_frames,
            },
        )
