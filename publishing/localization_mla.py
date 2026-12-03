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
    """Generate English & natural Telugu localized scripts, subtitles, titles, descriptions & MLA 48kHz tracks."""
    langs = [x for x in (languages or ["en", "te"]) if x in {"en", "te", "hi"}]
    out_root = settings.storage_dir / "multi_channel" / channel.slug / f"ep_{episode.episode_number:02d}" / "localization"
    out_root.mkdir(parents=True, exist_ok=True)

    chars = json.loads(series.character_registry_json or "[]")
    locs = json.loads(series.locations_json or "[]")
    audio_engine = MultiSpeakerAudioEngine()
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
            target_duration_seconds=max(45, int(episode.target_duration_seconds or 45)),
            language=lang,
            use_live_llm=False,
            seed_root=7200 + episode.episode_number * 17,
        )
        srt_path, _ = ProVideoEditor().build_speaker_aware_captions(
            dialogue_lines=sp["dialogue_lines"],
            clip_durations=[5.04] * len(sp["scenes"]),
            width=1080,
            height=1920,
            output_dir=lang_dir,
        )
        # Synthesize first 2 representative speaker lines + full dialogue concat track as clean 48kHz M4A/WAV MLA track
        seg_wavs: List[Path] = []
        voice_reports: List[Dict[str, Any]] = []
        for idx, dl in enumerate(sp["dialogue_lines"]):
            w_out = lang_dir / f"line_{idx + 1:02d}_{lang}.wav"
            vres = audio_engine.synthesize_line(
                text=dl["text"],
                voice_id=dl["voice_id"],
                emotion=dl.get("emotion", "calm"),
                target_window_s=3.8,
                output_wav=w_out,
                language=lang,
            )
            seg_wavs.append(w_out)
            voice_reports.append({"line": idx + 1, "voice_id": dl["voice_id"], "backend": vres.get("backend"), "duration_s": vres.get("speech_duration_seconds")})

        concat_txt = lang_dir / f"concat_{lang}.txt"
        concat_txt.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in seg_wavs), encoding="utf-8")
        track_wav = lang_dir / f"audio_track_{lang}_48k.wav"
        track_m4a = lang_dir / f"audio_track_{lang}_48k.m4a"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-ar", "48000", "-ac", "2", str(track_wav)],
            check=True,
            capture_output=True,
            timeout=90,
        )
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(track_wav), "-c:a", "aac", "-b:a", "192k", str(track_m4a)],
            check=True,
            capture_output=True,
            timeout=90,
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
