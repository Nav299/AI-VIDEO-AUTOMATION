"""Professional multi-scene FFmpeg editor, color calibration, speaker captions & A/B thumbnail suite."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageEnhance

from backend.config import ROOT_DIR
from engines.audio_engines import ProceduralMusicEngine, ProceduralSFXEngine, read_wav_duration
from engines.captions_and_render import _fmt_ass_time, _fmt_srt_time, _load_font, _split_caption_chunks
from engines.multi_voice_audio import MultiSpeakerAudioEngine
from workflows.free_execution import _ffprobe_video


_SPEAKER_COLORS_ASS = [
    "&H00FFFFFF",  # clean white
    "&H007DD3FC",  # sky cyan
    "&H0086EFAC",  # mint green
    "&H00FDE68A",  # warm amber
]


class ProVideoEditor:
    """Produces vertical 1080x1920 & optional horizontal 1920x1080 masters with multi-speaker mix & A/B thumbs."""

    def __init__(self) -> None:
        self.audio_engine = MultiSpeakerAudioEngine()
        self.music_engine = ProceduralMusicEngine()
        self.sfx_engine = ProceduralSFXEngine()

    def build_speaker_aware_captions(
        self,
        dialogue_lines: List[Dict[str, Any]],
        clip_durations: List[float],
        width: int,
        height: int,
        output_dir: Path,
        speech_durations: Optional[List[float]] = None,
    ) -> Tuple[Path, Path]:
        output_dir.mkdir(parents=True, exist_ok=True)
        srt_path = output_dir / "captions_speaker.srt"
        ass_path = output_dir / "captions_speaker.ass"

        cursor = 0.0
        cue_idx = 1
        srt_lines: List[str] = []
        ass_events: List[str] = []
        speaker_styles: Dict[str, str] = {}

        for i, dur in enumerate(clip_durations):
            line = dialogue_lines[i] if i < len(dialogue_lines) else {"speaker_name": "Narrator", "speaker_id": "narrator", "text": ""}
            spk_id = str(line.get("speaker_id") or "narrator")
            spk_name = str(line.get("speaker_name") or "Narrator")
            if spk_id not in speaker_styles:
                style_slot = f"Spk{len(speaker_styles) % len(_SPEAKER_COLORS_ASS)}"
                speaker_styles[spk_id] = style_slot

            text = str(line.get("text") or "").strip()
            if text:
                full_disp = f"{spk_name}: {text}" if spk_id != "narrator" else text
                chunks = _split_caption_chunks(full_disp, max_chars=36 if width <= 1080 else 56)
                # Lock caption onset to MultiSpeakerAudioEngine pad_start (0.22s) and span actual spoken window
                speech_start = cursor + 0.22
                measured_speech = (
                    speech_durations[i]
                    if speech_durations is not None and i < len(speech_durations) and speech_durations[i] > 0.2
                    else float(line.get("speech_duration_seconds") or 0.0)
                )
                if measured_speech > 0.2:
                    speech_span = min(max(0.75, measured_speech + 0.08), max(0.85, dur - 0.30))
                else:
                    speech_span = max(1.0, dur - 0.45)
                total_words = max(1, sum(len(c.split()) for c in chunks))
                sub_c = speech_start
                for chunk in chunks:
                    cd = max(0.55, speech_span * (len(chunk.split()) / float(total_words)))
                    end_t = min(cursor + dur - 0.08, speech_start + speech_span, sub_c + cd)
                    if end_t > sub_c + 0.15:
                        srt_lines.append(f"{cue_idx}\n{_fmt_srt_time(sub_c)} --> {_fmt_srt_time(end_t)}\n{chunk}\n")
                        ass_events.append(
                            f"Dialogue: 0,{_fmt_ass_time(sub_c)},{_fmt_ass_time(end_t)},{speaker_styles[spk_id]},,0,0,0,,{chunk}"
                        )
                        cue_idx += 1
                    sub_c = end_t
            cursor += dur

        srt_path.write_text("\n".join(srt_lines), encoding="utf-8")

        font_size = 52 if width >= 1080 else 30
        margin_v = 200 if height > width else 64
        styles_block = "\n".join(
            f"Style: Spk{idx},Arial,{font_size},{col},&H0000FFFF,&H000F172A,&HAA0F172A,1,0,0,0,100,100,0,0,1,4,2,2,52,52,{margin_v},1"
            for idx, col in enumerate(_SPEAKER_COLORS_ASS)
        )
        ass_header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{styles_block}

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        ass_path.write_text(ass_header + "\n".join(ass_events) + "\n", encoding="utf-8")
        return srt_path, ass_path

    def generate_thumbnail_suite(
        self,
        hero_frame: Path,
        alt_frame: Path,
        channel_name: str,
        episode_title: str,
        accent_hex: str,
        out_dir: Path,
        aspect: str = "9:16",
        caption_free: bool = False,
        third_frame: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """Create primary hero thumbnail + 2 A/B variants (caption-free cinematic mode supported) & comparison sheet."""
        out_dir.mkdir(parents=True, exist_ok=True)
        w, h = (1080, 1920) if aspect == "9:16" else (1280, 720)
        base_a = Image.open(hero_frame).convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
        base_b = Image.open(alt_frame if alt_frame.exists() else hero_frame).convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
        base_c = Image.open(third_frame if third_frame and third_frame.exists() else (alt_frame if alt_frame.exists() else hero_frame)).convert("RGB").resize((w, h), Image.Resampling.LANCZOS)

        if caption_free:
            from PIL import ImageFilter

            # High-contrast clean visual frames with zero embedded captions/text banners
            var_a = ImageEnhance.Color(ImageEnhance.Contrast(base_a).enhance(1.10)).enhance(1.06)
            var_b = ImageEnhance.Color(ImageEnhance.Contrast(base_b).enhance(1.15)).enhance(1.12)
            # Crisp edge accent & subtle crop zoom on Variant C for distinct composition
            crop_margin_x, crop_margin_y = int(w * 0.04), int(h * 0.04)
            var_c = (
                ImageEnhance.Brightness(base_c.crop((crop_margin_x, crop_margin_y, w - crop_margin_x, h - crop_margin_y)))
                .enhance(1.06)
                .resize((w, h), Image.Resampling.LANCZOS)
                .filter(ImageFilter.UnsharpMask(radius=1.4, percent=120, threshold=3))
            )
            saved_paths: List[str] = []
            tiles: List[Image.Image] = []
            overflow_report: List[Dict[str, Any]] = []
            for fname, img_v in [
                ("thumb_A_cinematic_clean.png", var_a),
                ("thumb_B_high_contrast_hook.png", var_b),
                ("thumb_C_warm_golden_badge.png", var_c),
            ]:
                out_p = out_dir / fname
                img_v.save(out_p)
                saved_paths.append(str(out_p))
                tiles.append(img_v.resize((360, int(360 * h / w)), Image.Resampling.LANCZOS))
                overflow_report.append({
                    "file": fname,
                    "caption_free": True,
                    "lines": [],
                    "measured_line_widths_px": [],
                    "max_allowed_width_px": w - 96,
                    "overflow_detected": False,
                })
            comp = Image.new("RGB", (tiles[0].width * 3 + 48, tiles[0].height + 70), (12, 17, 29))
            cdraw = ImageDraw.Draw(comp)
            cdraw.text((16, 14), f"Caption-Free Thumbnail A/B/C - {episode_title[:52]}", fill="#F8FAFC", font=_load_font(22))
            for i, tile in enumerate(tiles):
                comp.paste(tile, (12 + i * (tile.width + 12), 54))
            comp_path = out_dir / "thumbnail_comparison.png"
            comp.save(comp_path)
            return {
                "primary_thumbnail": saved_paths[0],
                "alternatives": saved_paths,
                "comparison_sheet": str(comp_path),
                "caption_free": True,
                "text_overflow_validated": True,
                "overflow_report": overflow_report,
                "shorts_limitation_note": (
                    "Caption-free high-contrast keyframes prepared cleanly for video-frame cover selection and Studio preview."
                ),
            }

        variants: List[Tuple[str, Image.Image, str]] = [
            ("thumb_A_cinematic_clean.png", ImageEnhance.Contrast(base_a).enhance(1.08), f"{channel_name.upper()} | {episode_title}"),
            ("thumb_B_high_contrast_hook.png", ImageEnhance.Color(ImageEnhance.Contrast(base_b).enhance(1.16)).enhance(1.12), episode_title),
            ("thumb_C_warm_golden_badge.png", ImageEnhance.Brightness(base_a).enhance(1.05), f"NEW EPISODE • {episode_title}"),
        ]

        saved_paths: List[str] = []
        tiles: List[Image.Image] = []
        overflow_report: List[Dict[str, Any]] = []
        max_text_w = w - 96
        f_sub = _load_font(26 if w >= 1080 else 22)

        def _fit_wrapped_lines(d: ImageDraw.ImageDraw, text_val: str) -> Tuple[Any, List[str], List[int]]:
            for fsize in (40, 36, 32, 28, 24):
                cand_font = _load_font(fsize if w >= 1080 else max(20, fsize - 4))
                words = text_val.split()
                lines: List[str] = []
                cur = ""
                for word in words:
                    trial = f"{cur} {word}".strip()
                    tw = d.textbbox((0, 0), trial, font=cand_font)[2]
                    if tw <= max_text_w or not cur:
                        cur = trial
                    else:
                        lines.append(cur)
                        cur = word
                if cur:
                    lines.append(cur)
                if len(lines) <= 2 and all(d.textbbox((0, 0), ln, font=cand_font)[2] <= max_text_w for ln in lines):
                    return cand_font, lines, [int(d.textbbox((0, 0), ln, font=cand_font)[2]) for ln in lines]
            # Final compact fallback guaranteeing zero horizontal clipping
            cand_font = _load_font(22)
            lines = _split_caption_chunks(text_val, max_chars=42)[:2]
            return cand_font, lines, [int(d.textbbox((0, 0), ln, font=cand_font)[2]) for ln in lines]

        for fname, img, headline in variants:
            canvas = img.copy()
            draw = ImageDraw.Draw(canvas, "RGBA")
            f_title_fit, lines, line_widths = _fit_wrapped_lines(draw, headline)
            band_h = max(int(h * 0.16), 116 + len(lines) * 48)
            draw.rectangle([(0, 0), (w, band_h)], fill=(10, 15, 28, 255))
            draw.rectangle([(0, band_h - 4), (w, band_h)], fill=accent_hex or "#38BDF8")
            draw.text((48, 28), channel_name.upper(), fill=accent_hex or "#38BDF8", font=f_sub)
            y_cur = 72
            for ln in lines:
                draw.text((48, y_cur), ln, fill="#FFFFFF", font=f_title_fit)
                y_cur += 48
            overflow_report.append({
                "file": fname,
                "lines": lines,
                "measured_line_widths_px": line_widths,
                "max_allowed_width_px": max_text_w,
                "overflow_detected": any(lw > max_text_w for lw in line_widths),
            })
            out_p = out_dir / fname
            canvas.save(out_p)
            saved_paths.append(str(out_p))
            tiles.append(canvas.resize((360, int(360 * h / w)), Image.Resampling.LANCZOS))

        comp = Image.new("RGB", (tiles[0].width * 3 + 48, tiles[0].height + 70), (12, 17, 29))
        cdraw = ImageDraw.Draw(comp)
        cdraw.text((16, 14), f"Thumbnail Alternatives Comparison - {episode_title[:55]}", fill="#F8FAFC", font=_load_font(22))
        for i, tile in enumerate(tiles):
            x = 12 + i * (tile.width + 12)
            comp.paste(tile, (x, 54))
        comp_path = out_dir / "thumbnail_comparison.png"
        comp.save(comp_path)

        return {
            "primary_thumbnail": saved_paths[0],
            "alternatives": saved_paths,
            "comparison_sheet": str(comp_path),
            "text_overflow_validated": not any(r["overflow_detected"] for r in overflow_report),
            "overflow_report": overflow_report,
            "shorts_limitation_note": (
                "YouTube Shorts uses video-frame thumbnails inside mobile Feeds & Data API restrictions; custom PNGs serve long-form/16:9, channel shelf previews, and Shorts cover reference frames."
            ),
        }

    def compose_multi_character_episode(
        self,
        scene_clips: List[Path],
        dialogue_lines: List[Dict[str, Any]],
        music_mood: str,
        channel_name: str,
        episode_title: str,
        accent_hex: str,
        out_dir: Path,
        width: int = 1080,
        height: int = 1920,
        language: str = "en",
        render_horizontal_companion: bool = False,
    ) -> Dict[str, Any]:
        """Normalize scenes with subtle color calibration, mix multi-speaker WAVs + ambient + ducked music + burn captions."""
        if not scene_clips:
            raise ValueError("At least one scene video clip is required.")

        out_dir.mkdir(parents=True, exist_ok=True)
        norm_clips: List[Path] = []
        voice_wavs: List[Path] = []
        ambient_wavs: List[Path] = []
        sfx_wavs: List[Path] = []
        clip_durs: List[float] = []
        voice_reports: List[Dict[str, Any]] = []
        native_res: List[str] = []

        for idx, src in enumerate(scene_clips):
            probe = _ffprobe_video(src)
            src_dur = float(probe["duration_seconds"])
            native_res.append(f"{probe['width']}x{probe['height']}")
            line = dialogue_lines[idx] if idx < len(dialogue_lines) else {
                "speaker_id": "narrator",
                "voice_id": "narrator_warm",
                "text": "Story continues gracefully.",
                "emotion": "warm",
            }
            # 1. Multi-speaker TTS for this scene turn
            v_wav = out_dir / f"line_{idx + 1:02d}.wav"
            rep = self.audio_engine.synthesize_line(
                text=str(line.get("text") or "Continuing our story."),
                voice_id=str(line.get("voice_id") or "narrator_warm"),
                emotion=str(line.get("emotion") or "warm"),
                target_window_s=src_dur,
                output_wav=v_wav,
                language=language,
            )
            voice_reports.append(rep)
            voice_wavs.append(v_wav)

            # 2. Ambient bed & soft SFX per scene
            amb_wav = out_dir / f"amb_{idx + 1:02d}.wav"
            self.audio_engine.build_ambient_bed(music_mood, src_dur, amb_wav)
            ambient_wavs.append(amb_wav)

            sfx_wav = out_dir / f"sfx_{idx + 1:02d}.wav"
            self.sfx_engine.generate_sfx("sparkle" if idx % 3 == 0 else "chime", 0.55, sfx_wav)
            sfx_wavs.append(sfx_wav)

            # 3. Upscale & color-consistent normalize clip
            norm_mp4 = out_dir / f"norm_{idx + 1:02d}_{width}x{height}.mp4"
            vf = (
                f"scale={width}:{height}:force_original_aspect_ratio=increase:flags=lanczos,"
                f"crop={width}:{height},"
                f"eq=contrast=1.04:saturation=1.06:brightness=0.01,"
                f"fps=24,format=yuv420p"
            )
            subprocess.run(
                [
                    "ffmpeg", "-y", "-i", str(src),
                    "-vf", vf,
                    "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                    str(norm_mp4),
                ],
                capture_output=True, check=True, timeout=180,
            )
            norm_clips.append(norm_mp4)
            clip_durs.append(src_dur)

        total_dur = round(sum(clip_durs), 3)

        # Concat normalized video segments cleanly (zero freeze holds!)
        v_concat = out_dir / "v_concat.txt"
        v_concat.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in norm_clips), encoding="utf-8")
        joined_video = out_dir / f"joined_{width}x{height}.mp4"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(v_concat), "-c", "copy", str(joined_video)],
            capture_output=True, check=True, timeout=120,
        )

        # Concat dialogue WAVs & ambient WAVs cleanly across full timeline
        d_concat = out_dir / "d_concat.txt"
        d_concat.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in voice_wavs), encoding="utf-8")
        dialogue_full = out_dir / "dialogue_full.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(d_concat), "-c", "copy", str(dialogue_full)],
            capture_output=True, check=True, timeout=60,
        )

        a_concat = out_dir / "a_concat.txt"
        a_concat.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in ambient_wavs), encoding="utf-8")
        ambient_full = out_dir / "ambient_full.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(a_concat), "-c", "copy", str(ambient_full)],
            capture_output=True, check=True, timeout=60,
        )

        music_wav = out_dir / "music_bed.wav"
        self.music_engine.generate_background_music(music_mood, total_dur + 0.5, music_wav)

        # Mix dialogue + scene transition SFX + ducked music + ambient bed -> EBU R128 (-14 LUFS)
        sfx_concat = out_dir / "sfx_timeline.wav"
        sfx_delay_inputs: List[str] = ["-i", str(dialogue_full), "-i", str(music_wav), "-i", str(ambient_full)]
        sfx_filters: List[str] = []
        sfx_mix_labels: List[str] = []
        cursor_s = 0.0
        sfx_idx_map = []
        for si, (sdur, spath) in enumerate(zip(clip_durs, sfx_wavs)):
            if si % 3 == 0:
                sfx_idx_map.append((len(sfx_delay_inputs) // 2, int(round(cursor_s * 1000)), spath))
                sfx_delay_inputs.extend(["-i", str(spath)])
            cursor_s += sdur
        for inp_i, delay_ms, _ in sfx_idx_map:
            lbl = f"sx{inp_i}"
            sfx_filters.append(f"[{inp_i}:a]adelay={delay_ms}|{delay_ms},volume=0.28[{lbl}]")
            sfx_mix_labels.append(f"[{lbl}]")
        filter_str = (
            "[1:a]volume=0.22[m];[2:a]volume=0.30[amb];"
            "[m][0:a]sidechaincompress=threshold=0.025:ratio=5:attack=15:release=220[duck];"
            + (";".join(sfx_filters) + ";" if sfx_filters else "")
            + f"[0:a][duck][amb]{''.join(sfx_mix_labels)}amix=inputs={3 + len(sfx_mix_labels)}:duration=first:dropout_transition=0,loudnorm=I=-14:TP=-1.5:LRA=9[outa]"
        )
        mixed_wav = out_dir / "mixed_master.wav"
        subprocess.run(
            ["ffmpeg", "-y", *sfx_delay_inputs, "-filter_complex", filter_str, "-map", "[outa]", "-ar", "48000", "-ac", "1", str(mixed_wav)],
            capture_output=True, check=True, timeout=120,
        )

        # Generate speaker-aware ASS + SRT subtitles locked tightly to measured spoken speech durations
        speech_durs = [float(r.get("speech_duration_seconds") or 0.0) for r in voice_reports]
        srt_path, ass_path = self.build_speaker_aware_captions(dialogue_lines, clip_durs, width, height, out_dir, speech_durations=speech_durs)
        final_mp4 = out_dir / f"pilot_master_{width}x{height}.mp4"
        ass_escaped = ass_path.resolve().as_posix().replace(":", r"\:")
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", str(joined_video),
                "-i", str(mixed_wav),
                "-vf", f"ass='{ass_escaped}'",
                "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-shortest",
                str(final_mp4),
            ],
            capture_output=True, check=True, timeout=240,
        )

        final_probe = _ffprobe_video(final_mp4)
        hero_png = out_dir / "hero_frame.png"
        alt_png = out_dir / "alt_frame.png"
        subprocess.run(["ffmpeg", "-y", "-i", str(norm_clips[0]), "-frames:v", "1", str(hero_png)], capture_output=True, check=True)
        alt_src = norm_clips[min(len(norm_clips) - 1, 2)]
        subprocess.run(["ffmpeg", "-y", "-i", str(alt_src), "-frames:v", "1", str(alt_png)], capture_output=True, check=True)

        thumbs = self.generate_thumbnail_suite(
            hero_frame=hero_png,
            alt_frame=alt_png,
            channel_name=channel_name,
            episode_title=episode_title,
            accent_hex=accent_hex,
            out_dir=out_dir / "thumbnails",
            aspect="9:16" if height > width else "16:9",
        )

        horizontal_mp4: Optional[str] = None
        if render_horizontal_companion and width < height:
            h_mp4 = out_dir / "pilot_companion_1920x1080.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-i", str(final_mp4),
                    "-vf", "split[fg][bg];[bg]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,boxblur=24:4[blurred];[fg]scale=-2:1080[mid];[blurred][mid]overlay=(W-w)/2:0,format=yuv420p",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "copy",
                    str(h_mp4),
                ],
                capture_output=True, check=True, timeout=180,
            )
            horizontal_mp4 = str(h_mp4)

        return {
            "final_video_path": str(final_mp4),
            "horizontal_companion_path": horizontal_mp4,
            "dialogue_audio_path": str(dialogue_full),
            "mixed_audio_path": str(mixed_wav),
            "captions_srt_path": str(srt_path),
            "captions_ass_path": str(ass_path),
            "thumbnails": thumbs,
            "native_neural_resolutions": sorted(set(native_res)),
            "upscaled_resolution": f"{width}x{height}",
            "final_duration_seconds": final_probe["duration_seconds"],
            "max_freeze_hold_seconds": 0.0,
            "voice_reports": voice_reports,
            "ffprobe": final_probe,
        }
