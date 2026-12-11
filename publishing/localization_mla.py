"""English & Natural Telugu localization, Multi-Language Audio (MLA) track exporter & timeline sync audit."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List

from agents.dialogue_screenplay_engine import build_dialogue_screenplay
from backend.config import Settings
from backend.db_models import ChannelProfile, SeriesBible, SeriesEpisode
from engines.pro_video_editor import ProVideoEditor


_TE_PRONUNCIATION_MAP = {
    "NEXUS": "నెక్సస్",
    "AI": "ఏఐ",
    "ONNX": "ఆనిక్స్",
    "GPU": "జీపీయూ",
    "CPU": "సీపీయూ",
    "VRAM": "వీర్యామ్",
    "Wan2.2": "వాన్ టూ పాయింట్ టూ",
    "LTX": "ఎల్‌టీఎక్స్",
    "FTIR": "ఎఫ్‌టీఐఆర్",
    "PNAS": "పీఎన్ఏఎస్",
    "Wonderwerk": "వండర్‌వర్క్",
    "Qesem": "కేసెమ్",
    "Gesher": "గెషెర్",
    "Kabir": "కబీర్",
    "Meera": "మీరా",
    "Tiki": "టికీ",
    "Leo": "లియో",
    "Rajan": "రాజన్",
    "Aria": "ఆర్య",
    "Dev": "దేవ్",
    "Codexa": "కొడెక్సా",
    "Virtual Teacher": "వర్చువల్ టీచర్",
    "SCERT": "ఎస్‌సీఈఆర్‌టీ",
    "Sha-256": "షా టూ ఫిఫ్టీ సిక్స్",
    "API": "ఏపీఐ",
    "OAuth": "ఓఆత్",
    "UI": "యూఐ",
    "LUFS": "లఫ్స్",
    "Ep": "భాగం",
    "Dr": "డాక్టర్",
    "Elena": "ఎలెనా",
    "Morales": "మొరేల్స్",
    "Julian": "జూలియన్",
    "Vance": "వాన్స్",
}

_TE_CHANNEL_LINES: Dict[str, List[str]] = {
    "knowledgestream_ai": [
        "స్థానిక ఆనిక్స్ స్వర నమూనాలు ఎటువంటి ఆలస్యం లేకుండా తక్షణమే పని చేస్తాయి.",
        "నెక్సస్ స్టూడియోలో ప్రతి సంభాషణ స్పష్టంగా ఉచిత హార్డ్‌వేర్‌పైనే నడుస్తుంది.",
        "క్లౌడ్ ఖర్చులు లేకుండానే అత్యంత సహజమైన తెలుగు, ఆంగ్ల స్వరాలను రూపొందించవచ్చు.",
        "ప్రతి సన్నివేశానికి సరిపడే నిశ్శబ్దం మరియు ధ్వని సమతుల్యత ఇక్కడ కనిపిస్తాయి.",
        "వర్చువల్ టీచర్, కొడెక్సా వంటి నెక్సస్ సాధనాలు పూర్తిగా స్థానికంగా పని చేస్తాయి.",
        "చిన్న గ్రాఫిక్స్ కార్డుపై కూడా శక్తివంతమైన దృశ్య నమూనాలు సులభంగా నడుస్తాయి.",
        "ప్రతి ఉపశీర్షిక వినిపించే మాటతో ఖచ్చితంగా సరిపోలుతుందని మన పరీక్షలు చూపుతున్నాయి.",
        "వ్యాపార అనుమతులు కలిగిన ఉచిత నమూనాలతో సురక్షితమైన వీడియో నిర్మాణం సాధ్యమే.",
        "రాబోయే భాగంలో మరిన్ని నెక్సస్ సాంకేతిక ఆవిష్కరణలను ప్రత్యక్షంగా పరిశీలిద్దాం.",
    ],
    "origins_uncovered": [
        "దక్షిణాఫ్రికాలోని వండర్‌వర్క్ గుహ పొరల్లో పది లక్షల ఏళ్ల నాటి తెల్లటి బూడిద ఆనవాళ్లు ఉన్నాయి.",
        "కాలిపోయిన సూక్ష్మ ఎముకల అవశేషాలు నియంత్రిత నిప్పు వాడకాన్ని శాస్త్రీయంగా నిరూపిస్తున్నాయి.",
        "చారిత్రక ఊహా చిత్రణ: తొలి మానవులు సురక్షిత గుహలో గాలి తగలకుండా నిప్పును కాపాడుకున్నారు.",
        "గెషెర్ బెనోట్ యాకోవ్ వద్ద ఏడు లక్షల తొంభై వేల ఏళ్ల నాటి కాలిన రాతి పనిముట్లు లభించాయి.",
        "ఎఫ్‌టీఐఆర్ స్పెక్ట్రోస్కోపీ నాలుగు వందల డిగ్రీల ఉష్ణోగ్రత దాటిన నిజమైన పొయ్యిలను వేరు చేస్తుంది.",
        "పొడి కట్టెలను ముందుగానే సేకరించడం మానవ ఆలోచనా శక్తిలో కీలకమైన మలుపుగా నిలిచింది.",
        "మూడు లక్షల ఏళ్ల నాటి కేసెమ్ గుహలో సమూహాలు మళ్లీ మళ్లీ వాడిన రాతి పొయ్యిలు బయటపడ్డాయి.",
        "నియంత్రిత నిప్పు వెలుతురు చలిని తట్టుకుని, రాత్రివేళల్లో రక్షణ మరియు పోషణను అందించింది.",
        "ఆ నాటి చిన్న నిప్పు రవ్వలే నేటి ఆధునిక లోహశాస్త్రానికి పునాది వేయడం విశేషం.",
    ],
    "wildheart_stories": [
        "అడవిలోని దేవదారు చెట్టు వేరు దగ్గర చిట్టి టికీ ఒక వింత శబ్దాన్ని గమనించింది.",
        "భయపడకుండా మెల్లగా అడుగులు వేస్తూ ఆ నిశ్శబ్దపు రహస్యాన్ని తెలుసుకోవాలనుకుంది.",
        "పచ్చని ఆకుల చాటున దాగి ఉన్న చిన్న ఆనవాలు టికీని ముందుకు నడిపించింది.",
        "ఒక్క క్షణం ఆగి చుట్టూ వినడంతో మిత్రుల జాగ్రత్తలు దానిలో ధైర్యాన్ని నింపాయి.",
        "సహాయం కోసం పిలవగానే మిత్రులు వెంటనే అక్కడికి చేరుకుని అండగా నిలిచారు.",
        "అందరూ కలిసి ఆలోచించడంతో కష్టమైన సమస్య కూడా సులభంగా తేలికపడింది.",
        "ఉదయపు వెలుతురులో చిట్టి ఉడుత టికీ తన ఎమరాల్డ్ ఆకుపచ్చ స్కార్ఫ్‌తో ఆనందంగా చూసింది.",
        "అందరి సహకారంతో ఆ రోజు ఎంతో మధురమైన జ్ఞాపకంగా మిగిలిపోయింది.",
        "మంచి మనసుతో కలిసి నడిస్తే ప్రతి అడుగులో విజయం లభిస్తుందని టికీ తెలుసుకుంది.",
    ],
    "nexus_cinema": [
        "వాన పడుతున్న సాయంత్రం కేఫ్ బల్లపై ఇంకా వేడిగా ఉన్న కాఫీ కప్పును కబీర్ చూశాడు.",
        "పది నిమిషాల క్రితమే వెనక్కి వచ్చానని మీరా మెల్లగా చిరునవ్వుతో సమాధానమిచ్చింది.",
        "బయట వర్షంలో ఆగి నీ పేరు చెప్పుకోవడం మర్చిపోయానని కబీర్ మనసు విప్పి చెప్పాడు.",
        "ఒక్క నిమిషపు మౌనం తర్వాత తన భయాన్ని మాత్రమే ద్వేషించానని మీరా స్పష్టం చేసింది.",
        "కబీర్ చేతిలో ఉన్న పాత నోటుపుస్తకం పేజీల్లో వారి జ్ఞాపకాలన్నీ భద్రంగా ఉన్నాయి.",
        "పన్నెండో పేజీ తెరవగానే గత ఏడాది దాచిన రెండు రైలు టికెట్లు అక్కడే కనిపించాయి.",
        "ఇన్ని నెలలు ఆ టికెట్లను కాపాడుకున్నావా అని కబీర్ ఆశ్చర్యంతో అడిగాడు.",
        "కొన్ని వాగ్దానాలు నిజం కావడానికి ఇలాంటి వర్షపు సాయంత్రమే సరైన సమయమని మీరా చెప్పింది.",
        "పుస్తకం మూలలో రాసున్న ఆ ఫోన్ నంబర్ ఎవరిదో తెలుసుకునే సరికి కథ మలుపు తిరిగింది.",
    ],
    "beyond_reality": [
        "భూమి తన చుట్టూ తాను తిరిగే వేగం నెమ్మదిగా సగానికి తగ్గితే ఏం జరుగుతుందో ఊహించండి.",
        "ప్రతి పగలు, రాత్రి ఇరవై నాలుగు గంటల బదులుగా నలభై ఎనిమిది గంటలకు విస్తరిస్తాయి.",
        "సుదీర్ఘమైన ఎండ వేడిమి వల్ల భూమధ్యరేఖ ప్రాంతాల్లో ఉష్ణోగ్రతల వ్యత్యాసం గణనీయంగా పెరుగుతుంది.",
        "కొరియోలిస్ శక్తి తగ్గడంతో మహాసముద్రాల ప్రవాహాలు మరియు గాలుల దిశలు మారిపోతాయి.",
        "దీర్ఘకాల రాత్రి వేళల్లో ధ్రువ ప్రాంతాలు మరియు ఎడారులలో తీవ్రమైన చలి పెరుగుతుంది.",
        "మొక్కలు, జంతువుల జీవ గడియారం కొత్త పగటి వెలుతురుకు అనుగుణంగా మారాల్సి వస్తుంది.",
        "భౌతిక శాస్త్ర నియమాల ప్రకారం గురుత్వాకర్షణ మారకపోయినా వాతావరణ సమతుల్యత మారుతుంది.",
        "విద్యుత్ గ్రిడ్‌లు మరియు వ్యవసాయ ప్రణాళికలు సుదీర్ఘమైన వాతావరణ చక్రాలకు సిద్ధం కావాలి.",
        "మన గ్రహ చలనంలో ఉన్న సున్నితమైన సమతుల్యత ఎంతో అద్భుతమైనదని దీనివల్ల అర్థమవుతుంది.",
    ],
}


def sanitize_telugu_tts_text(text: str) -> str:
    """Replace Latin abbreviations/names with phonetic Telugu script so IndicVoices Piper pronounces naturally."""
    out = re.sub(r"\bDr\.", "డాక్టర్", str(text or "").strip(), flags=re.IGNORECASE)
    for src, dst in _TE_PRONUNCIATION_MAP.items():
        out = re.sub(rf"\b{re.escape(src)}\b", dst, out, flags=re.IGNORECASE)
    # Strip any residual Latin words that cause eSpeak character-by-character reading
    out = re.sub(r"[A-Za-z_/-]{2,}", " ", out)
    cleaned = re.sub(r"\s+", " ", out).strip(" .:")
    return cleaned or "వ్యాఖ్యాత"


def _resolve_episode_dialogue(
    channel: ChannelProfile,
    series: SeriesBible,
    episode: SeriesEpisode,
    lang: str,
    target_total_dur: float,
) -> List[Dict[str, Any]]:
    chars = json.loads(series.character_registry_json or "[]")
    locs = json.loads(series.locations_json or "[]")
    saved_sp = json.loads(episode.screenplay_json or "{}")
    saved_lines = saved_sp.get("dialogue_lines") or []

    if lang == "en" and saved_lines and not bool(saved_sp.get("is_generic_fallback", False)):
        return [dict(x) for x in saved_lines]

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
        episode_number=episode.episode_number,
        previous_episode_summary=str(saved_sp.get("previous_episode_summary") or ""),
    )
    lines = [dict(x) for x in sp["dialogue_lines"]]

    if lang == "te":
        te_pool = _TE_CHANNEL_LINES.get(channel.slug, []) if episode.episode_number == 1 else []
        if saved_lines and len(saved_lines) == len(lines):
            # Sync speakers/emotions cleanly with the saved English screenplay scenes
            for i, item in enumerate(lines):
                item["speaker_id"] = saved_lines[i].get("speaker_id", item["speaker_id"])
                item["speaker_name"] = sanitize_telugu_tts_text(str(saved_lines[i].get("speaker_name") or item["speaker_name"]))
                item["emotion"] = saved_lines[i].get("emotion", item.get("emotion", "calm"))
        for i, item in enumerate(lines):
            if i < len(te_pool):
                item["text"] = te_pool[i]
            else:
                item["text"] = sanitize_telugu_tts_text(item["text"])
            item["voice_id"] = "telugu_narrator"
            item["is_reaction_shot"] = bool(i % 5 == 3)
            item["silence_hold_s"] = 0.45 if item["is_reaction_shot"] else 0.0

    return lines


def export_episode_localization_and_mla(
    settings: Settings,
    channel: ChannelProfile,
    series: SeriesBible,
    episode: SeriesEpisode,
    languages: List[str] | None = None,
    pre_synthesized_turn_wavs: Optional[Dict[str, List[Path]]] = None,
) -> Dict[str, Any]:
    """Generate English & natural Telugu full-duration timeline audio tracks, SFX, music & speech-locked SRT."""
    langs = [x for x in (languages or ["en", "te"]) if x in {"en", "te", "hi"}]
    out_root = settings.storage_dir / "multi_channel" / channel.slug / f"ep_{episode.episode_number:02d}" / "localization"
    out_root.mkdir(parents=True, exist_ok=True)

    editor = ProVideoEditor()
    audio_engine = editor.audio_engine

    # Measure exact master video duration so localized MLA tracks match frame-for-frame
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
        dialogue_lines = _resolve_episode_dialogue(channel, series, episode, lang, target_total_dur)

        n_scenes = max(1, len(dialogue_lines))
        per_scene_dur = round(target_total_dur / float(n_scenes), 6)
        clip_durs = [per_scene_dur] * n_scenes
        clip_durs[-1] = round(max(1.0, target_total_dur - sum(clip_durs[:-1])), 3)

        seg_wavs: List[Path] = []
        amb_wavs: List[Path] = []
        sfx_wavs: List[Path] = []
        voice_reports: List[Dict[str, Any]] = []
        speech_durations: List[float] = []
        sfx_delays_ms: List[tuple[int, Path]] = []
        cursor_s = 0.0

        pre_wavs = (pre_synthesized_turn_wavs or {}).get(lang) or []
        for idx, (dl, slot_dur) in enumerate(zip(dialogue_lines, clip_durs)):
            w_out = lang_dir / f"line_{idx + 1:02d}_{lang}.wav"
            tts_text = sanitize_telugu_tts_text(dl["text"]) if lang == "te" else str(dl["text"])
            # For reaction shots, tighten usable speech window slightly to preserve intentional silence after speech
            speech_target_window = slot_dur - (0.35 if dl.get("is_reaction_shot") else 0.0)
            if idx < len(pre_wavs) and Path(pre_wavs[idx]).exists() and Path(pre_wavs[idx]).stat().st_size > 1000:
                import shutil
                from engines.audio_engines import read_wav_duration

                shutil.copy2(pre_wavs[idx], w_out)
                sp_dur = read_wav_duration(w_out)
                vres = {"backend": "kokoro_onnx_expressive", "speech_duration_seconds": sp_dur}
            else:
                vres = audio_engine.synthesize_line(
                    text=tts_text,
                    voice_id=dl.get("voice_id") or ("telugu_narrator" if lang == "te" else "narrator_warm"),
                    emotion=dl.get("emotion", "calm"),
                    target_window_s=slot_dur,
                    output_wav=w_out,
                    language=lang,
                )
                sp_dur = float(vres.get("speech_duration_seconds") or 0.0)
            seg_wavs.append(w_out)
            # Clamp speech window to leave intentional breathing/reaction silence inside slot
            dl["speech_duration_seconds"] = round(min(sp_dur, max(0.8, speech_target_window - 0.25)), 3)
            speech_durations.append(dl["speech_duration_seconds"])

            amb_p = lang_dir / f"amb_{idx + 1:02d}_{lang}.wav"
            audio_engine.build_ambient_bed(channel.music_style_default or "uplifting_minimal_tech", slot_dur, amb_p)
            amb_wavs.append(amb_p)

            if idx % 3 == 0:
                sfx_p = lang_dir / f"sfx_{idx + 1:02d}_{lang}.wav"
                editor.sfx_engine.generate_sfx("sparkle" if idx == 0 else "chime", 0.55, sfx_p)
                sfx_wavs.append(sfx_p)
                sfx_delays_ms.append((int(round((cursor_s + 0.05) * 1000)), sfx_p))

            intentional_silence_s = round(max(0.0, slot_dur - 0.22 - dl["speech_duration_seconds"]), 3)
            voice_reports.append({
                "line": idx + 1,
                "voice_id": dl.get("voice_id"),
                "backend": vres.get("backend"),
                "speech_duration_s": dl["speech_duration_seconds"],
                "slot_duration_s": slot_dur,
                "intentional_silence_s": intentional_silence_s,
            })
            cursor_s += slot_dur

        # Build SRT/ASS captions AFTER synthesis so caption timings lock cleanly to measured spoken duration
        srt_path, ass_path = editor.build_speaker_aware_captions(
            dialogue_lines=dialogue_lines,
            clip_durations=clip_durs,
            width=1080,
            height=1920,
            output_dir=lang_dir,
            speech_durations=speech_durations,
        )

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

        track_wav = lang_dir / f"audio_track_{lang}_48k.wav"
        track_m4a = lang_dir / f"audio_track_{lang}_48k.m4a"
        mix_inputs = ["-i", str(dialogue_full), "-i", str(music_wav), "-i", str(amb_full)]
        sfx_filters: List[str] = []
        sfx_labels: List[str] = []
        for k, (delay_ms, spath) in enumerate(sfx_delays_ms):
            inp_idx = 3 + k
            mix_inputs.extend(["-i", str(spath)])
            sfx_filters.append(f"[{inp_idx}:a]adelay={delay_ms}|{delay_ms},volume=0.30[sx{k}]")
            sfx_labels.append(f"[sx{k}]")
        sfx_block = (";".join(sfx_filters) + ";") if sfx_filters else ""
        n_mix_inputs = 3 + len(sfx_labels)
        filter_complex = (
            "[1:a]volume=0.22[m];[2:a]volume=0.28[amb];"
            "[m][0:a]sidechaincompress=threshold=0.025:ratio=5:attack=15:release=220[duck];"
            + sfx_block
            + f"[0:a][duck][amb]{''.join(sfx_labels)}amix=inputs={n_mix_inputs}:duration=first:dropout_transition=0,atrim=0:{target_total_dur:.3f},loudnorm=I=-14:TP=-1.5:LRA=9[outa]"
        )
        subprocess.run(
            ["ffmpeg", "-y", *mix_inputs, "-filter_complex", filter_complex, "-map", "[outa]", "-ar", "48000", "-ac", "2", str(track_wav)],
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
        sync_audit = {
            "language": lang,
            "target_video_duration_s": round(target_total_dur, 3),
            "actual_m4a_duration_s": round(actual_m4a_dur, 3),
            "duration_delta_s": round(abs(actual_m4a_dur - target_total_dur), 3),
            "speech_locked_captions": True,
            "sfx_cues_mixed": len(sfx_delays_ms),
            "intentional_silence_total_s": round(sum(r["intentional_silence_s"] for r in voice_reports), 3),
            "line_timings": voice_reports,
        }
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
                    "sync_audit": sync_audit,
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
            "captions_ass_path": str(ass_path),
            "audio_track_wav_path": str(track_wav),
            "audio_track_m4a_path": str(track_m4a),
            "duration_s": round(actual_m4a_dur, 3),
            "voice_segments": len(voice_reports),
            "sample_voices": voice_reports[:3],
            "sync_audit": sync_audit,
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
