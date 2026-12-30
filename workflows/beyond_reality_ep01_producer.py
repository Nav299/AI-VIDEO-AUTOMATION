"""Zero-cost local producer for Beyond Reality Studio — Episode 001:
'What If Earth Stopped Spinning for 5 Seconds?'

Uses exclusively local free tools/models:
- Kokoro-82M ONNX (`kokoro-v1.0.int8.onnx`, voice `bm_george`) for documentary narration
- ProceduralMusicEngine (MIT) for original documentary mystery score
- Custom synthesized cinematic SFX (brake sub-bass, supersonic wind, ocean surge, snap-back pulse)
- Vectorized NumPy + Pillow 1080x1920 @ 24fps 6-scene procedural science animation
- FFmpeg sidechain-ducked audio mix (-16 LUFS), ASS/SRT speech-locked subtitles, and 1280x720 thumbnail
"""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
import wave
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np
from kokoro_onnx import Kokoro
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from engines.audio_engines import ProceduralMusicEngine, read_wav_duration
from engines.captions_and_render import _fmt_ass_time, _fmt_srt_time, _load_font, _split_caption_chunks


ROOT = Path(r"C:\Users\navee\Desktop\NEXUS-AI-STUDIO")
OUT_DIR = ROOT / "Beyond_Reality" / "episode_001"
KOKORO_MODEL = ROOT / "models" / "weights" / "kokoro" / "kokoro-v1.0.int8.onnx"
KOKORO_VOICES = ROOT / "models" / "weights" / "kokoro" / "voices-v1.0.bin"

WIDTH = 1080
HEIGHT = 1920
FPS = 24


@dataclass(frozen=True)
class SceneSpec:
    scene_index: int
    code: str
    title: str
    hud_tag: str
    hud_metric: str
    narration: str
    lead_pad_s: float = 0.35
    tail_pad_s: float = 0.65


SCENES: Tuple[SceneSpec, ...] = (
    SceneSpec(
        scene_index=1,
        code="hook",
        title="HYPOTHETICAL SCENARIO",
        hud_tag="THOUGHT EXPERIMENT  //  T = 0.00s",
        hud_metric="EQUATORIAL SPIN: 1,670 KM/H (465 M/S)",
        narration=(
            "This is a hypothetical scenario. Earth cannot hit the brakes, "
            "but imagine its solid crust stopped spinning for five seconds."
        ),
        lead_pad_s=0.30,
        tail_pad_s=0.45,
    ),
    SceneSpec(
        scene_index=2,
        code="inertia",
        title="INERTIA UNLEASHED",
        hud_tag="MOMENTUM CONSERVATION  //  0.00s - 1.50s",
        hud_metric="v(lat) = 465 x cos(lat) m/s",
        narration=(
            "At the equator, Earth races east at 1,670 kilometers per hour. "
            "By inertia, air, oceans, and objects would keep flying east at 465 meters per second."
        ),
        lead_pad_s=0.20,
        tail_pad_s=0.40,
    ),
    SceneSpec(
        scene_index=3,
        code="supersonic",
        title="SUPERSONIC ATMOSPHERE",
        hud_tag="ATMOSPHERIC SHEAR  //  1.50s - 3.00s",
        hud_metric="WIND SPEED: MACH 1.35+  (465 M/S)",
        narration=(
            "That exceeds the speed of sound. Supersonic winds would scour continents, "
            "generate intense friction heat, and trigger global shockwaves in seconds."
        ),
        lead_pad_s=0.20,
        tail_pad_s=0.40,
    ),
    SceneSpec(
        scene_index=4,
        code="tsunami",
        title="EASTWARD MEGATSUNAMIS",
        hud_tag="OCEANIC INERTIA  //  3.00s - 4.20s",
        hud_metric="EASTWARD SURGE: BILLIONS OF TONS",
        narration=(
            "Earth's oceans would not stop either. Billions of tons of water would surge east, "
            "driving massive inertia tsunamis deep across coastlines."
        ),
        lead_pad_s=0.20,
        tail_pad_s=0.40,
    ),
    SceneSpec(
        scene_index=5,
        code="snapback",
        title="FIVE-SECOND SNAP-BACK",
        hud_tag="ROTATION RESUMES  //  T = 5.00s",
        hud_metric="REVERSE IMPULSE: +1,670 KM/H",
        narration=(
            "At five seconds, when Earth's crust snapped back to full speed, "
            "air and oceans would slam in reverse, doubling planetary chaos and stress."
        ),
        lead_pad_s=0.20,
        tail_pad_s=0.40,
    ),
    SceneSpec(
        scene_index=6,
        code="aftermath",
        title="FIVE SECONDS CHANGES EVERYTHING",
        hud_tag="AFTERMATH  //  HYPOTHETICAL SUMMARY",
        hud_metric="EARTH'S STEADY SPIN PROTECTS LIFE",
        narration=(
            "Long after those five seconds, megastorms and tsunamis would reshape our world. "
            "Every quiet breath depends on Earth never stopping."
        ),
        lead_pad_s=0.20,
        tail_pad_s=0.70,
    ),
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def write_wav_mono(path: Path, samples: np.ndarray, sr: int = 24000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(samples, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def synthesize_narration_tracks(audio_dir: Path) -> Tuple[List[Path], List[Tuple[float, float, float]]]:
    """Synthesize padded narration WAVs with Kokoro-82M and calibrate total runtime into 55.0-60.0s."""
    kokoro = Kokoro(str(KOKORO_MODEL), str(KOKORO_VOICES))
    sr = 24000

    def _run_pass(tts_speed: float) -> Tuple[List[Tuple[np.ndarray, float, float]], int]:
        items: List[Tuple[np.ndarray, float, float]] = []
        local_sr = sr
        for sc in SCENES:
            raw, sample_rate = kokoro.create(sc.narration, voice="bm_george", speed=tts_speed, lang="en-us")
            if sample_rate != local_sr:
                local_sr = sample_rate
            arr = np.asarray(raw, dtype=np.float64)
            peak = float(np.max(np.abs(arr))) if len(arr) else 1.0
            if peak > 0.01:
                arr = arr * (0.88 / peak)
            items.append((arr, sc.lead_pad_s, sc.tail_pad_s))
        return items, local_sr

    speed = 1.08
    items, sr = _run_pass(speed)
    raw_total = sum(len(a) / float(sr) + lp + tp for a, lp, tp in items)
    if raw_total > 59.2:
        speed = min(1.22, round(speed * (raw_total / 57.5), 3))
        items, sr = _run_pass(speed)
    elif raw_total < 55.4:
        speed = max(0.96, round(speed * (raw_total / 57.2), 3))
        items, sr = _run_pass(speed)

    wav_paths: List[Path] = []
    timings: List[Tuple[float, float, float]] = []
    for sc, (arr, lp, tp) in zip(SCENES, items):
        speech_dur = len(arr) / float(sr)
        lead = np.zeros(int(round(lp * sr)), dtype=np.float64)
        tail = np.zeros(int(round(tp * sr)), dtype=np.float64)
        full = np.concatenate([lead, arr, tail])
        wav_p = audio_dir / f"narration_scene_{sc.scene_index:02d}.wav"
        write_wav_mono(wav_p, full, sr)
        clip_dur = round(len(full) / float(sr), 3)
        wav_paths.append(wav_p)
        timings.append((clip_dur, lp, round(speech_dur, 3)))
        print(f"TTS Scene {sc.scene_index} (speed={speed:.2f}): speech={speech_dur:.2f}s, clip={clip_dur:.2f}s -> {wav_p.name}")

    # Exact 55.5-59.5s envelope adjustment
    total = sum(t[0] for t in timings)
    if total < 55.5:
        delta = 57.0 - total
        last_p = wav_paths[-1]
        with wave.open(str(last_p), "rb") as wf:
            raw_last = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float64) / 32767.0
            last_sr = wf.getframerate()
        write_wav_mono(last_p, np.concatenate([raw_last, np.zeros(int(round(delta * last_sr)), dtype=np.float64)]), last_sr)
        c_dur, l_pad, s_dur = timings[-1]
        timings[-1] = (round(c_dur + delta, 3), l_pad, s_dur)
    elif total > 59.6:
        # Trim excess tail silence proportionally (leaving >= 0.20s tail per scene)
        excess = total - 58.8
        for i in range(len(wav_paths)):
            if excess <= 0:
                break
            c_dur, l_pad, s_dur = timings[i]
            cur_tail = max(0.0, c_dur - l_pad - s_dur)
            cut = min(excess, max(0.0, cur_tail - 0.18))
            if cut > 0.02:
                with wave.open(str(wav_paths[i]), "rb") as wf:
                    arr_w = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float64) / 32767.0
                    w_sr = wf.getframerate()
                keep = max(1, len(arr_w) - int(round(cut * w_sr)))
                write_wav_mono(wav_paths[i], arr_w[:keep], w_sr)
                timings[i] = (round(keep / float(w_sr), 3), l_pad, s_dur)
                excess -= cut
    return wav_paths, timings


def synthesize_scifi_sfx_bed(timings: Sequence[Tuple[float, float, float]], sfx_path: Path, sr: int = 24000) -> Path:
    """Synthesize aligned sci-fi SFX (brake thump, supersonic wind shear, ocean surge, 5s snap pulse)."""
    total_dur = sum(t[0] for t in timings)
    n = int(round(total_dur * sr))
    sig = np.zeros(n, dtype=np.float64)
    rng = np.random.default_rng(202612)

    # Compute scene start offsets
    offsets: List[float] = []
    cur = 0.0
    for dur, _, _ in timings:
        offsets.append(cur)
        cur += dur

    def _filtered_noise(length: int, alpha: float) -> np.ndarray:
        w = rng.normal(0.0, 1.0, length)
        out = np.zeros(length, dtype=np.float64)
        acc = 0.0
        for i in range(length):
            acc = (1.0 - alpha) * acc + alpha * w[i]
            out[i] = acc
        mx = float(np.max(np.abs(out))) or 1.0
        return out / mx

    # Scene 1 brake impact at +5.2s
    brake_t = offsets[0] + min(5.2, timings[0][0] - 1.5)
    b0 = int(brake_t * sr)
    blen = min(n - b0, int(1.8 * sr))
    if blen > 100:
        t = np.linspace(0.0, blen / sr, blen, endpoint=False)
        freq = 92.0 * np.exp(-1.8 * t) + 32.0
        sig[b0:b0 + blen] += 0.42 * np.exp(-2.1 * t) * np.sin(2.0 * np.pi * freq * t)

    # Scene 3 supersonic wind roar
    s3_0 = int(offsets[2] * sr)
    s3_len = min(n - s3_0, int(timings[2][0] * sr))
    if s3_len > 100:
        t = np.linspace(0.0, s3_len / sr, s3_len, endpoint=False)
        env = np.sin(np.pi * np.clip(t / (s3_len / sr), 0.0, 1.0)) ** 0.7
        sig[s3_0:s3_0 + s3_len] += 0.22 * env * _filtered_noise(s3_len, 0.09)

    # Scene 4 deep ocean surge
    s4_0 = int(offsets[3] * sr)
    s4_len = min(n - s4_0, int(timings[3][0] * sr))
    if s4_len > 100:
        t = np.linspace(0.0, s4_len / sr, s4_len, endpoint=False)
        env = (0.55 + 0.45 * np.sin(2.0 * np.pi * 0.45 * t)) * np.sin(np.pi * np.clip(t / (s4_len / sr), 0.0, 1.0))
        sig[s4_0:s4_0 + s4_len] += 0.24 * env * _filtered_noise(s4_len, 0.035)

    # Scene 5 snap-back impact
    s5_0 = int((offsets[4] + 0.4) * sr)
    s5_len = min(n - s5_0, int(2.2 * sr))
    if s5_len > 100:
        t = np.linspace(0.0, s5_len / sr, s5_len, endpoint=False)
        sig[s5_0:s5_0 + s5_len] += 0.38 * np.exp(-1.9 * t) * np.sin(2.0 * np.pi * (110.0 * np.exp(-1.2 * t) + 38.0) * t)
        sig[s5_0:s5_0 + s5_len] += 0.16 * np.exp(-2.8 * t) * _filtered_noise(s5_len, 0.22)

    # Subtle ambient space drone throughout
    t_all = np.linspace(0.0, total_dur, n, endpoint=False)
    sig += 0.035 * np.sin(2.0 * np.pi * 55.0 * t_all) + 0.02 * np.sin(2.0 * np.pi * 82.41 * t_all)
    peak = float(np.max(np.abs(sig))) or 1.0
    if peak > 0.75:
        sig = sig * (0.75 / peak)
    write_wav_mono(sfx_path, sig, sr)
    return sfx_path


def build_subtitles(timings: Sequence[Tuple[float, float, float]], srt_path: Path, ass_path: Path) -> None:
    """Generate speech-locked SRT and ASS subtitles matching narration WAV windows."""
    cursor = 0.0
    cue_idx = 1
    srt_lines: List[str] = []
    ass_events: List[str] = []

    for sc, (clip_dur, pad_start, speech_dur) in zip(SCENES, timings):
        speech_start = cursor + pad_start
        chunks = _split_caption_chunks(sc.narration, max_chars=34)
        total_words = max(1, sum(len(c.split()) for c in chunks))
        sub_cursor = speech_start
        for ch in chunks:
            ratio = len(ch.split()) / float(total_words)
            dur = max(0.75, speech_dur * ratio)
            end_t = min(cursor + clip_dur - 0.12, sub_cursor + dur)
            srt_lines.append(f"{cue_idx}\n{_fmt_srt_time(sub_cursor)} --> {_fmt_srt_time(end_t)}\n{ch}\n")
            ass_events.append(f"Dialogue: 0,{_fmt_ass_time(sub_cursor)},{_fmt_ass_time(end_t)},Default,,0,0,0,,{ch}")
            cue_idx += 1
            sub_cursor = end_t
        cursor += clip_dur

    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")
    ass_header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {WIDTH}
PlayResY: {HEIGHT}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Segoe UI,56,&H00FFFFFF,&H0038BDF8,&H00060B18,&HAA060B18,1,0,0,0,100,100,0,0,1,4,2,2,64,64,250,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ass_path.write_text(ass_header + "\n".join(ass_events) + "\n", encoding="utf-8")


def _make_space_backdrop(seed: int, tint: Tuple[int, int, int]) -> Image.Image:
    """Create a deep-space 1080x1920 backdrop with subtle nebula glow and crisp starfield."""
    rng = np.random.default_rng(seed)
    yy = np.linspace(0.0, 1.0, HEIGHT, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, WIDTH, dtype=np.float32)[None, :]
    r_dist = np.sqrt(((xx - 0.5) * 1.1) ** 2 + ((yy - 0.43) * 1.4) ** 2)
    glow = np.exp(-3.4 * r_dist ** 2)

    img = np.zeros((HEIGHT, WIDTH, 3), dtype=np.float32)
    img[:, :, 0] = 5 + tint[0] * 0.25 * glow
    img[:, :, 1] = 8 + tint[1] * 0.28 * glow
    img[:, :, 2] = 18 + tint[2] * 0.38 * glow

    # Starfield
    star_count = 260
    sx = rng.integers(0, WIDTH, size=star_count)
    sy = rng.integers(0, HEIGHT, size=star_count)
    sb = rng.uniform(110, 255, size=star_count)
    for x, y, b in zip(sx, sy, sb):
        img[y, x] = [b * 0.9, b * 0.95, b]
        if b > 215 and x + 1 < WIDTH and y + 1 < HEIGHT:
            img[y, x + 1] = [b * 0.6, b * 0.65, b * 0.7]
            img[y + 1, x] = [b * 0.6, b * 0.65, b * 0.7]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB")


def _precompute_earth_base(radius: int = 330) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Precompute 3D sphere normal/UV grid for fast animated Earth rendering."""
    size = radius * 2 + 60
    c = size // 2
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    nx = (x - c) / float(radius)
    ny = (y - c) / float(radius)
    r2 = nx ** 2 + ny ** 2
    mask = r2 <= 1.0
    nz = np.sqrt(np.maximum(0.0, 1.0 - r2))
    # Day/night terminator lighting from upper-left
    light = np.clip(0.22 + 0.85 * (-0.52 * nx - 0.30 * ny + 0.80 * nz), 0.08, 1.0)
    # Atmosphere rim
    rim = np.exp(-18.0 * np.maximum(0.0, np.sqrt(r2) - 0.98) ** 2) * (r2 <= 1.15)
    lon_base = np.arctan2(nx, np.maximum(1e-4, nz))
    lat_base = np.arcsin(np.clip(ny, -1.0, 1.0))
    return mask, light, np.stack([lon_base, lat_base, rim], axis=-1)


def _render_earth_patch(
    mask: np.ndarray,
    light: np.ndarray,
    coords: np.ndarray,
    spin_rad: float,
    alert_mix: float = 0.0,
    storm_boost: float = 0.0,
) -> Image.Image:
    """Render an RGBA illuminated rotating Earth sphere with stylized continents & atmosphere glow."""
    lon = coords[:, :, 0] + spin_rad
    lat = coords[:, :, 1]
    rim = coords[:, :, 2]

    # Procedural continents via multi-harmonic spherical fields (fast, realistic ocean/land look)
    land_val = (
        0.55 * np.sin(2.0 * lon + 0.4) * np.cos(2.0 * lat - 0.2)
        + 0.32 * np.cos(3.0 * lon - 1.1) * np.sin(3.0 * lat + 0.5)
        + 0.22 * np.sin(5.0 * lon + 2.0 * lat)
    )
    is_land = (land_val > 0.14) & mask
    is_polar = (np.abs(lat) > (1.32 + 0.05 * np.sin(5.0 * lon))) & mask
    clouds = (np.sin(4.0 * lon - 0.6 * spin_rad + 2.2 * lat) + np.cos(6.0 * lon + 3.5 * lat)) > (1.15 - 0.55 * storm_boost)

    h, w = mask.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    # Ocean deep blue
    r = np.where(mask, 16.0, 0.0)
    g = np.where(mask, 78.0, 0.0)
    b = np.where(mask, 168.0, 0.0)
    # Land emerald/olive
    r = np.where(is_land, 46.0, r)
    g = np.where(is_land, 128.0, g)
    b = np.where(is_land, 74.0, b)
    # Polar ice caps
    r = np.where(is_polar, 215.0, r)
    g = np.where(is_polar, 230.0, g)
    b = np.where(is_polar, 245.0, b)
    # Clouds
    c_mask = clouds & mask
    r = np.where(c_mask, r * 0.45 + 245.0 * 0.55, r)
    g = np.where(c_mask, g * 0.45 + 248.0 * 0.55, g)
    b = np.where(c_mask, b * 0.45 + 255.0 * 0.55, b)

    # Apply directional sun shading + optional alert red/amber tint
    r = r * light * (1.0 + 0.45 * alert_mix)
    g = g * light * (1.0 - 0.18 * alert_mix)
    b = b * light * (1.0 - 0.25 * alert_mix)

    # Atmosphere halo outside/on limb
    r = np.where(mask, r, 56.0 + 180.0 * alert_mix)
    g = np.where(mask, g, 189.0 * (1.0 - 0.55 * alert_mix))
    b = np.where(mask, b, 248.0 * (1.0 - 0.65 * alert_mix))
    alpha = np.where(mask, 255.0, np.clip(rim * 210.0, 0.0, 255.0))

    rgba[:, :, 0] = np.clip(r, 0, 255).astype(np.uint8)
    rgba[:, :, 1] = np.clip(g, 0, 255).astype(np.uint8)
    rgba[:, :, 2] = np.clip(b, 0, 255).astype(np.uint8)
    rgba[:, :, 3] = np.clip(alpha, 0, 255).astype(np.uint8)
    return Image.fromarray(rgba, mode="RGBA")


def render_scene_clip(
    sc: SceneSpec,
    duration_s: float,
    out_mp4: Path,
    earth_geom: Tuple[np.ndarray, np.ndarray, np.ndarray],
) -> Path:
    """Render one 1080x1920 @ 24fps animated science scene piped via RGB24 directly to FFmpeg."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    total_frames = max(24, int(round(duration_s * FPS)))
    tints = {
        1: (40, 120, 220),
        2: (220, 120, 40),
        3: (240, 90, 40),
        4: (30, 160, 230),
        5: (220, 70, 90),
        6: (50, 150, 220),
    }
    bg_base = _make_space_backdrop(9000 + sc.scene_index, tints.get(sc.scene_index, (50, 130, 220)))
    mask, light, coords = earth_geom
    font_title = _load_font(52)
    font_tag = _load_font(30)
    font_metric = _load_font(36)
    font_small = _load_font(28)

    cmd = [
        "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{WIDTH}x{HEIGHT}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    cx, cy = WIDTH // 2, 860
    for fidx in range(total_frames):
        p = fidx / float(max(1, total_frames - 1))
        t_sec = fidx / float(FPS)
        frame = bg_base.copy()
        draw = ImageDraw.Draw(frame, "RGBA")

        # Earth spin logic per scene
        if sc.scene_index == 1:
            # Spinning until t=4.2s, then abrupt stop + brake flash
            stop_p = min(1.0, 4.2 / max(1.0, duration_s))
            if p < stop_p:
                spin = p * 2.2
                alert = 0.0
            else:
                spin = stop_p * 2.2
                alert = max(0.0, 1.0 - (p - stop_p) * 2.2)
            earth_img = _render_earth_base_frame(mask, light, coords, spin, alert_mix=alert * 0.7, storm_boost=0.0)
        elif sc.scene_index in (2, 3, 4):
            # Crust frozen (spin constant), atmosphere/ocean storm boosting
            earth_img = _render_earth_base_frame(mask, light, coords, spin_rad=1.25, alert_mix=0.35, storm_boost=0.45 + 0.4 * p)
        elif sc.scene_index == 5:
            # Snap-back rotation resumes violently
            spin = 1.25 + (max(0.0, p - 0.18) ** 1.4) * 3.5
            flash = max(0.0, 1.0 - abs(p - 0.18) * 5.0)
            earth_img = _render_earth_base_frame(mask, light, coords, spin_rad=spin, alert_mix=0.45 + 0.5 * flash, storm_boost=0.9)
        else:
            spin = 4.0 + p * 1.4
            earth_img = _render_earth_base_frame(mask, light, coords, spin_rad=spin, alert_mix=0.10, storm_boost=0.75 * (1.0 - 0.3 * p))

        ex = cx - earth_img.width // 2
        ey = cy - earth_img.height // 2
        frame.paste(earth_img, (ex, ey), earth_img)

        # Scene-specific physics visualizations
        if sc.scene_index == 1 and p >= min(1.0, 4.2 / max(1.0, duration_s)):
            rr = int(340 + ((p * 8.0) % 1.0) * 180)
            draw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=(248, 113, 113, 210), width=6)
            draw.text((cx - 175, cy - 26), "ROTATION: 0.00 M/S", fill=(254, 202, 202, 240), font=font_metric)

        elif sc.scene_index == 2:
            # Eastward velocity vectors proportional to cos(latitude)
            for dy, lat_lbl, v_len in [(-190, "60N: 835 km/h", 140), (-95, "30N: 1,446 km/h", 230), (0, "EQ: 1,670 km/h", 290), (95, "30S: 1,446 km/h", 230), (190, "60S: 835 km/h", 140)]:
                shift = int((p * 120) % 60)
                y0 = cy + dy
                x0 = cx - 40 + shift
                x1 = x0 + v_len
                draw.line([(x0, y0), (x1, y0)], fill=(56, 189, 248, 235), width=7)
                draw.polygon([(x1 + 18, y0), (x1 - 4, y0 - 12), (x1 - 4, y0 + 12)], fill=(56, 189, 248, 245))
                draw.text((90, y0 - 16), lat_lbl, fill=(186, 230, 253, 235), font=font_small)

        elif sc.scene_index == 3:
            # Supersonic atmospheric wind shear streaks & Mach cone
            for i in range(18):
                sy = 540 + (i * 37) % 640
                sx = int(((i * 193 + p * 1900) % (WIDTH + 400)) - 200)
                wlen = 160 + (i % 4) * 55
                col = (251, 146, 60, 210) if i % 2 == 0 else (56, 189, 248, 200)
                draw.line([(sx, sy), (sx + wlen, sy)], fill=col, width=5)
            # Mach shock ring
            mr = int(340 + 70 * math.sin(p * math.pi * 3))
            draw.arc([cx - mr, cy - mr, cx + mr, cy + mr], start=-55, end=55, fill=(251, 191, 36, 220), width=8)
            draw.text((cx - 170, cy + 370), "MACH 1.35+ SHOCKWAVE", fill=(253, 224, 71, 240), font=font_metric)

        elif sc.scene_index == 4:
            # Eastward ocean surge waves across lower globe / horizon
            for layer, (base_y, amp, col) in enumerate([(1160, 38, (14, 165, 233, 190)), (1220, 48, (2, 132, 199, 215)), (1285, 32, (56, 189, 248, 230))]):
                pts: List[Tuple[int, int]] = [(0, 1420)]
                for x in range(0, WIDTH + 30, 30):
                    wy = int(base_y + amp * math.sin(0.012 * x - p * 14.0 + layer * 1.4))
                    pts.append((x, wy))
                pts.append((WIDTH, 1420))
                draw.polygon(pts, fill=col)
            draw.text((135, 1105), "EASTWARD OCEAN SURGE  >>>", fill=(224, 242, 254, 245), font=font_metric)

        elif sc.scene_index == 5:
            # Violent opposing shear vectors & 5.00s snap-back pulse
            for i in range(6):
                y0 = 640 + i * 85
                x_left = cx - 260 + int(math.sin(p * 12 + i) * 30)
                x_right = cx + 260 - int(math.sin(p * 12 + i) * 30)
                draw.line([(cx, y0), (x_right, y0)], fill=(56, 189, 248, 220), width=6)
                draw.line([(cx, y0 + 18), (x_left, y0 + 18)], fill=(248, 113, 113, 220), width=6)
            draw.text((cx - 175, cy + 375), "5.00s REVERSE IMPULSE", fill=(254, 202, 202, 245), font=font_metric)

        elif sc.scene_index == 6:
            # Subtle glowing rings + clean takeaway card
            rr = int(370 + 12 * math.sin(p * math.pi * 2))
            draw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=(56, 189, 248, 150), width=4)
            draw.rounded_rectangle([140, 1270, WIDTH - 140, 1365], radius=18, fill=(15, 23, 42, 210), outline=(56, 189, 248, 220), width=3)
            draw.text((225, 1295), "BEYOND REALITY STUDIO", fill=(186, 230, 253, 245), font=font_metric)

        # Top HUD telemetry panel
        draw.rounded_rectangle([54, 82, WIDTH - 54, 285], radius=24, fill=(10, 15, 30, 210), outline=(56, 189, 248, 170), width=2)
        draw.text((84, 102), sc.hud_tag, fill=(56, 189, 248, 240), font=font_tag)
        draw.text((84, 148), sc.title, fill=(248, 250, 252, 255), font=font_title)
        draw.text((84, 218), sc.hud_metric, fill=(253, 224, 71, 245), font=font_metric)

        # Subtle live timer pill
        sim_t = min(5.0, max(0.0, (sc.scene_index - 1 + p) * 1.0)) if sc.scene_index < 6 else 5.0
        if sc.scene_index == 1:
            sim_t = 0.0
        draw.text((WIDTH - 308, 102), f"SIM {sim_t:0.2f}s / 5.00s", fill=(226, 232, 240, 210), font=font_small)

        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    _, err = proc.communicate(timeout=180)
    if proc.returncode != 0 or not out_mp4.exists():
        raise RuntimeError(f"Scene {sc.scene_index} FFmpeg encode failed: {err.decode('utf-8', errors='ignore')[-400:]}")
    return out_mp4


def _render_earth_base_frame(
    mask: np.ndarray,
    light: np.ndarray,
    coords: np.ndarray,
    spin_rad: float,
    alert_mix: float = 0.0,
    storm_boost: float = 0.0,
) -> Image.Image:
    return _render_earth_patch(mask, light, coords, spin_rad=spin_rad, alert_mix=alert_mix, storm_boost=storm_boost)


def create_youtube_thumbnail(out_jpg: Path, earth_geom: Tuple[np.ndarray, np.ndarray, np.ndarray]) -> Path:
    """Create a sharp 1280x720 YouTube thumbnail."""
    w, h = 1280, 720
    rng = np.random.default_rng(777)
    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    glow = np.exp(-4.0 * (((xx - 0.72) * 1.3) ** 2 + ((yy - 0.50) * 1.3) ** 2))
    arr = np.zeros((h, w, 3), dtype=np.float32)
    arr[:, :, 0] = 8 + 140 * glow
    arr[:, :, 1] = 12 + 45 * glow
    arr[:, :, 2] = 28 + 90 * glow
    sx = rng.integers(0, w, size=180)
    sy = rng.integers(0, h, size=180)
    for x, y in zip(sx, sy):
        arr[y, x] = [220, 235, 255]
    canvas = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")

    mask, light, coords = earth_geom
    earth = _render_earth_patch(mask, light, coords, spin_rad=1.4, alert_mix=0.55, storm_boost=0.8)
    earth_sm = earth.resize((490, 490), Image.Resampling.LANCZOS)
    canvas.paste(earth_sm, (742, 115), earth_sm)

    draw = ImageDraw.Draw(canvas, "RGBA")
    # Red shockwave ring around Earth
    draw.ellipse([760, 133, 1214, 587], outline=(248, 113, 113, 230), width=7)
    # Eastward momentum arrows
    for yy_off in (245, 360, 475):
        draw.line([(890, yy_off), (1195, yy_off)], fill=(56, 189, 248, 240), width=9)
        draw.polygon([(1225, yy_off), (1190, yy_off - 16), (1190, yy_off + 16)], fill=(56, 189, 248, 250))

    f_big = _load_font(84)
    f_sub = _load_font(40)
    f_badge = _load_font(34)

    draw.rounded_rectangle([54, 60, 480, 122], radius=12, fill=(220, 38, 38, 235))
    draw.text((76, 72), "HYPOTHETICAL PHYSICS", fill=(255, 255, 255, 255), font=f_badge)

    for line, y_pos, col in [
        ("WHAT IF", 160, (248, 250, 252, 255)),
        ("EARTH STOPPED", 258, (253, 224, 71, 255)),
        ("FOR 5 SECONDS?", 356, (248, 250, 252, 255)),
    ]:
        draw.text((58, y_pos + 4), line, fill=(5, 8, 18, 240), font=f_big)
        draw.text((54, y_pos), line, fill=col, font=f_big)

    draw.rounded_rectangle([54, 505, 712, 645], radius=16, fill=(15, 23, 42, 225), outline=(56, 189, 248, 230), width=3)
    draw.text((80, 524), "1,670 KM/H WINDS (MACH 1.35)", fill=(56, 189, 248, 255), font=f_sub)
    draw.text((80, 582), "BEYOND REALITY STUDIO  //  EP 01", fill=(226, 232, 240, 235), font=f_badge)

    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_jpg, format="JPEG", quality=94, optimize=True)
    return out_jpg


def probe_file(path: Path) -> Dict[str, Any]:
    proc = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        capture_output=True, text=True, timeout=30, check=True,
    )
    info = json.loads(proc.stdout)
    streams = info.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    return {
        "duration_s": round(float(info.get("format", {}).get("duration") or 0.0), 3),
        "size_bytes": path.stat().st_size,
        "video": {
            "codec": v.get("codec_name"),
            "width": int(v.get("width", 0)),
            "height": int(v.get("height", 0)),
            "r_frame_rate": v.get("r_frame_rate"),
            "nb_frames": int(v.get("nb_frames") or 0),
        } if v else None,
        "audio": {
            "codec": a.get("codec_name"),
            "sample_rate": int(a.get("sample_rate") or 0),
            "channels": int(a.get("channels") or 0),
        } if a else None,
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    audio_dir = OUT_DIR / "audio"
    clips_dir = OUT_DIR / "clips"
    audio_dir.mkdir(parents=True, exist_ok=True)
    clips_dir.mkdir(parents=True, exist_ok=True)

    # 1. Synthesize narration WAVs (Kokoro-82M) & compute exact scene timings
    narration_wavs, timings = synthesize_narration_tracks(audio_dir)
    total_dur = round(sum(t[0] for t in timings), 3)
    print(f"TOTAL TARGET DURATION: {total_dur}s across {len(SCENES)} scenes")

    # Concat narration WAVs
    narr_concat = audio_dir / "narration_concat.txt"
    narr_concat.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in narration_wavs), encoding="utf-8")
    narration_full = audio_dir / "narration_full.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(narr_concat), "-c", "copy", str(narration_full)],
        capture_output=True, text=True, check=True,
    )

    # 2. Original music + synthesized sci-fi SFX + sidechain-ducked mix (-16 LUFS)
    music_wav = audio_dir / "music_bed.wav"
    ProceduralMusicEngine().generate_background_music("documentary_mystery", total_dur, music_wav)
    sfx_wav = synthesize_scifi_sfx_bed(timings, audio_dir / "sfx_bed.wav")
    mixed_wav = audio_dir / "mixed_master.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(narration_full), "-i", str(music_wav), "-i", str(sfx_wav),
            "-filter_complex",
            "[0:a]volume=1.18,asplit=2[narr_mix][narr_sc];"
            "[1:a]volume=0.36[mus_raw];"
            "[mus_raw][narr_sc]sidechaincompress=threshold=0.025:ratio=6:attack=60:release=350[mus_duck];"
            "[2:a]volume=0.45[sfx];"
            "[narr_mix][mus_duck][sfx]amix=inputs=3:duration=first:dropout_transition=2,"
            "loudnorm=I=-16:TP=-1.5:LRA=11[outa]",
            "-map", "[outa]", "-t", f"{total_dur:.3f}", "-ar", "48000", "-ac", "2", str(mixed_wav),
        ],
        capture_output=True, text=True, check=True,
    )

    # 3. Speech-locked SRT & ASS subtitles
    srt_path = OUT_DIR / "subtitles.srt"
    ass_path = OUT_DIR / "subtitles.ass"
    build_subtitles(timings, srt_path, ass_path)

    # 4. Render 6 animated 1080x1920 @ 24fps scenes
    earth_geom = _precompute_earth_base(radius=330)
    clip_paths: List[Path] = []
    for sc, (dur_s, _, _) in zip(SCENES, timings):
        cp = clips_dir / f"scene_{sc.scene_index:02d}_{sc.code}.mp4"
        render_scene_clip(sc, dur_s, cp, earth_geom)
        clip_paths.append(cp)
        print(f"Rendered {cp.name} ({dur_s:.2f}s)")

    # 5. Assemble final 1080x1920 MP4 with burned synchronized captions & audio mix
    concat_vid = clips_dir / "video_concat.txt"
    concat_vid.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in clip_paths), encoding="utf-8")
    joined_silent = clips_dir / "joined_silent.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_vid), "-c", "copy", str(joined_silent)],
        capture_output=True, text=True, check=True,
    )
    final_mp4 = OUT_DIR / "beyond_reality_ep001_final.mp4"
    # Run subtitles filter cleanly from OUT_DIR with relative paths
    ass_rel = "subtitles.ass"
    proc_final = subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(joined_silent.resolve()), "-i", str(mixed_wav.resolve()),
            "-vf", f"ass={ass_rel}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-t", f"{total_dur:.3f}", "-movflags", "+faststart", final_mp4.name,
        ],
        cwd=str(OUT_DIR), capture_output=True, text=True,
    )
    if proc_final.returncode != 0 or not final_mp4.exists():
        raise RuntimeError(f"Final mux failed: {proc_final.stderr[-400:]}")

    # 6. 1280x720 YouTube thumbnail + complete metadata
    thumb_path = OUT_DIR / "thumbnail_1280x720.jpg"
    create_youtube_thumbnail(thumb_path, earth_geom)

    yt_meta = {
        "channel": "Beyond Reality Studio",
        "episode": "episode_001",
        "title": "What If Earth Stopped Spinning for 5 Seconds? #shorts #science",
        "hypothetical_disclaimer": "This video presents a purely hypothetical physics thought experiment to illustrate rotational inertia.",
        "science_facts_verified": [
            "Equatorial tangential rotation speed is ~465 m/s (~1,670 km/h), scaling with cos(latitude) toward zero at the poles.",
            "If the solid crust hypothetically halted while atmosphere and oceans kept their eastward momentum, unanchored air and water would continue eastward at supersonic speeds (>343 m/s speed of sound at sea level near the equator).",
            "Resuming rotation after 5 seconds would create a second violent reverse relative impulse across atmosphere, oceans, and crust.",
        ],
        "description": (
            "Hypothetical Scenario: Earth cannot simply hit the brakes—but what if our planet's solid crust "
            "stopped spinning for just 5 seconds while the atmosphere and oceans kept moving?\n\n"
            "At the equator, Earth spins eastward at ~1,670 km/h (465 m/s)—faster than the speed of sound. "
            "Conservation of momentum would unleash supersonic winds, massive eastward inertia tsunamis, and "
            "extreme crustal stress, followed by a violent reverse impulse when rotation resumed.\n\n"
            "Note: Created as a speculative science visualization with procedural animation and synthetic narration."
        ),
        "tags": [
            "what if earth stopped spinning",
            "earth stopped spinning 5 seconds",
            "hypothetical science",
            "physics explained",
            "angular momentum",
            "beyond reality studio",
            "astrophysics shorts",
            "science animation",
        ],
        "category_id": "28",
        "category_name": "Science & Technology",
        "made_for_kids": False,
        "contains_synthetic_media": True,
        "privacy_status": "private_pending_founder_approval",
        "auto_publish_enabled": False,
    }
    (OUT_DIR / "youtube_metadata.json").write_text(json.dumps(yt_meta, indent=2), encoding="utf-8")
    (OUT_DIR / "youtube_metadata.md").write_text(
        f"# {yt_meta['title']}\n\n"
        f"**Channel:** {yt_meta['channel']} | **Episode:** {yt_meta['episode']}\n"
        f"**Category:** {yt_meta['category_name']} | **Publishing:** DISABLED (`auto_publish_enabled: false`)\n"
        f"**Synthetic Media Disclosure:** Yes\n\n"
        f"## Description\n\n{yt_meta['description']}\n\n"
        f"## Verified Science Points\n"
        + "\n".join(f"- {x}" for x in yt_meta["science_facts_verified"])
        + f"\n\n## Tags\n`{', '.join(yt_meta['tags'])}`\n",
        encoding="utf-8",
    )

    # 7. Probe & record production manifest
    mp4_probe = probe_file(final_mp4)
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "rendering_mode": "local_procedural_numpy_pil_ffmpeg_kokoro_tts",
        "is_ai_video_generation": False,
        "cost_inr": 0,
        "auto_publish_enabled": False,
        "scenes": [
            {
                "scene_index": sc.scene_index,
                "code": sc.code,
                "duration_s": timings[i][0],
                "speech_duration_s": timings[i][2],
                "clip_path": str(clip_paths[i]),
                "clip_sha256": sha256_file(clip_paths[i]),
            }
            for i, sc in enumerate(SCENES)
        ],
        "deliverables": {
            "final_mp4": {"path": str(final_mp4), "sha256": sha256_file(final_mp4), **mp4_probe},
            "thumbnail_1280x720": {"path": str(thumb_path), "sha256": sha256_file(thumb_path), "bytes": thumb_path.stat().st_size},
            "subtitles_srt": {"path": str(srt_path), "sha256": sha256_file(srt_path), "bytes": srt_path.stat().st_size},
            "subtitles_ass": {"path": str(ass_path), "sha256": sha256_file(ass_path), "bytes": ass_path.stat().st_size},
            "narration_full_wav": {"path": str(narration_full), "sha256": sha256_file(narration_full), "duration_s": read_wav_duration(narration_full)},
            "mixed_master_wav": {"path": str(mixed_wav), "sha256": sha256_file(mixed_wav), "duration_s": read_wav_duration(mixed_wav)},
            "music_bed_wav": {"path": str(music_wav), "sha256": sha256_file(music_wav), "duration_s": read_wav_duration(music_wav)},
            "sfx_bed_wav": {"path": str(sfx_wav), "sha256": sha256_file(sfx_wav), "duration_s": read_wav_duration(sfx_wav)},
        },
    }
    (OUT_DIR / "production_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("BEYOND_REALITY_EP001_COMPLETE:", final_mp4, "duration:", mp4_probe["duration_s"])


if __name__ == "__main__":
    main()
