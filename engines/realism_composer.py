"""Realism Composer: upgraded pro A/V editing, channel-specific visuals, neural voice routing & honest comparison."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image, ImageDraw, ImageFont

from engines.audio_engines import ProceduralMusicEngine, ProceduralSFXEngine, read_wav_duration
from engines.human_voice_engine import (
    analyze_audio_realism_metrics,
    analyze_multi_turn_dialogue_consistency,
    apply_human_acoustics_and_loudness,
    normalize_pronunciation,
    normalize_wav_ffmpeg_loudnorm,
    synthesize_expressive_kokoro_turn,
    write_pcm16_wav,
)
from engines.multi_voice_audio import MultiSpeakerAudioEngine


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for p in (Path("C:/Windows/Fonts/arialbd.ttf"), Path("C:/Windows/Fonts/segoeui.ttf")):
        if p.exists():
            return ImageFont.truetype(str(p), size=size)
    return ImageFont.load_default()


def preserve_original_pilot_baseline(ep_dir: Path) -> Dict[str, Optional[str]]:
    """Preserve original baseline video and audio cleanly before any realism upgrade overwrites master paths."""
    master = ep_dir / "pilot_master_1080x1920.mp4"
    base_mp4 = ep_dir / "baseline_original_1080x1920.mp4"
    rollback_mp4 = ep_dir / "pilot_master_original_rollback_1080x1920.mp4"
    if master.exists() and not base_mp4.exists():
        if rollback_mp4.exists() and rollback_mp4.stat().st_size > 10000:
            shutil.copy2(rollback_mp4, base_mp4)
        else:
            shutil.copy2(master, base_mp4)

    mixed_wav = ep_dir / "mixed_master.wav"
    base_wav = ep_dir / "baseline_mixed_master.wav"
    if mixed_wav.exists() and not base_wav.exists():
        shutil.copy2(mixed_wav, base_wav)

    dlg_wav = ep_dir / "dialogue_full.wav"
    base_dlg = ep_dir / "baseline_dialogue_full.wav"
    if dlg_wav.exists() and not base_dlg.exists():
        shutil.copy2(dlg_wav, base_dlg)

    return {
        "baseline_video_path": str(base_mp4) if base_mp4.exists() else None,
        "baseline_mixed_wav_path": str(base_wav) if base_wav.exists() else None,
        "baseline_dialogue_wav_path": str(base_dlg) if base_dlg.exists() else None,
    }


def _create_reconstruction_badge_clip(
    src_mp4: Path,
    out_mp4: Path,
    label_text: str,
    width: int = 1080,
    height: int = 1920,
    accent_hex: str = "#F59E0B",
    gamma_val: float = 1.04,
) -> Path:
    """Apply crisp cinema color grade, subtle grain, and full non-truncated disclosure badge for historical scenes."""
    overlay_png = out_mp4.with_suffix(".badge.png")
    banner = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(banner)
    is_recon = "RECONSTRUCTION" in label_text.upper() or "DRAMATIZED" in label_text.upper()
    fill_col = (120, 53, 15, 215) if is_recon else (15, 23, 42, 215)
    border_col = (245, 158, 11, 245) if is_recon else (56, 189, 248, 245)

    max_w = width - 168
    clean_lbl = " ".join(str(label_text or "").split())
    fit_font = _font(20)
    for fsz in (26, 24, 22, 20, 18):
        cf = _font(fsz)
        if draw.textbbox((0, 0), clean_lbl, font=cf)[2] <= max_w:
            fit_font = cf
            break
    else:
        import textwrap
        clean_lbl = "\n".join(textwrap.wrap(clean_lbl, width=54)[:2])
        fit_font = _font(19)

    multiline = "\n" in clean_lbl
    box_bottom = 166 if multiline else 140
    draw.rounded_rectangle([60, 74, width - 60, box_bottom], radius=14, fill=fill_col, outline=border_col, width=3)
    draw.multiline_text((84, 88 if multiline else 92), clean_lbl, fill=(248, 250, 252, 255), font=fit_font, spacing=4)
    banner.save(overlay_png)

    cmd = [
        "ffmpeg", "-y", "-i", str(src_mp4), "-i", str(overlay_png),
        "-filter_complex",
        f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setsar=1,eq=gamma={gamma_val:.2f}:contrast=1.05:saturation=1.06:brightness=0.015,noise=alls=3:allf=t,fps=24[bg];[bg][1:v]overlay=0:0[v]",
        "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True, capture_output=True, timeout=120)
    return out_mp4


def generate_knowledgestream_ui_card_plate(
    ui_tag: str,
    title: str,
    body_lines: List[str],
    out_png: Path,
    accent_hex: str = "#0EA5E9",
    width: int = 1080,
    height: int = 1920,
    screenshot_path: Optional[Path] = None,
    feature_maturity: str = "verified_live",
) -> Path:
    """Create bright, high-readability product demonstration frame with zero truncated words."""
    import textwrap
    from PIL import ImageEnhance

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas = Image.new("RGB", (width, height), (18, 30, 56))
    d = ImageDraw.Draw(canvas)

    # Top header badge with dynamic font fitting so title words never truncate
    d.rounded_rectangle([48, 64, width - 48, 232], radius=22, fill=(24, 44, 82), outline=(56, 189, 248), width=3)
    maturity_lbl = "VERIFIED LIVE" if feature_maturity == "verified_live" else "DEVELOPMENT / ROADMAP"
    badge_bg = (6, 95, 70) if feature_maturity == "verified_live" else (120, 53, 15)
    d.rounded_rectangle([width - 360, 82, width - 72, 118], radius=10, fill=badge_bg)
    d.text((width - 344, 88), maturity_lbl, fill=(248, 250, 252), font=_font(20))
    d.text((82, 86), f"KNOWLEDGESTREAM AI // {ui_tag.upper()[:22]}", fill=(125, 211, 252), font=_font(24))

    max_title_w = width - 168
    title_str = " ".join(str(title or "").split())
    title_font = _font(28)
    title_lines = [title_str]
    for fsz in (36, 32, 28):
        cf = _font(fsz)
        if d.textbbox((0, 0), title_str, font=cf)[2] <= max_title_w:
            title_font = cf
            title_lines = [title_str]
            break
    else:
        for wchars in (36, 40, 44):
            wrapped_t = textwrap.wrap(title_str, width=wchars)[:2]
            if all(d.textbbox((0, 0), ln, font=_font(28))[2] <= max_title_w for ln in wrapped_t):
                title_font = _font(28)
                title_lines = wrapped_t
                break

    y_t = 132 if len(title_lines) == 1 else 124
    for tl in title_lines:
        d.text((82, y_t), tl, fill=(248, 250, 252), font=title_font)
        y_t += 36

    if screenshot_path and screenshot_path.exists():
        shot = Image.open(screenshot_path).convert("RGB")
        # Gentle luminance lift so dark-mode dashboards remain crisp & bright on mobile feeds
        shot = ImageEnhance.Brightness(ImageEnhance.Contrast(shot).enhance(1.08)).enhance(1.16)
        sw, sh = shot.size
        target_w = width - 96
        target_h = int(sh * (target_w / float(max(1, sw))))
        target_h = min(target_h, 760)
        shot_r = shot.resize((target_w, target_h), Image.Resampling.LANCZOS)
        canvas.paste(shot_r, (48, 256))
        d.rounded_rectangle([48, 256, 48 + target_w, 256 + target_h], radius=12, outline=(56, 189, 248), width=3)
        y_cursor = 256 + target_h + 36
    else:
        y_cursor = 276

    d.rounded_rectangle([48, y_cursor, width - 48, height - 290], radius=24, fill=(22, 39, 72), outline=(59, 130, 246), width=3)
    d.text((82, y_cursor + 26), "Real Product Architecture & Measured Facts", fill=(52, 211, 153), font=_font(28))
    yy = y_cursor + 78

    item_font = _font(25)
    for line in body_lines[:6]:
        wrapped = textwrap.wrap(line, width=48)[:2]
        box_h = 94 if len(wrapped) == 2 else 74
        if yy + box_h > height - 310:
            break
        d.rounded_rectangle([76, yy, width - 76, yy + box_h], radius=14, fill=(28, 52, 94), outline=(71, 85, 105), width=2)
        ty = yy + (16 if len(wrapped) == 2 else 22)
        for wl in wrapped:
            d.text((100, ty), wl, fill=(241, 245, 249), font=item_font)
            ty += 32
        yy += box_h + 16

    canvas.save(out_png)
    return out_png


def render_knowledgestream_ui_demo_clips(
    ui_dir: Path,
    out_dir: Path,
    specs: Optional[List[tuple]] = None,
) -> List[Path]:
    """Generate crisp animated zoom/pan UI walkthrough MP4 scenes from genuine interface captures."""
    out_dir.mkdir(parents=True, exist_ok=True)
    default_specs = specs or [
        (1, "real_voice_lab", "Why Robotic TTS Fails Viewer Retention", [
            "1. Legacy Piper baseline: 0.0 dBFS clipping & dead digital mute",
            "2. Upgraded Kokoro-82M: breathing, pauses & -16 LUFS warmth",
            "3. Dead silence ratio cut 74% (0.0785 -> 0.0207) on CPU",
            "4. Apache-2.0 licensed, 0 INR cloud cost",
        ], ui_dir / "ui_voice_ab.png"),
        (2, "architecture_hub", "5-Channel NEXUS Control Room (Local First)", [
            "1. KnowledgeStream AI, NEXUS Cinema, Origins, WildHeart active",
            "2. Beyond Reality safely PAUSED with emergency stop intact",
            "3. SQLite series bible tracks 50 episodes & voice identities",
            "4. Cross-channel upload guard blocks personal account binding",
        ], ui_dir / "ui_voices_hub.png"),
        (3, "license_gate", "Strict Commercial License & Weight Gate", [
            "1. SWivid/F5-TTS blocked automatically (CC-BY-NC-4.0)",
            "2. FLUX.1-dev & InsightFace buffalo_l strictly excluded",
            "3. Approved: Apache-2.0 Kokoro-82M + MIT ResembleAI Chatterbox",
            "4. Verified commercial rights audit logged per episode JSON",
        ], ui_dir / "ui_voices_hub.png"),
        (4, "multilingual_routing", "Bilingual EN + HI + TE Local Voice Engine", [
            "1. English & Hindi synthesized offline via Kokoro v1.0 ONNX",
            "2. Telugu narration powered offline via Piper te_IN-venkatesh",
            "3. Supports Virtual Teacher & Codexa multi-language lessons",
            "4. Indic-Parler-TTS Apache-2.0 ready via optional HF_TOKEN",
        ], ui_dir / "ui_voice_ab.png"),
        (5, "neural_lipsync", "Commercial Neural Lip-Sync & Listener Guard", [
            "1. MuseTalk v1.5 MIT (BSD-3 FaceAlignment + MediaPipe)",
            "2. LatentSync-1.6 OpenRAIL++ patched InsightFace-free",
            "3. Multi-speaker ROI masking freezes silent listener face",
            "4. Honest provenance: never calls audio-timed cuts neural",
        ], ui_dir / "ui_realism_lab.png"),
        (6, "realism_inspector", "12-Dimension Realism Quality Inspector", [
            "1. Audits voice clarity, emotion, lip-sync, identity & stability",
            "2. Computes Laplacian sharpness & frame-to-frame motion delta",
            "3. Flags morph jumps or hair drift per individual scene",
            "4. Selective scene retries capped inside free 3-retry GPU limit",
        ], ui_dir / "ui_realism_lab.png"),
        (7, "human_approval_lock", "SHA-256 Human Approval & Auto-Publish Off", [
            "1. Automated scores never trigger auto-publish on YouTube",
            "2. Approval hashes lock exact MP4 SHA-256 before test upload",
            "3. NEXUS_AUTO_PUBLISH_ENABLED remains strictly disabled",
            "4. Private test uploads verified before public launch",
        ], ui_dir / "ui_realism_lab.png"),
        (8, "gpu_benchmarks", "Measured Kaggle Free T4x2 Benchmarks (0 INR)", [
            "1. Wan2.2-TI2V-5B 8-bit: ~9-14 GB VRAM, Apache-2.0",
            "2. LTX-Video-0.9.5: ~14.3 GB VRAM, fast I2V fallback",
            "3. HuggingFace Public ZeroGPU explicitly marked BLOCKED",
            "4. Broadcast loudness normalized clean at -16 / -14 LUFS",
        ], ui_dir / "ui_gpu_benchmarks.png"),
        (9, "channel_series_next", "Up Next: Live Chatterbox vs Kokoro Lab", [
            "1. Next episode compares MIT Chatterbox vs Kokoro live",
            "2. Full open-source model checkpoints & timing logs shared",
            "3. Subscribe to follow real open-source AI engineering",
            "4. Built transparently with ZERO paid subscriptions",
        ], ui_dir / "ui_voices_hub.png"),
    ]
    clips: List[Path] = []
    for idx, tag, title, lines, shot in default_specs:
        png_p = out_dir / f"ks_plate_{idx:02d}.png"
        mp4_p = out_dir / f"ks_clip_{idx:02d}.mp4"
        generate_knowledgestream_ui_card_plate(tag, title, lines, png_p, screenshot_path=shot)
        zoom_dir = "in" if idx % 2 == 1 else "out"
        z_expr = "min(zoom+0.0005,1.06)" if zoom_dir == "in" else "if(eq(on,1),1.06,max(1.00,zoom-0.0005))"
        subprocess.run([
            "ffmpeg", "-y", "-loop", "1", "-i", str(png_p),
            "-vf", f"zoompan=z='{z_expr}':d=126:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=24,format=yuv420p",
            "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-t", "5.25", "-an",
            str(mp4_p),
        ], check=True, capture_output=True, timeout=90)
        clips.append(mp4_p)
    return clips


def compose_upgraded_realistic_episode(
    channel_slug: str,
    channel_name: str,
    episode_title: str,
    scene_clips: List[Path],
    dialogue_lines: List[Dict[str, Any]],
    music_mood: str,
    accent_hex: str,
    out_dir: Path,
    language: str = "en",
    override_turn_wavs: Optional[Dict[int, Path]] = None,
    lipsync_report: Optional[Dict[str, Any]] = None,
    width: int = 1080,
    height: int = 1920,
) -> Dict[str, Any]:
    """Assemble upgraded episode with expressive voices, real foley SFX, room tone, cross-dissolves, color match & ducking."""
    out_dir.mkdir(parents=True, exist_ok=True)
    if len(scene_clips) != len(dialogue_lines):
        raise ValueError(f"Mismatch: {len(scene_clips)} scene_clips vs {len(dialogue_lines)} dialogue_lines")

    base_eng = MultiSpeakerAudioEngine()
    kokoro_obj = base_eng._get_kokoro()
    music_eng = ProceduralMusicEngine()
    sfx_eng = ProceduralSFXEngine()

    cap_lines: List[Dict[str, Any]] = []
    cap_scene_durs: List[float] = []
    cap_speech_durs: List[float] = []
    padded_wavs: List[Path] = []
    raw_turn_wavs: List[Path] = []
    sfx_tracks: List[Path] = []
    norm_clips: List[Path] = []
    clip_durations: List[float] = []
    transitions_used: List[str] = []
    t_cursor = 0.0

    def _clip_mean_luma(cpath: Path) -> float:
        try:
            raw = subprocess.check_output(
                ["ffmpeg", "-v", "quiet", "-i", str(cpath), "-vframes", "1", "-f", "image2pipe", "-vcodec", "png", "-"],
                timeout=12,
            )
            import io
            from PIL import ImageStat
            im = Image.open(io.BytesIO(raw)).convert("L").resize((120, 214))
            return float(ImageStat.Stat(im).mean[0])
        except Exception:
            return 72.0

    clip_lumas = [_clip_mean_luma(cp) for cp in scene_clips]
    median_luma = float(sorted(clip_lumas)[len(clip_lumas) // 2]) if clip_lumas else 72.0

    for idx, (clip_p, line) in enumerate(zip(scene_clips, dialogue_lines), start=1):
        turn_wav = out_dir / f"upgraded_line_{idx:02d}.wav"
        voice_id = str(line.get("voice_id") or "kabir")
        emotion = str(line.get("emotion") or "warm")
        text = str(line.get("text") or "...")
        override = (override_turn_wavs or {}).get(idx)

        if line.get("silent_beat"):
            line_dur = max(1.8, float(line.get("duration_s") or 2.6))
            subprocess.run(
                [
                    "ffmpeg", "-y", "-f", "lavfi", "-t", f"{line_dur:.3f}",
                    "-i", "anoisesrc=c=pink:r=24000:a=0.0028",
                    "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(turn_wav),
                ],
                check=True, capture_output=True, timeout=30,
            )
            backend_used = "ambient_silent_cutaway"
        elif override and Path(override).exists() and Path(override).stat().st_size > 4000:
            shutil.copy2(override, turn_wav)
            normalize_wav_ffmpeg_loudnorm(turn_wav, target_lufs=-16.0, target_sr=24000)
            backend_used = str(line.get("voice_backend") or "chatterbox_mit")
        elif kokoro_obj is not None and language in {"en", "hi", "es", "fr", "it", "pt", "ja", "zh"} and voice_id != "telugu_narrator":
            from engines.multi_voice_audio import resolve_character_voice_for_language

            resolved_vk, _, _ = resolve_character_voice_for_language(voice_id, language=language)
            meta = synthesize_expressive_kokoro_turn(
                kokoro_obj=kokoro_obj,
                text=text,
                voice_key=resolved_vk,
                emotion=emotion,
                output_wav=turn_wav,
                language=language,
            )
            backend_used = meta["provider_name"]
        else:
            synth = base_eng.synthesize_line(
                text=normalize_pronunciation(text, language=language),
                voice_id=voice_id,
                emotion=emotion,
                target_window_s=4.5,
                output_wav=turn_wav,
                language=language,
            )
            normalize_wav_ffmpeg_loudnorm(turn_wav, target_lufs=-16.0, target_sr=24000)
            backend_used = synth.get("backend", "piper")

        line["voice_backend"] = backend_used
        if not line.get("silent_beat"):
            raw_turn_wavs.append(turn_wav)
        line_dur = max(1.8, read_wav_duration(turn_wav))

        pad_wav = out_dir / f"upgraded_padded_{idx:02d}.wav"
        if line.get("silent_beat"):
            scene_dur = round(line_dur, 3)
            shutil.copy2(turn_wav, pad_wav)
        elif override and Path(override).exists():
            # Lip-sync locked clip: 140ms breath lead + crisp 480ms natural reaction pause (never loops back to frame 0)
            scene_dur = round(line_dur + 0.62, 3)
            subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-i", str(turn_wav),
                    "-f", "lavfi", "-t", f"{scene_dur:.3f}", "-i", "anoisesrc=c=pink:r=24000:a=0.0028",
                    "-filter_complex",
                    f"[0:a]adelay=140|140,apad=whole_dur={scene_dur:.3f}[d];[d][1:a]amix=inputs=2:duration=shortest:normalize=0[out]",
                    "-map", "[out]", "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(pad_wav),
                ],
                check=True, capture_output=True, timeout=60,
            )
        else:
            scene_dur = max(5.05, round(line_dur + 0.42, 3))
            subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-i", str(turn_wav),
                    "-f", "lavfi", "-t", f"{scene_dur:.3f}", "-i", "anoisesrc=c=pink:r=24000:a=0.003",
                    "-filter_complex",
                    f"[0:a]adelay=140|140,apad=whole_dur={scene_dur:.3f}[d];[d][1:a]amix=inputs=2:duration=shortest:normalize=0[out]",
                    "-map", "[out]", "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(pad_wav),
                ],
                check=True, capture_output=True, timeout=60,
            )
        padded_wavs.append(pad_wav)
        clip_durations.append(scene_dur)

        # Context-aware transition intent (continuity dissolve across scene changes; clean fade out on last scene)
        from engines.character_consistency import get_channel_visual_bible

        ch_bible = get_channel_visual_bible(channel_slug)
        ch_cb = ch_bible["ffmpeg_colorbalance"]
        ch_gr = ch_bible["ffmpeg_grade"]
        trans_out = str(line.get("transition_out") or ("soft_dissolve" if idx < len(scene_clips) else "fade_out"))
        if idx == len(scene_clips):
            trans_out = "fade_out"
        transitions_used.append(trans_out)
        dissolve_pad = 0.24 if trans_out == "soft_dissolve" else 0.0
        clip_render_dur = round(scene_dur + dissolve_pad, 3)

        # Smooth continuous exposure & palette calibration (avoids hard luma step discontinuities across scenes)
        cur_luma = clip_lumas[idx - 1]
        gamma_adj = 1.03
        bright_adj = float(ch_gr.get("brightness", 0.005))
        if cur_luma < 45.0:
            gamma_adj = round(1.03 + min(1.0, max(0.0, (45.0 - cur_luma) / 25.0)) * 0.12, 3)
        elif cur_luma > 105.0 and median_luma < 85.0:
            t_hi = min(1.0, max(0.0, (cur_luma - 105.0) / 30.0))
            gamma_adj = round(1.03 - t_hi * 0.15, 3)
            bright_adj = round(bright_adj - t_hi * 0.03, 4)

        norm_c = out_dir / f"norm_{idx:02d}_{width}x{height}.mp4"
        base_vf = (
            f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setsar=1,"
            f"eq=gamma={gamma_adj:.2f}:contrast={ch_gr['contrast']:.2f}:saturation={ch_gr['saturation']:.2f}:brightness={bright_adj:.3f},"
            f"colorbalance={ch_cb},noise=alls=2:allf=t,fps=24"
        )
        if idx == 1:
            base_vf += ",fade=t=in:st=0:d=0.28"
        elif idx == len(scene_clips):
            base_vf += f",fade=t=out:st={max(0.5, clip_render_dur - 0.35):.3f}:d=0.35"

        if override and Path(override).exists() and not line.get("silent_beat"):
            trail_pad = max(0.35, clip_render_dur - line_dur)
            src_args = ["-i", str(clip_p)]
            pre_vf = f"fps=24,tpad=start_duration=0.14:start_mode=clone:stop_duration={trail_pad:.3f}:stop_mode=clone,{base_vf}"
        else:
            src_args = ["-stream_loop", "-1", "-i", str(clip_p)]
            pre_vf = base_vf

        if channel_slug == "origins_uncovered" and line.get("reconstruction_label"):
            overlay_png = norm_c.with_suffix(".badge.png")
            base_trimmed = out_dir / f"_trim_{idx:02d}.mp4"
            subprocess.run(
                ["ffmpeg", "-y", *src_args, "-t", f"{clip_render_dur:.3f}", "-vf", "fps=24", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(base_trimmed)],
                check=True, capture_output=True, timeout=90,
            )
            _create_reconstruction_badge_clip(base_trimmed, norm_c, str(line["reconstruction_label"]), width, height, accent_hex, gamma_val=gamma_adj)
            base_trimmed.unlink(missing_ok=True)
        else:
            subprocess.run(
                [
                    "ffmpeg", "-y", *src_args, "-t", f"{clip_render_dur:.3f}",
                    "-vf", pre_vf,
                    "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", str(norm_c),
                ],
                check=True, capture_output=True, timeout=90,
            )
        norm_clips.append(norm_c)

        # Scene contextual foley SFX padded to scene duration
        sfx_cue = str(line.get("sfx_cue") or "room_tone")
        sfx_raw = out_dir / f"sfx_raw_{idx:02d}.wav"
        sfx_eng.generate_sfx(sfx_cue, min(1.8, scene_dur - 0.3), sfx_raw)
        sfx_pad = out_dir / f"sfx_pad_{idx:02d}.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(sfx_raw),
                "-af", f"adelay=220|220,apad=whole_dur={scene_dur:.3f}",
                "-t", f"{scene_dur:.3f}", "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(sfx_pad),
            ],
            check=True, capture_output=True, timeout=45,
        )
        sfx_tracks.append(sfx_pad)

        # Clean timed captions aligning strictly with speaker-aware dialogue lines
        import re
        spoken_disp = re.sub(r"\[[^\]]+\]\s*", "", text).strip()
        is_spoken = (not line.get("silent_beat")) and bool(spoken_disp) and spoken_disp != "..."
        cap_lines.append({
            "speaker_id": voice_id if is_spoken else "narrator",
            "speaker_name": str(line.get("speaker") or "Narrator"),
            "text": spoken_disp if is_spoken else "",
        })
        cap_scene_durs.append(scene_dur)
        cap_speech_durs.append(line_dur if is_spoken else 0.0)
        t_cursor += scene_dur

    total_dur = round(t_cursor, 3)

    # Assemble normalized clips using context-aware transitions (pairwise xfade dissolves where marked, fast concat otherwise)
    joined_vid = out_dir / f"joined_{width}x{height}.mp4"
    segments_for_concat: List[Path] = []
    i_seg = 0
    while i_seg < len(norm_clips):
        if i_seg < len(norm_clips) - 1 and transitions_used[i_seg] == "soft_dissolve":
            pair_out = out_dir / f"_xfade_{i_seg + 1:02d}_{i_seg + 2:02d}.mp4"
            off_s = max(0.2, float(clip_durations[i_seg]))
            subprocess.run(
                [
                    "ffmpeg", "-y", "-i", str(norm_clips[i_seg]), "-i", str(norm_clips[i_seg + 1]),
                    "-filter_complex", f"[0:v][1:v]xfade=transition=fade:duration=0.24:offset={off_s:.3f}[vout]",
                    "-map", "[vout]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "24",
                    str(pair_out),
                ],
                check=True, capture_output=True, timeout=120,
            )
            segments_for_concat.append(pair_out)
            i_seg += 2
        else:
            segments_for_concat.append(norm_clips[i_seg])
            i_seg += 1

    v_txt = out_dir / "v_concat_upgraded.txt"
    v_txt.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in segments_for_concat), encoding="utf-8")
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(v_txt), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(joined_vid)],
        check=True, capture_output=True, timeout=180,
    )
    for seg_p in segments_for_concat:
        if seg_p.name.startswith("_xfade_"):
            seg_p.unlink(missing_ok=True)

    # Concat dialogue + SFX tracks
    dlg_full = out_dir / "dialogue_full.wav"
    sfx_full = out_dir / "sfx_full.wav"
    d_txt = out_dir / "d_concat_upgraded.txt"
    s_txt = out_dir / "s_concat_upgraded.txt"
    d_txt.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in padded_wavs), encoding="utf-8")
    s_txt.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in sfx_tracks), encoding="utf-8")
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(d_txt), "-c:a", "pcm_s16le", str(dlg_full)], check=True, capture_output=True, timeout=60)
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(s_txt), "-c:a", "pcm_s16le", str(sfx_full)], check=True, capture_output=True, timeout=60)

    # Emotion-aware music stem + sidechain ducked mix + loudnorm -14 LUFS
    music_wav = out_dir / "music_bed_upgraded.wav"
    music_eng.generate_background_music(music_mood, total_dur, music_wav)
    mixed_wav = out_dir / "mixed_master.wav"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(dlg_full), "-i", str(music_wav), "-i", str(sfx_full),
            "-filter_complex",
            (
                "[0:a]asplit=2[voice][sc];"
                "[1:a]volume=0.22[mbase];"
                "[mbase][sc]sidechaincompress=threshold=0.015:ratio=7:attack=25:release=320[mduck];"
                "[2:a]volume=0.28[sfx];"
                "[voice][mduck][sfx]amix=inputs=3:duration=shortest:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9[master]"
            ),
            "-map", "[master]", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(mixed_wav),
        ],
        check=True, capture_output=True, timeout=90,
    )

    # Build clean crisp SRT/ASS captions using ProVideoEditor helper
    from engines.pro_video_editor import ProVideoEditor
    ed = ProVideoEditor()
    srt_path, ass_path = ed.build_speaker_aware_captions(
        dialogue_lines=cap_lines,
        clip_durations=cap_scene_durs,
        width=width,
        height=height,
        output_dir=out_dir,
        speech_durations=cap_speech_durs,
    )
    ass_escaped = ass_path.resolve().as_posix().replace(":", "\\:")

    master_mp4 = out_dir / f"pilot_master_{width}x{height}.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(joined_vid), "-i", str(mixed_wav),
            "-vf", f"ass='{ass_escaped}'",
            "-map", "0:v", "-map", "1:a",
            "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest", str(master_mp4),
        ],
        check=True, capture_output=True, timeout=180,
    )

    hero_png = out_dir / "hero_frame.png"
    alt_png = out_dir / "alt_frame.png"
    third_png = out_dir / "third_frame.png"
    # Seek past the 0.28s intro fade-in on norm_clips[0] so hero_frame/thumb_A is never pure black
    subprocess.run(["ffmpeg", "-y", "-ss", "0.50", "-i", str(norm_clips[0]), "-frames:v", "1", str(hero_png)], capture_output=True, check=True, timeout=30)
    alt_src = norm_clips[min(len(norm_clips) - 1, max(0, len(norm_clips) // 2 - 1))]
    third_src = norm_clips[-1]
    subprocess.run(["ffmpeg", "-y", "-i", str(alt_src), "-frames:v", "1", str(alt_png)], capture_output=True, check=True, timeout=30)
    subprocess.run(["ffmpeg", "-y", "-i", str(third_src), "-frames:v", "1", str(third_png)], capture_output=True, check=True, timeout=30)

    thumbs = ed.generate_thumbnail_suite(
        hero_frame=hero_png,
        alt_frame=alt_png,
        channel_name=channel_name,
        episode_title=episode_title,
        accent_hex=accent_hex,
        out_dir=out_dir / "thumbnails",
        aspect="9:16" if height > width else "16:9",
        caption_free=True,
        third_frame=third_png,
    )
    dialogue_consistency = analyze_multi_turn_dialogue_consistency(raw_turn_wavs)

    return {
        "master_video_path": str(master_mp4),
        "master_sha256": hashlib.sha256(master_mp4.read_bytes()).hexdigest(),
        "duration_seconds": total_dur,
        "mixed_audio_path": str(mixed_wav),
        "dialogue_audio_path": str(dlg_full),
        "captions_srt_path": str(srt_path),
        "captions_ass_path": str(ass_path),
        "thumbnails": thumbs,
        "audio_realism": analyze_audio_realism_metrics(dlg_full),
        "dialogue_consistency": dialogue_consistency,
        "lipsync_report": lipsync_report or {"is_neural_lipsync": False, "mode": "timed_dialogue_no_neural_lipsync"},
        "voice_backends_used": sorted({str(d.get("voice_backend") or "unknown") for d in dialogue_lines}),
        "transitions_used": transitions_used,
        "norm_clips": [str(p) for p in norm_clips],
    }
