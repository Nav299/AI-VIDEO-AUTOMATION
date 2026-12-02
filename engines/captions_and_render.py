"""Captions generator (actual narration-timed), FFmpeg renderer with ducking, thumbnail & contact sheet."""

from __future__ import annotations

import json
import subprocess
import textwrap
from pathlib import Path
from typing import List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

from agents.schemas import StoryPlan
from engines.interfaces import (
    CaptionsEngine,
    EngineArtifact,
    FFmpegRendererEngine,
    ThumbnailEngine,
)


def _fmt_srt_time(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hrs, rem = divmod(ms_total, 3600000)
    mins, rem = divmod(rem, 60000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def _fmt_ass_time(seconds: float) -> str:
    cs_total = max(0, int(round(seconds * 100)))
    hrs, rem = divmod(cs_total, 360000)
    mins, rem = divmod(rem, 6000)
    secs, cs = divmod(rem, 100)
    return f"{hrs:d}:{mins:02d}:{secs:02d}.{cs:02d}"


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for candidate in (
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ):
        if Path(candidate).exists():
            try:
                return ImageFont.truetype(candidate, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def _split_caption_chunks(text: str, max_chars: int = 38) -> List[str]:
    words = text.strip().split()
    if not words:
        return []
    chunks: List[str] = []
    cur: List[str] = []
    for word in words:
        trial = " ".join(cur + [word])
        if len(trial) > max_chars and cur:
            chunks.append(" ".join(cur))
            cur = [word]
        else:
            cur.append(word)
    if cur:
        chunks.append(" ".join(cur))
    return chunks


class ASSSubtitleCaptionsEngine(CaptionsEngine):
    """Generates SRT and ASS captions timed directly to actual narration speech windows."""

    def generate_captions(
        self,
        plan: StoryPlan,
        width: int,
        height: int,
        output_dir: Path,
        narration_timings: Optional[List[Tuple[float, float, float]]] = None,
    ) -> EngineArtifact:
        """`narration_timings` is optional list of (clip_duration, pad_start, speech_only_dur) per scene."""
        output_dir.mkdir(parents=True, exist_ok=True)
        srt_path = output_dir / "captions.srt"
        ass_path = output_dir / "captions.ass"

        cursor = 0.0
        cue_idx = 1
        srt_lines: List[str] = []
        ass_events: List[str] = []

        for i, scene in enumerate(plan.scenes):
            clip_dur = scene.duration_seconds
            pad_start = 0.30
            speech_dur = max(1.0, clip_dur - 0.85)
            if narration_timings and i < len(narration_timings):
                clip_dur, pad_start, speech_dur = narration_timings[i]

            speech_start = cursor + pad_start
            chunks = _split_caption_chunks(scene.caption_text, max_chars=36 if width <= 1080 else 54)
            total_words = max(1, sum(len(c.split()) for c in chunks))

            sub_cursor = speech_start
            for chunk in chunks:
                w_ratio = len(chunk.split()) / float(total_words)
                chunk_dur = max(0.7, speech_dur * w_ratio)
                end_t = min(cursor + clip_dur - 0.1, sub_cursor + chunk_dur)
                srt_lines.append(
                    f"{cue_idx}\n{_fmt_srt_time(sub_cursor)} --> {_fmt_srt_time(end_t)}\n{chunk}\n"
                )
                ass_events.append(
                    f"Dialogue: 0,{_fmt_ass_time(sub_cursor)},{_fmt_ass_time(end_t)},Default,,0,0,0,,{chunk}"
                )
                cue_idx += 1
                sub_cursor = end_t

            cursor += clip_dur

        srt_path.write_text("\n".join(srt_lines), encoding="utf-8")

        font_size = 54 if width >= 1080 else 32
        margin_v = 210 if height > width else 70
        ass_header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,{font_size},&H00FFFFFF,&H0000FFFF,&H000F172A,&H990F172A,1,0,0,0,100,100,0,0,1,4,2,2,56,56,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        ass_path.write_text(ass_header + "\n".join(ass_events) + "\n", encoding="utf-8")

        return EngineArtifact(
            asset_type="captions",
            file_path=ass_path,
            provider_name="ass_subtitle_generator",
            model_id="nexus_narration_synced_srt_ass_v2",
            license_name="MIT (NEXUS Original Code)",
            commercial_use_allowed=True,
            is_fallback=False,
            duration_seconds=plan.total_duration_seconds,
            metadata={"srt_path": str(srt_path), "language": plan.language, "cue_count": cue_idx - 1},
        )


class FFmpegVideoRenderer(FFmpegRendererEngine):
    """Composites scene clips, sidechain-ducked background music, narration, SFX, and burned captions."""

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
        cleanup_temp: bool = True,
    ) -> EngineArtifact:
        if not scene_clips:
            raise ValueError("At least one scene clip is required to render final video.")

        work_dir = output_path.parent
        work_dir.mkdir(parents=True, exist_ok=True)

        # 1. Concat video clips with concat demuxer (re-encoded identically by Layered2DCharacterAnimator)
        concat_vid_list = work_dir / "video_concat.txt"
        concat_vid_list.write_text(
            "\n".join(f"file '{p.resolve().as_posix()}'" for p in scene_clips),
            encoding="utf-8",
        )
        silent_video = work_dir / "video_joined.mp4"
        self._run_ffmpeg(
            [
                "ffmpeg",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                concat_vid_list.name,
                "-c",
                "copy",
                silent_video.name,
            ],
            cwd=work_dir,
        )

        # 2. Concat scene narration tracks into full narration WAV (kept as deliverable!)
        concat_aud_list = work_dir / "narration_concat.txt"
        concat_aud_list.write_text(
            "\n".join(f"file '{p.resolve().as_posix()}'" for p in narration_tracks),
            encoding="utf-8",
        )
        joined_narration = work_dir / "narration_full.wav"
        self._run_ffmpeg(
            [
                "ffmpeg",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                concat_aud_list.name,
                "-c",
                "copy",
                joined_narration.name,
            ],
            cwd=work_dir,
        )

        # 3. Mix narration + sidechain-ducked background music + SFX with loudnorm
        mixed_audio = work_dir / "mixed_audio.wav"
        cmd_mix = [
            "ffmpeg",
            "-y",
            "-i",
            joined_narration.name,
            "-i",
            music_track.name if music_track.parent == work_dir else str(music_track.resolve()),
        ]
        # Sidechain compression ducks music smoothly whenever narrator speaks
        filter_parts = [
            "[0:a]volume=1.15,asplit=2[narr_mix][narr_sc]",
            "[1:a]volume=0.40[mus_raw]",
            "[mus_raw][narr_sc]sidechaincompress=threshold=0.025:ratio=6:attack=60:release=350[mus_ducked]",
        ]
        mix_inputs = "[narr_mix][mus_ducked]"
        input_count = 2
        if sfx_tracks and sfx_tracks[0].exists():
            sfx_ref = sfx_tracks[0].name if sfx_tracks[0].parent == work_dir else str(sfx_tracks[0].resolve())
            cmd_mix.extend(["-i", sfx_ref])
            filter_parts.append(f"[{input_count}:a]volume=0.35[sfx]")
            mix_inputs += "[sfx]"
            input_count += 1

        filter_complex = (
            ";".join(filter_parts)
            + f";{mix_inputs}amix=inputs={input_count}:duration=first:dropout_transition=2,loudnorm=I=-16:TP=-1.5:LRA=11[outa]"
        )
        cmd_mix.extend(["-filter_complex", filter_complex, "-map", "[outa]", mixed_audio.name])
        self._run_ffmpeg(cmd_mix, cwd=work_dir)

        # 4. Burn ASS captions & mux final H.264/AAC MP4
        captions_rel = captions_path.name if captions_path.parent == work_dir else str(captions_path.resolve())
        burn_cmd = [
            "ffmpeg",
            "-y",
            "-i",
            silent_video.name,
            "-i",
            mixed_audio.name,
            "-vf",
            f"ass={captions_rel}",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            "-shortest",
            output_path.name,
        ]
        self._run_ffmpeg(burn_cmd, cwd=work_dir)

        probe_info = self._probe(output_path)
        duration = float(probe_info.get("format", {}).get("duration", 0.0) or 0.0)

        if cleanup_temp:
            for tmp_file in (concat_vid_list, concat_aud_list, silent_video, mixed_audio):
                tmp_file.unlink(missing_ok=True)

        return EngineArtifact(
            asset_type="final_video",
            file_path=output_path,
            provider_name="ffmpeg_renderer",
            model_id="ffmpeg_9_libx264_aac_ducked",
            license_name="GPL-3.0/LGPL (FFmpeg CLI)",
            commercial_use_allowed=True,
            is_fallback=False,
            duration_seconds=duration,
            metadata={
                "width": width,
                "height": height,
                "narration_full_wav": str(joined_narration),
                "ffprobe": probe_info,
            },
        )

    @staticmethod
    def _run_ffmpeg(cmd: List[str], cwd: Path) -> None:
        proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=300)
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg command failed ({' '.join(cmd[:4])}): {proc.stderr[-500:]}")

    @staticmethod
    def _probe(video_path: Path) -> dict:
        proc = subprocess.run(
            [
                "ffprobe",
                "-v",
                "quiet",
                "-print_format",
                "json",
                "-show_format",
                "-show_streams",
                str(video_path),
            ],
            capture_output=True,
            text=True,
            timeout=20,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return json.loads(proc.stdout)
        return {}


def build_scene_contact_sheet(
    scene_clips: List[Path], output_path: Path, thumb_size: Tuple[int, int] = (270, 480)
) -> Path:
    """Extract representative midpoint frame from every scene clip and build a labeled contact sheet."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    frames: List[Image.Image] = []
    temp_dir = output_path.parent / "_contact_tmp"
    temp_dir.mkdir(parents=True, exist_ok=True)

    try:
        for idx, clip in enumerate(scene_clips, start=1):
            frame_png = temp_dir / f"frame_{idx:02d}.png"
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-ss",
                    "1.5",
                    "-i",
                    str(clip),
                    "-frames:v",
                    "1",
                    str(frame_png),
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if frame_png.exists():
                im = Image.open(frame_png).convert("RGB").resize(thumb_size, Image.Resampling.LANCZOS)
            else:
                im = Image.new("RGB", thumb_size, (30, 41, 59))
            d = ImageDraw.Draw(im)
            font = _load_font(22)
            d.rectangle([0, 0, thumb_size[0], 36], fill=(15, 23, 42))
            d.text((12, 6), f"Scene {idx}", fill=(250, 204, 21), font=font)
            frames.append(im)

        cols = 4 if len(frames) >= 4 else max(1, len(frames))
        rows = (len(frames) + cols - 1) // cols
        pad = 16
        sheet_w = cols * thumb_size[0] + (cols + 1) * pad
        sheet_h = rows * thumb_size[1] + (rows + 1) * pad + 54
        sheet = Image.new("RGB", (sheet_w, sheet_h), (11, 16, 32))
        sd = ImageDraw.Draw(sheet)
        sd.text((pad, 14), f"NEXUS AI Studio — Scene Contact Sheet ({len(frames)} scenes)", fill=(248, 250, 252), font=_load_font(24))

        for i, frm in enumerate(frames):
            r, c = divmod(i, cols)
            x = pad + c * (thumb_size[0] + pad)
            y = 54 + pad + r * (thumb_size[1] + pad)
            sheet.paste(frm, (x, y))

        sheet.save(output_path, format="PNG")
    finally:
        for p in temp_dir.glob("*"):
            p.unlink(missing_ok=True)
        temp_dir.rmdir()

    return output_path


class StoryThumbnailEngine(ThumbnailEngine):
    """Generates high-contrast branded PNG thumbnails using a representative animated scene frame."""

    def generate_thumbnail(
        self,
        plan: StoryPlan,
        hero_image_path: Path,
        output_path: Path,
        width: int,
        height: int,
    ) -> EngineArtifact:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        base = Image.open(hero_image_path).convert("RGB").resize((width, height), Image.Resampling.LANCZOS)
        draw = ImageDraw.Draw(base)

        banner_h = max(180, int(height * 0.18))
        draw.rectangle([0, 0, width, banner_h], fill=(15, 23, 42))
        tag_font = _load_font(30 if width >= 1000 else 20)
        title_font = _load_font(46 if width >= 1000 else 28)

        draw.text(
            (40, 24),
            f"NEXUS KIDS STORIES  |  {plan.language.upper()}  |  {len(plan.scenes)} SCENES",
            fill=(250, 204, 21),
            font=tag_font,
        )
        ascii_title = (
            plan.title.encode("ascii", errors="ignore").decode("ascii").strip()
            or "Animated Children's Story"
        )
        wrapped = textwrap.wrap(ascii_title, width=30)[:2]
        y_off = 72
        for line in wrapped:
            draw.text((40, y_off), line, fill=(248, 250, 252), font=title_font)
            y_off += 54

        base.save(output_path, format="PNG")
        return EngineArtifact(
            asset_type="thumbnail",
            file_path=output_path,
            provider_name="pillow_thumbnail_generator",
            model_id="pillow_banner_v2",
            license_name="MIT (NEXUS Original Code)",
            commercial_use_allowed=True,
            is_fallback=False,
            metadata={"width": width, "height": height},
        )
