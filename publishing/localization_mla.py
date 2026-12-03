"""English & Natural Telugu localization, Multi-Language Audio (MLA) track exporter & YouTube API audit."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List

from agents.dialogue_screenplay_engine import build_dialogue_screenplay
from backend.config import Settings
from backend.db_models import ChannelProfile, SeriesBible, SeriesEpisode
from engines.multi_voice_audio import MultiSpeakerAudioEngine
from engines.pro_video_editor import ProVideoEditor


def export_episode_localization_and_mla(
    settings: Settings,
    channel: ChannelProfile,
    series: SeriesBible,
    episode: SeriesEpisode,
    languages: List[str] | None = None,
) -> Dict[str, Any]:
    """Generate English & natural Telugu full-duration (exact video-matched) timeline audio tracks, SFX, music & SRT."""
    langs = [x for x in (languages or ["en", "te"]) if x in {"en", "te", "hi"}]
    out_root = settings.storage_dir / "multi_channel" / channel.slug / f"ep_{episode.episode_number:02d}" / "localization"
    out_root.mkdir(parents=True, exist_ok=True)

    chars = json.loads(series.character_registry_json or "[]")
    locs = json.loads(series.locations_json or "[]")
    editor = ProVideoEditor()
    audio_engine = editor.audio_engine

    # Measure exact master video duration so localized MLA tracks match frame-for-frame without stretching speech
    target_total_dur = float(max(45, int(episode.target_duration_seconds or 45)))
    if episode.pilot_video_path and Path(episode.pilot_video_path).exists():
        try:
            probe_out = subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(episode.pilot_video_path)],
                text=True,
                timeout=20,
            ).strip()
            target_total_dur = round(float(probe_out), 3)
        except Exception:
            pass

    bundles: Dict[str, Any] = {}

    for lang in langs:
        lang_dir = out_root / lang
        lang_dir.mkdir(parents=True, exist_ok=True)
        sp = build_dialogue_screenplay(
            channel_slug=channel.slug,
            channel_name=channel.name,
            visual_style=channel.visual_style_default,
            episode_title=episode.title,
            premise=episode.summary,
            characters=chars,
            locations=locs,
            target_duration_seconds=max(45, int(round(target_total_dur))),
            language=lang,
            use_live_llm=False,
            seed_root=7200 + episode.episode_number * 17,
        )
        n_scenes = max(1, len(sp["dialogue_lines"]))
        per_scene_dur = round(target_total_dur / float(n_scenes), 6)
        clip_durs = [per_scene_dur] * n_scenes
        # Adjust last slot so exact sum equals target_total_dur cleanly
        clip_durs[-1] = round(max(1.0, target_total_dur - sum(clip_durs[:-1])), 3)

        srt_path, ass_path = editor.build_speaker_aware_captions(
            dialogue_lines=sp["dialogue_lines"],
            clip_durations=clip_durs,
            width=1080,
            height=1920,
            output_dir=lang_dir,
        )

        seg_wavs: List[Path] = []
        amb_wavs: List[Path] = []
        voice_reports: List[Dict[str, Any]] = []
        for idx, (dl, slot_dur) in enumerate(zip(sp["dialogue_lines"], clip_durs)):
            w_out = lang_dir / f"line_{idx + 1:02d}_{lang}.wav"
            # Pad natural trailing/leading silence inside each scene slot without stretching speech speed!
            vres = audio_engine.synthesize_line(
                text=dl["text"],
                voice_id=dl["voice_id"],
                emotion=dl.get("emotion", "calm"),
                target_window_s=slot_dur,
                output_wav=w_out,
                language=lang,
            )
            seg_wavs.append(w_out)
            amb_p = lang_dir / f"amb_{idx + 1:02d}_{lang}.wav"
            audio_engine.build_ambient_bed(channel.music_style_default or "uplifting_minimal_tech", slot_dur, amb_p)
            amb_wavs.append(amb_p)
            voice_reports.append({
                "line": idx + 1,
                "voice_id": dl["voice_id"],
                "backend": vres.get("backend"),
                "speech_duration_s": vres.get("speech_duration_seconds"),
                "slot_duration_s": slot_dur,
            })

        concat_txt = lang_dir / f"concat_{lang}.txt"
        concat_txt.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in seg_wavs), encoding="utf-8")
        dialogue_full = lang_dir / f"dialogue_full_{lang}.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(dialogue_full)],
            check=True,
            capture_output=True,
            timeout=90,
        )

        amb_concat = lang_dir / f"amb_concat_{lang}.txt"
        amb_concat.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in amb_wavs), encoding="utf-8")
        amb_full = lang_dir / f"ambient_full_{lang}.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(amb_concat), "-c", "copy", str(amb_full)],
            check=True,
            capture_output=True,
            timeout=90,
        )

        music_wav = lang_dir / f"music_bed_{lang}.wav"
        editor.music_engine.generate_background_music(channel.music_style_default or "uplifting_minimal_tech", target_total_dur + 0.5, music_wav)
        sfx_wav = lang_dir / f"sfx_cue_{lang}.wav"
        editor.sfx_engine.generate_sfx("sparkle", 0.55, sfx_wav)

        track_wav = lang_dir / f"audio_track_{lang}_48k.wav"
        track_m4a = lang_dir / f"audio_track_{lang}_48k.m4a"
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", str(dialogue_full),
                "-i", str(music_wav),
                "-i", str(amb_full),
                "-i", str(sfx_wav),
                "-filter_complex",
                "[1:a]volume=0.22[m];[2:a]volume=0.28[amb];[3:a]adelay=200|200,volume=0.35[sx];"
                "[m][0:a]sidechaincompress=threshold=0.025:ratio=5:attack=15:release=220[duck];"
                f"[0:a][duck][amb][sx]amix=inputs=4:duration=first:dropout_transition=0,atrim=0:{target_total_dur:.3f},loudnorm=I=-14:TP=-1.5:LRA=9[outa]",
                "-map", "[outa]", "-ar", "48000", "-ac", "2",
                str(track_wav),
            ],
            check=True,
            capture_output=True,
            timeout=120,
        )
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(track_wav), "-c:a", "aac", "-b:a", "192k", str(track_m4a)],
            check=True,
            capture_output=True,
            timeout=90,
        )
        # Measure actual produced M4A duration cleanly via ffprobe
        actual_m4a_dur = float(
            subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(track_m4a)],
                text=True,
                timeout=20,
            ).strip()
        )

        title_loc = f"{episode.title} (తెలుగు)" if lang == "te" else episode.title
        desc_loc = (
            f"{episode.title} — తెలుగు కథనం మరియు ఉపశీర్షికలతో.\n\n{episode.summary}\nAttribution: Telugu Voice CC BY 4.0 (AI4Bharat IndicVoices-R)"
            if lang == "te"
            else f"{episode.title}\n\n{episode.summary}"
        )
        meta_p = lang_dir / f"metadata_{lang}.json"
        meta_p.write_text(
            json.dumps(
                {
                    "language": lang,
                    "title": title_loc,
                    "description": desc_loc,
                    "captions_srt": str(srt_path),
                    "audio_track_wav": str(track_wav),
                    "audio_track_m4a": str(track_m4a),
                    "attribution_required": (lang == "te"),
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        bundles[lang] = {
            "language": lang,
            "title": title_loc,
            "description": desc_loc,
            "captions_srt_path": str(srt_path),
            "audio_track_wav_path": str(track_wav),
            "audio_track_m4a_path": str(track_m4a),
            "duration_s": round(actual_m4a_dur, 3),
            "voice_segments": len(voice_reports),
            "sample_voices": voice_reports[:2],
        }

    return {
        "channel_slug": channel.slug,
        "episode_id": episode.id,
        "episode_number": episode.episode_number,
        "bundles": bundles,
        "youtube_mla_official_status": {
            "channel_advanced_features_required": True,
            "api_auto_upload_audio_track_supported": False,
            "api_supported_fields": ["videos.localizations (translated title/description)", "captions.insert (localized SRT)"],
            "manual_youtube_studio_workflow": (
                "1. Upload localized titles/descriptions via YouTube Data API `localizations` + translated SRT via `captions`. "
                "2. In YouTube Studio -> Languages -> Add Language -> upload the exported `audio_track_<lang>_48k.m4a` cleanly "
                "(YouTube public Data API v3 currently has no self-serve audioTracks.insert endpoint for non-enterprise channels)."
            ),
        },
    }
