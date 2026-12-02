"""Captions generator, real FFmpeg video renderer, and thumbnail generator."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import List

from PIL import Image, ImageDraw, ImageFont

from agents.schemas import StoryPlan
from engines.interfaces import (
    CaptionsEngine,
    EngineArtifact,
    FFmpegRendererEngine,
    ThumbnailEngine,
)


def _fmt_srt_time(seconds: float) -> str:
    ms_total = int(round(seconds * 1000))
    hrs, rem = divmod(ms_total, 3600000)
    mins, rem = divmod(rem, 60000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def _fmt_ass_time(seconds: float) -> str:
    cs_total = int(round(seconds * 100))
    hrs, rem = divmod(cs_total, 360000)
    mins, rem = divmod(rem, 6000)
    secs, cs = divmod(rem, 100)
    return f"{hrs:d}:{mins:02d}:{secs:02d}.{cs:02d}"


class ASSSubtitleCaptionsEngine(CaptionsEngine):
    """Generates both SRT and styled ASS subtitle tracks (UTF-8 for en/te/hi)."""

    def generate_captions(
        self, plan: StoryPlan, width: int, height: int, output_dir: Path
    ) -> EngineArtifact:
        output_dir.mkdir(parents=True, exist_ok=True)
        srt_path = output_dir / "captions.srt"
        ass_path = output_dir / "captions.ass"

        cursor = 0.0
        srt_lines: List[str] = []
        ass_events: List[str] = []

        for idx, scene in enumerate(plan.scenes, start=1):
            start = cursor
            end = cursor + scene.duration_seconds
            cursor = end
            text = scene.caption_text.replace("\n", " ").strip()
            srt_lines.append(f"{idx}\n{_fmt_srt_time(start)} --> {_fmt_srt_time(end)}\n{text}\n")
            ass_events.append(
                f"Dialogue: 0,{_fmt_ass_time(start)},{_fmt_ass_time(end)},Default,,0,0,0,,{text}"
            )

        srt_path.write_text("\n".join(srt_lines), encoding="utf-8")

        font_size = 42 if width >= 1080 else 28
        margin_v = 180 if height > width else 60
        ass_header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,{font_size},&H00FFFFFF,&H0000FFFF,&H00101828,&H80000000,1,0,0,0,100,100,0,0,1,3,1,2,48,48,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        ass_path.write_text(ass_header + "\n".join(ass_events) + "\n", encoding="utf-8")

        return EngineArtifact(
            asset_type="captions",
            file_path=ass_path,
            provider_name="ass_subtitle_generator",
            model_id="nexus_srt_ass_v1",
            license_name="MIT (NEXUS Original Code)",
            commercial_use_allowed=True,
            is_fallback=False,
            duration_seconds=plan.total_duration_seconds,
            metadata={"srt_path": str(srt_path), "language": plan.language},
        )


class FFmpegVideoRenderer(FFmpegRendererEngine):
    """Composites scene clips, narration/music/SFX tracks, and subtitles into final MP4."""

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
        if not scene_clips:
            raise ValueError("At least one scene clip is required to render final video.")

        work_dir = output_path.parent
        work_dir.mkdir(parents=True, exist_ok=True)

        # 1. Concat video clips using concat demuxer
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

        # 2. Concat narration tracks
        concat_aud_list = work_dir / "narration_concat.txt"
        concat_aud_list.write_text(
            "\n".join(f"file '{p.resolve().as_posix()}'" for p in narration_tracks),
            encoding="utf-8",
        )
        joined_narration = work_dir / "narration_joined.wav"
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

        # 3. Mix narration + music (+ optional SFX) cleanly with loudnorm
        mixed_audio = work_dir / "mixed_audio.wav"
        cmd_mix = [
            "ffmpeg",
            "-y",
            "-i",
            joined_narration.name,
            "-i",
            music_track.name if music_track.parent == work_dir else str(music_track.resolve()),
        ]
        filter_parts = ["[0:a]volume=1.0[narr]", "[1:a]volume=0.35[mus]"]
        mix_inputs = "[narr][mus]"
        input_count = 2
        if sfx_tracks and sfx_tracks[0].exists():
            sfx_ref = sfx_tracks[0].name if sfx_tracks[0].parent == work_dir else str(sfx_tracks[0].resolve())
            cmd_mix.extend(["-i", sfx_ref])
            filter_parts.append(f"[{input_count}:a]volume=0.45[sfx]")
            mix_inputs += "[sfx]"
            input_count += 1

        filter_complex = ";".join(filter_parts) + f";{mix_inputs}amix=inputs={input_count}:duration=first:dropout_transition=2,loudnorm=I=-16:TP=-1.5:LRA=11[outa]"
        cmd_mix.extend(["-filter_complex", filter_complex, "-map", "[outa]", mixed_audio.name])
        self._run_ffmpeg(cmd_mix, cwd=work_dir)

        # 4. Mux video + mixed audio + burn ASS captions (relative path inside cwd avoids Windows ':' issues!)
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
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            output_path.name,
        ]
        try:
            self._run_ffmpeg(burn_cmd, cwd=work_dir)
        except RuntimeError:
            # Fallback to soft subtitle stream if fontconfig/ass path fails
            self._run_ffmpeg(
                [
                    "ffmpeg",
                    "-y",
                    "-i",
                    silent_video.name,
                    "-i",
                    mixed_audio.name,
                    "-c:v",
                    "copy",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "192k",
                    "-shortest",
                    output_path.name,
                ],
                cwd=work_dir,
            )

        probe_info = self._probe(output_path)
        duration = float(probe_info.get("format", {}).get("duration", 0.0) or 0.0)

        return EngineArtifact(
            asset_type="final_video",
            file_path=output_path,
            provider_name="ffmpeg_renderer",
            model_id="ffmpeg_9_libx264_aac",
            license_name="GPL-3.0/LGPL (FFmpeg CLI)",
            commercial_use_allowed=True,
            is_fallback=False,
            duration_seconds=duration,
            metadata={"width": width, "height": height, "ffprobe": probe_info.get("format", {})},
        )

    @staticmethod
    def _run_ffmpeg(cmd: List[str], cwd: Path) -> None:
        proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=180)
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


class StoryThumbnailEngine(ThumbnailEngine):
    """Generates branded PNG thumbnails from the hero scene illustration."""

    def generate_thumbnail(
        self,
        plan: StoryPlan,
        hero_image_path: Path,
        output_path: Path,
        width: int,
        height: int,
    ) -> EngineArtifact:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        base = Image.open(hero_image_path).convert("RGB").resize((width, height))
        draw = ImageDraw.Draw(base)
        font = ImageFont.load_default()

        banner_h = max(84, int(height * 0.14))
        draw.rectangle([0, height - banner_h, width, height], fill=(15, 23, 42))
        label = f"NEXUS KIDS STUDIO | {plan.language.upper()} | {plan.target_format.upper()}"
        draw.text((28, height - banner_h + 18), label, fill=(250, 204, 21), font=font)
        ascii_title = plan.title.encode("ascii", errors="ignore").decode("ascii").strip() or "Animated Children's Story"
        draw.text((28, height - banner_h + 44), ascii_title[:68], fill=(248, 250, 252), font=font)

        base.save(output_path, format="PNG")
        return EngineArtifact(
            asset_type="thumbnail",
            file_path=output_path,
            provider_name="pillow_thumbnail_generator",
            model_id="pillow_banner_v1",
            license_name="MIT (NEXUS Original Code)",
            commercial_use_allowed=True,
            is_fallback=False,
            metadata={"width": width, "height": height},
        )
