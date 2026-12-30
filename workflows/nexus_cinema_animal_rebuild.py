"""NEXUS Cinema anthropomorphic animal audit, Ep 2 selective/full animal repair prep, and Episode 1 founder preview."""

from __future__ import annotations

import base64
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from agents.channel_series_engine import MultiChannelSeriesManager
from agents.dialogue_screenplay_engine import build_dialogue_screenplay
from agents.quality_factual_gates import evaluate_channel_quality_gates
from agents.realism_inspector import RealismInspector
from backend.config import ROOT_DIR, load_settings
from backend.database import DatabaseManager
from backend.db_models import ChannelProfile, SeriesBible, SeriesEpisode
from engines.captions_and_render import _fmt_srt_time, build_scene_contact_sheet
from engines.character_consistency import CharacterConsistencyManager
from publishing.localization_mla import export_episode_localization_and_mla
from workflows.animal_production_orchestrator import (
    assemble_clean_episode,
    build_zero_gpu_audio_bed,
    create_clean_thumbnail,
)
from engines.multi_voice_audio import MultiSpeakerAudioEngine


ANIMAL_CHARREF_ROOT = ROOT_DIR / "NEXUS_ANIMAL_CHANNEL" / "character_packs" / "nexus_cinema"


def _encode_ref_b64(path: Path, max_side: int = 576) -> str:
    from io import BytesIO
    from PIL import Image

    im = Image.open(path).convert("RGB")
    im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    buf = BytesIO()
    im.save(buf, format="JPEG", quality=90, optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def audit_nexus_cinema_episodes_and_sync_db() -> Dict[str, Any]:
    """Sync canonical animal bible to DB (nexus_cinema ONLY) and audit all existing & upcoming episodes."""
    settings = load_settings()
    dbm = DatabaseManager(settings.database_url)
    cse = MultiChannelSeriesManager()

    with dbm.SessionLocal() as db:
        sync_res = cse.sync_canonical_character_bibles_and_outlines(db)
        ch = db.query(ChannelProfile).filter(ChannelProfile.slug == "nexus_cinema").first()
        sb = db.query(SeriesBible).filter(SeriesBible.channel_id == ch.id).first() if ch else None
        eps = (
            db.query(SeriesEpisode)
            .filter(SeriesEpisode.channel_id == ch.id)
            .order_by(SeriesEpisode.episode_number)
            .all()
            if ch
            else []
        )
        ep2 = next((e for e in eps if int(e.episode_number) == 2), None)
        ep2_audit: Dict[str, Any] = {}
        if ep2 is not None:
            sp2 = json.loads(ep2.screenplay_json or "{}")
            ep2_dir = settings.storage_dir / "multi_channel" / "nexus_cinema" / "ep_02"
            clips2 = sorted((ep2_dir / "kaggle_outputs" / "nexus_outputs").glob("*.mp4"))
            human_scene_indices = [
                int(sc.get("scene_number") or idx)
                for idx, sc in enumerate(sp2.get("scenes") or [], start=1)
                if "photorealistic 35mm cinema still, natural skin tone" in json.dumps(sc).lower()
                or not any(sp in json.dumps(sc).lower() for sp in ("monkey", "macaque", "fox", "lion", "tiger", "wolf", "dog", "bear", "rabbit", "cat"))
            ]
            gate2 = evaluate_channel_quality_gates(
                channel_slug="nexus_cinema",
                made_for_kids=False,
                screenplay=sp2,
                models_used=["Lightricks/LTX-Video-0.9.5", "SG161222/RealVisXL_V4.0"],
                voice_ids_used=["hero_male", "hero_female"],
                actual_duration_seconds=60.672,
                scene_clip_paths=[str(c) for c in clips2],
            )
            ep2.status = "NEEDS_REVIEW"
            ep2.quality_report_json = json.dumps({
                **gate2,
                "human_actor_scenes_flagged": human_scene_indices,
                "recommended_repair": "Replace scenes 1-12 with anthropomorphic animal scenes using RealVisXL+IP-Adapter+LTX/Wan2.2 once GPU quota resets.",
            })
            db.commit()
            ep2_audit = {
                "episode_number": 2,
                "status": ep2.status,
                "clips_on_disk": len(clips2),
                "human_actor_scenes_flagged": human_scene_indices,
                "gate_passed": gate2["overall_passed"],
                "blockers": gate2["blockers"],
            }

        audit_summary = {
            "channel_slug": ch.slug if ch else None,
            "visual_style_default": ch.visual_style_default if ch else None,
            "sync_result": sync_res,
            "total_episodes": len(eps),
            "series_title": sb.title if sb else None,
            "ep2_audit": ep2_audit,
            "upcoming_outline_sample": [
                {"episode_number": e.episode_number, "title": e.title, "status": e.status}
                for e in eps
                if e.status == "OUTLINE_ONLY"
            ][:6],
        }
    return audit_summary


def prepare_ep02_animal_repair_package() -> Dict[str, Any]:
    """Prepare RealVisXL+IP-Adapter+LTX continuity package for NEXUS Cinema Ep 2 anthropomorphic repair."""
    settings = load_settings()
    ep2_dir = settings.storage_dir / "multi_channel" / "nexus_cinema" / "ep_02"
    pkg_dir = ep2_dir / "animal_repair_kaggle"
    pkg_dir.mkdir(parents=True, exist_ok=True)

    anchors_b64: Dict[str, str] = {}
    for cid, fname in (
        ("chintu", "front.png"),
        ("raja", "front.png"),
        ("amma", "front.png"),
        ("sheru", "front.png"),
    ):
        cand = ANIMAL_CHARREF_ROOT / cid / fname
        if cand.exists():
            anchors_b64[cid] = _encode_ref_b64(cand, max_side=576)

    dbm = DatabaseManager(settings.database_url)
    with dbm.SessionLocal() as db:
        ch = db.query(ChannelProfile).filter(ChannelProfile.slug == "nexus_cinema").first()
        sr = db.query(SeriesBible).filter(SeriesBible.channel_id == ch.id).first()
        chars = json.loads(sr.character_registry_json or "[]")
        locs = json.loads(sr.locations_json or "[]")

    animal_sp = build_dialogue_screenplay(
        channel_slug="nexus_cinema",
        channel_name="NEXUS Cinema",
        visual_style="anthropomorphic_animals",
        episode_title="Two Umbrellas at Bhola Cafe",
        premise="Macaque Chintu and crimson fox Tara take rain shelter under Chef Bhola bear's tea house awning while Raja rivals them over a missing guild umbrella key.",
        characters=chars[:5],
        locations=locs,
        target_duration_seconds=60,
        language="en",
        use_live_llm=False,
        episode_number=2,
    )
    ep2_animal_sp_path = ep2_dir / "ep02_animal_screenplay.json"
    ep2_animal_sp_path.write_text(json.dumps(animal_sp, indent=2, ensure_ascii=False), encoding="utf-8")

    _char_short = {
        "chintu": "young slim upright brown macaque monkey Chintu, chocolate fur, cream muzzle, faded slate-blue rolled shirt with suspenders over khaki trousers",
        "amma": "warm-brown adult female macaque mother Amma, grey-flecked cream muzzle, hair bun, fully covered in high-neck green saree blouse and draped green mustard-bordered cotton saree",
        "raja": "sleek dark-grey adult macaque Raja, groomed fur, indigo velvet waistcoat over silk cravat and slate trousers",
        "sheru": "sturdy upright golden-fawn dog Sheru, slightly tilted left floppy ear, dark nose, cream buttoned shirt with heavy brown leather belt",
    }
    scenes_payload = []
    prev_ck = None
    for idx, sc in enumerate(animal_sp["scenes"]):
        raw_spk = str((sc.get("active_speakers") or ["chintu"])[0]).lower()
        ck = raw_spk if raw_spk in _char_short else ("raja" if "raja" in str(sc.get("narration_text", "")).lower() else ("amma" if idx % 3 == 1 else "chintu"))
        loc_short = str(sc.get("environment_anchor") or "Bhola Bear Lantern Cafe in evening monsoon mist")[:55]
        shot_t = str(sc.get("shot_type") or "medium_3q")
        act_short = str(sc.get("action_type") or "conversing and reacting earnestly")[:55]
        line_short = str(sc.get("narration_text") or sc.get("dialogue") or "")[:65]
        scenes_payload.append({
            "scene_index": sc["scene_number"],
            "character_key": ck,
            "narration": sc.get("narration_text") or sc.get("dialogue", ""),
            "prompt": (
                f"{_char_short[ck]}, {shot_t} at {loc_short}, {act_short}, "
                "walking upright in tailored clothing, detailed fur, ears, eyes, warm amber lantern light, anthropomorphic animal cinema, 9:16"
            ),
            "motion_prompt": (
                f"{_char_short[ck].split(',')[0]} walking naturally and leaning in with expressive body and hand gestures, "
                f"blinking eyes, subtle ear and tail movement, emotional facial acting and species-appropriate muzzle lip sync while saying '{line_short}', "
                "smooth cinematic dolly tracking, gentle monsoon rain and warm swaying lantern reflections"
            ),
            "negative_prompt": "human actor, human face, human skin, animal-human skin hybrid, bare torso, shirtless, static freeze frame, cartoon, anime",
            "continue_from_prev": idx > 0 and ck == prev_ck,
            "continuity_strength": 0.56,
        })
        prev_ck = ck

    pkg_files = CharacterConsistencyManager.export_ip_adapter_multi_angle_kaggle_package(
        package_dir=pkg_dir,
        channel_slug="nexus_cinema",
        character_pack={"name": "Chintu, Tara, Sheru, Raja & Amma"},
        scenes=scenes_payload,
        kaggle_username="naveen321nrom",
        anchor_images_b64=anchors_b64,
        num_frames=97,
    )
    return {
        "package_dir": str(pkg_dir),
        "screenplay_path": str(ep2_animal_sp_path),
        "scenes_prepared": len(scenes_payload),
        "embedded_animal_anchors": sorted(anchors_b64.keys()),
        "files": {k: str(v) for k, v in pkg_files.items()},
    }


def prepare_ep01_animal_repair_package() -> Dict[str, Any]:
    """Build genuine neural LTX-Video + IP-Adapter Kaggle package for Ep 1 (fixing scenes 4, 5, 9 and replacing animatic preview)."""
    settings = load_settings()
    ep1_dir = settings.storage_dir / "multi_channel" / "nexus_cinema" / "ep_01"
    pkg_dir = ep1_dir / "animal_repair_kaggle"
    pkg_dir.mkdir(parents=True, exist_ok=True)

    anchors_b64: Dict[str, str] = {}
    for cid, fname in [
        ("chintu", "three_quarter.png"),
        ("amma", "front.png"),
        ("raja", "three_quarter.png"),
        ("sheru", "three_quarter.png"),
    ]:
        cand = ANIMAL_CHARREF_ROOT / cid / fname
        if cand.exists():
            anchors_b64[cid] = _encode_ref_b64(cand, max_side=576)

    prev_end_b64: Dict[int, str] = {}
    for sc_idx, cid, fname in [
        (4, "sheru", "three_quarter.png"),
        (5, "raja", "full_body.png"),
        (9, "chintu", "side_profile.png"),
    ]:
        cand = ANIMAL_CHARREF_ROOT / cid / fname
        if cand.exists():
            prev_end_b64[sc_idx] = _encode_ref_b64(cand, max_side=512)

    ep1_shots = [
        (1, "amma", "Warm mother macaque Amma fully covered in high-neck green cotton saree blouse and mustard-bordered saree gently handing woven fruit basket to Chintu in sunlit courtyard, medium close-up, warm golden light, 9:16",
         "Amma nodding lovingly, paws handing basket steadily, blinking gentle eyes, warm mouth lip sync while speaking, soft golden dust motes and subtle dolly push-in"),
        (2, "chintu", "Young brown macaque Chintu in slate-blue rolled shirt with suspenders over khaki trousers striding briskly down sunlit cobblestone market road carrying fruit basket, full body tracking shot, 9:16",
         "Chintu walking upright briskly through market crowd, free paw swinging naturally, monkey tail swaying, ears perked, expressive talking muzzle lip sync, smooth lateral camera tracking"),
        (3, "chintu", "Young brown macaque Chintu turning cautiously beside wooden bazaar archway as golden dog Sheru watches ahead, three-quarter medium shot, warm sunlight and cool shadow contrast, 9:16",
         "Chintu glancing toward awning, shifting posture attentively, ears twitching, blinking amber eyes, Sheru speaking attentively with muzzle articulation, smooth gimbal arc"),
        (4, "sheru", "Loyal golden-fawn dog Sheru in cream buttoned shirt with brown belt stepping smoothly beside Chintu in sunlit stone alley, matching warm daylight palette, medium tracking shot, 9:16",
         "Sheru striding forward with confident chest posture, bushy tail wagging rhythmically, paws gesturing encouragingly, eyes blinking naturally and talking muzzle lip sync, continuous steadicam follow"),
        (5, "raja", "Sleek dark-grey macaque Raja in indigo velvet waistcoat and silk cravat blocking stone market gate smugly beside sunlit awning, matching warm bazaar light, medium full shot, 9:16",
         "Raja stepping forward defiantly with chin raised and paw pointing near silk waistcoat cuff, amber eyes narrowing, smooth talking muzzle lip sync and slow intimidating dolly push-in"),
        (6, "raja", "Sleek dark-grey macaque Raja in indigo velvet waistcoat smirking close at cobblestones market gate, close-up three-quarter portrait, crisp fur detail, warm rim light, 9:16",
         "Raja tilting head sharply, eyebrow furrowing, hand adjusting silk cravat, fluid canine-like smirk to talking muzzle lip sync, shallow depth rack focus"),
        (7, "chintu", "Young brown macaque Chintu kneeling inside soft amber interior shadow gathering fallen mangoes back into woven basket, tearful determined eyes, medium close-up, 9:16",
         "Chintu reaching with both paws carefully picking fruit, chest breathing softly after sigh, blinking determined amber eyes, subtle tail droop and sincere muzzle speech, gentle push-in"),
        (8, "amma", "Warm mother macaque Amma fully covered in high-neck green saree blouse and mustard-bordered saree sitting close beside Chintu in softly lit courtyard cupping his paw gently, close-up portrait, 9:16",
         "Amma leaning softly forward, gentle reassuring smile, blinking dark eyes, maternal hand motion, tender emotional lip articulation and soft warm ambient light"),
        (9, "chintu", "Young brown macaque Chintu at dusk blue hour courtyard lantern step holding sealed cream envelope thoughtfully, side three-quarter portrait, warm glowing lantern key light on fur, 9:16",
         "Chintu turning head slowly toward glowing lantern envelope, paws holding paper crease steady, wide intrigued amber eyes blinking, tail rising slightly, speaking intently with slow dusk camera pull-back"),
    ]
    scenes_payload = [
        {
            "scene_index": idx,
            "character_key": ck,
            "narration": mp,
            "prompt": pr,
            "motion_prompt": mp,
            "negative_prompt": "human actor, human face, human skin, animal-human skin hybrid, static freeze frame, cartoon, anime",
            "continue_from_prev": idx > 1,
            "continuity_strength": 0.58,
        }
        for idx, ck, pr, mp in ep1_shots
    ]
    pkg_files = CharacterConsistencyManager.export_ip_adapter_multi_angle_kaggle_package(
        package_dir=pkg_dir,
        channel_slug="nexus_cinema",
        character_pack={"name": "The Little Hero Ep 01 Animal Cast"},
        scenes=scenes_payload,
        kaggle_username="naveen321nrom",
        anchor_images_b64=anchors_b64,
        prev_end_anchors_b64=prev_end_b64,
        num_frames=121,
        kernel_slug="nexus-nexus-cinema-ep01-animal",
    )
    return {
        "package_dir": str(pkg_dir),
        "scenes_prepared": len(scenes_payload),
        "continuity_seeded_scenes": sorted(prev_end_b64.keys()),
        "files": {k: str(v) for k, v in pkg_files.items()},
    }


def _animate_real_charref_segment(
    src_png: Path,
    out_mp4: Path,
    duration_s: float,
    pan_dx: float = 0.03,
    zoom_rate: float = 0.04,
    grade: str = "warm_daylight",
    overwrite: bool = False,
) -> Path:
    """Create high-resolution panning camera preview directly from real Kaggle-rendered animal charref PNG."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    if (not overwrite) and out_mp4.exists() and out_mp4.stat().st_size > 10000:
        return out_mp4
    fps = 24
    frames = max(24, int(round(duration_s * fps)))
    max_zoom = 1.0 + abs(zoom_rate)
    vf = (
        f"scale=1200:2134:force_original_aspect_ratio=increase,"
        f"crop=1200:2134,"
        f"zoompan=z='1.0+({max_zoom - 1.0:.4f})*on/{frames}':"
        f"x='(iw-iw/zoom)/2+({pan_dx:.4f}*iw)*sin(on/{frames}*3.1416)':"
        f"y='(ih-ih/zoom)/2':"
        f"d={frames}:s=1080x1920:fps={fps},"
        f"eq=contrast=1.05:saturation=1.06,format=yuv420p"
    )
    if grade == "dusk_cool":
        vf = vf.replace("eq=contrast=1.05:saturation=1.06", "eq=contrast=1.06:saturation=0.95,colorbalance=bs=0.05:rs=-0.03")
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(src_png),
            "-vf", vf,
            "-t", f"{duration_s:.3f}",
            "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
            str(out_mp4),
        ],
        check=True, capture_output=True, timeout=90,
    )
    return out_mp4


def build_little_hero_animal_preview() -> Dict[str, Any]:
    """Assemble founder-reviewable NEXUS Cinema animal Ep 01 video sample from real Kaggle charrefs + EN/TE/HI voices."""
    settings = load_settings()
    out_dir = settings.storage_dir / "multi_channel" / "nexus_cinema" / "little_hero_ep01_preview"
    clips_dir = out_dir / "clips"
    audio_dir = out_dir / "audio"
    thumb_dir = out_dir / "thumbnails"
    out_dir.mkdir(parents=True, exist_ok=True)
    clips_dir.mkdir(parents=True, exist_ok=True)
    audio_dir.mkdir(parents=True, exist_ok=True)

    # Real Kaggle-rendered character pack PNGs (NEXUS_ANIMAL_CHANNEL/character_packs/nexus_cinema)
    shots_spec = [
        {"idx": 1, "title": "Amma Gives Fruit Basket", "char": "amma", "view": "front.png", "dur": 5.5, "pan": 0.02, "zoom": 0.05, "grade": "warm_daylight",
         "speaker": "Amma", "voice_id": "elder_wise", "emotion": "warm", "text": "Take this woven basket, Chintu. Keep your promise safe until home.", "sfx": "footsteps"},
        {"idx": 2, "title": "Chintu Walks Market Road", "char": "chintu", "view": "full_body.png", "dur": 5.5, "pan": -0.02, "zoom": 0.05, "grade": "warm_daylight",
         "speaker": "Chintu", "voice_id": "hero_male", "emotion": "determined", "text": "Step by steady step, I'll deliver every fruit before noon!", "sfx": "footsteps"},
        {"idx": 3, "title": "Chintu Checks Courtyard Path", "char": "chintu", "view": "three_quarter.png", "dur": 5.0, "pan": 0.02, "zoom": 0.04, "grade": "warm_daylight",
         "speaker": "Sheru", "voice_id": "host_male", "emotion": "excited", "text": "Watch your basket near the gate, Chintu—Raja is watching from the awning!", "sfx": "cup_clink"},
        {"idx": 4, "title": "Sheru Keeps Alert", "char": "sheru", "view": "three_quarter.png", "dur": 5.0, "pan": -0.02, "zoom": 0.05, "grade": "warm_daylight",
         "speaker": "Sheru", "voice_id": "host_male", "emotion": "tense", "text": "Stay steady, my friend—golden paws and loyal friends walk right behind you.", "sfx": "footsteps"},
        {"idx": 5, "title": "Raja's Arrogant Challenge", "char": "raja", "view": "full_body.png", "dur": 5.5, "pan": 0.025, "zoom": 0.04, "grade": "warm_daylight",
         "speaker": "Raja", "voice_id": "companion_bright", "emotion": "tense", "text": "Out of the lane, beggar kid—look at that faded blue shirt blocking velvet!", "sfx": "door_latch"},
        {"idx": 6, "title": "Raja Smirks at Market Gate", "char": "raja", "view": "facial.png", "dur": 5.0, "pan": -0.02, "zoom": 0.05, "grade": "warm_daylight",
         "speaker": "Raja", "voice_id": "companion_bright", "emotion": "concerned", "text": "Gold cuffs don't share cobblestones with torn sleeves—move aside!", "sfx": "cup_clink"},
        {"idx": 7, "title": "Chintu Picks Up Fallen Fruit", "char": "chintu", "view": "facial.png", "dur": 5.5, "pan": 0.015, "zoom": 0.05, "grade": "interior_soft",
         "speaker": "Chintu", "voice_id": "hero_male", "emotion": "vulnerable_tense", "text": "[sigh] Torn sleeve or not, every single fruit still goes back to Amma.", "sfx": "paper_turn"},
        {"idx": 8, "title": "Amma's Gentle Encouragement", "char": "amma", "view": "facial.png", "dur": 5.5, "pan": -0.015, "zoom": 0.04, "grade": "interior_soft",
         "speaker": "Amma", "voice_id": "elder_wise", "emotion": "empathetic_soft", "text": "Courage shines deeper than fine cloth, Chintu. Promise me you stay brave.", "sfx": "room_tone"},
        {"idx": 9, "title": "Chintu's Resolve at Dusk", "char": "chintu", "view": "side_profile.png", "dur": 5.5, "pan": 0.02, "zoom": 0.05, "grade": "dusk_cool",
         "speaker": "Chintu", "voice_id": "hero_male", "emotion": "determined", "text": "I promise, Amma! Wait—who left this sealed envelope by our lantern step?", "sfx": "sparkle"},
    ]

    clip_specs = []
    dialogue_lines = []
    cues = []
    dialogue_wavs: Dict[int, Path] = {}
    voice_eng = MultiSpeakerAudioEngine()
    t_cur = 0.0
    visual_paths: List[Path] = []
    scenes_meta: List[Dict[str, Any]] = []

    for i, s in enumerate(shots_spec):
        src_png = ANIMAL_CHARREF_ROOT / s["char"] / s["view"]
        if not src_png.exists():
            raise FileNotFoundError(f"Missing real animal charref asset: {src_png}")
        seg_mp4 = clips_dir / f"clip_animal_{s['idx']:02d}.mp4"
        _animate_real_charref_segment(src_png, seg_mp4, s["dur"], pan_dx=s["pan"], zoom_rate=s["zoom"], grade=s["grade"])
        clip_specs.append((seg_mp4, s["dur"]))
        visual_paths.append(seg_mp4)

        w_p = audio_dir / f"line_{s['idx']:02d}.wav"
        voice_eng.synthesize_line(s["text"], s["voice_id"], s["emotion"], max(2.2, s["dur"] - 0.6), w_p, language="en")
        dialogue_wavs[i] = w_p

        start_s = round(t_cur + 0.18, 3)
        end_s = round(t_cur + s["dur"] - 0.25, 3)
        cues.append({"index": i, "start_s": start_s, "end_s": end_s, "speaker": s["speaker"], "text": s["text"]})
        dialogue_lines.append({
            "scene_number": s["idx"],
            "speaker": s["speaker"],
            "voice_id": s["voice_id"],
            "emotion": s["emotion"],
            "text": s["text"],
            "transition_out": "soft_dissolve" if s["idx"] < len(shots_spec) else "fade_out",
            "sfx_cue": s["sfx"],
        })
        scenes_meta.append({
            "scene_number": s["idx"],
            "title": s["title"],
            "primary_character_id": s["char"],
            "species": "anthropomorphic macaque" if s["char"] in {"chintu", "amma", "raja"} else "anthropomorphic dog",
            "visual_prompt": f"Anthropomorphic animal {s['char']} ({s['title']}) from real Kaggle charref {src_png.name}",
            "keyframe_prompt": f"Anthropomorphic {s['char']} wearing tailored clothing, natural fur & animal facial anatomy preserved",
            "visual_action": f"Smooth upright camera tracking & fur expression motion for {s['title']}",
            "dialogue": s["text"],
            "duration_seconds": s["dur"],
        })
        t_cur += s["dur"]

    total_dur = round(t_cur, 3)
    mix_wav = build_zero_gpu_audio_bed(cues, total_dur, audio_dir, dialogue_wavs=dialogue_wavs)
    master_mp4 = out_dir / "THE_LITTLE_HERO_EP01_ANIMAL_PREVIEW_1080x1920.mp4"
    assemble_clean_episode(
        clip_specs,
        mix_wav,
        master_mp4,
        width=1080,
        height=1920,
        fps=24,
        cinematic_grade=True,
        shot_grades=[s["grade"] for s in shots_spec],
    )

    srt_en = out_dir / "little_hero_ep01_en.srt"
    srt_lines = []
    for sub_i, c in enumerate(cues, start=1):
        srt_lines.append(f"{sub_i}\n{_fmt_srt_time(c['start_s'])} --> {_fmt_srt_time(c['end_s'])}\n{c['speaker']}: {c['text']}\n")
    srt_en.write_text("\n".join(srt_lines), encoding="utf-8")
    sheet_p = out_dir / "little_hero_contact_sheet.png"
    build_scene_contact_sheet(visual_paths, sheet_p)
    thumbs = create_clean_thumbnail(
        ANIMAL_CHARREF_ROOT / "chintu" / "front.png",
        "A SON'S PROMISE",
        thumb_dir / "little_hero_ep01_thumb_1280x720.jpg",
        thumb_dir / "little_hero_ep01_thumb_1080x1920.jpg",
    )

    sp_payload = {
        "title": "A Son's Promise (The Little Hero Ep 01)",
        "visual_style": "anthropomorphic_animals",
        "disclosure": "Original AI-generated anthropomorphic animal cinema — fictional animal characters & voices.",
        "target_duration_seconds": 45,
        "characters": [
            {"id": "chintu", "name": "Chintu", "species": "anthropomorphic macaque monkey", "appearance": "young brown macaque with cream muzzle and bright amber eyes", "clothing": "faded slate-blue shirt and khaki trousers", "voice_id": "hero_male"},
            {"id": "amma", "name": "Amma", "species": "anthropomorphic macaque monkey", "appearance": "adult female macaque with grey-flecked muzzle", "clothing": "green sari with mustard border", "voice_id": "elder_wise"},
            {"id": "raja", "name": "Raja", "species": "anthropomorphic macaque monkey", "appearance": "sleek dark-grey adult macaque", "clothing": "indigo velvet waistcoat and silk scarf", "voice_id": "companion_bright"},
            {"id": "sheru", "name": "Sheru", "species": "anthropomorphic golden-fawn dog", "appearance": "sturdy golden-fawn dog with floppy ears", "clothing": "cream cotton shirt and brown belt", "voice_id": "host_male"},
        ],
        "scenes": scenes_meta,
        "dialogue_lines": dialogue_lines,
        "cliffhanger": "Chintu finds a sealed cream envelope at Dusk outside Amma's door.",
    }
    from dataclasses import replace as dc_replace
    from types import SimpleNamespace

    ep_mock = SimpleNamespace(
        id="little_hero_ep01_preview",
        episode_number=1,
        title=sp_payload["title"],
        summary="Chintu the young macaque protects Amma's basket from Raja's mockery and finds a sealed dusk envelope.",
        target_duration_seconds=int(round(total_dur)),
        pilot_video_path=str(master_mp4),
        screenplay_json=json.dumps(sp_payload),
    )
    ch_mock = SimpleNamespace(
        slug="nexus_cinema",
        name="NEXUS Cinema",
        visual_style_default="anthropomorphic_animals",
        default_language="en",
        music_style_default="emotional_strings_piano",
    )
    sr_mock = SimpleNamespace(
        character_registry_json=json.dumps(sp_payload["characters"]),
        locations_json=json.dumps(["Lantern Market stone road", "Amma courtyard"]),
    )
    mla_settings = dc_replace(settings, storage_dir=out_dir / "_mla_stage")
    mla = export_episode_localization_and_mla(
        settings=mla_settings,
        channel=ch_mock,
        series=sr_mock,
        episode=ep_mock,
        languages=["en", "te", "hi"],
    )
    src_loc_dir = mla_settings.storage_dir / "multi_channel" / "nexus_cinema" / "ep_01" / "localization"
    preview_loc_dir = out_dir / "localization"
    if src_loc_dir.exists() and not preview_loc_dir.exists():
        import shutil
        shutil.copytree(src_loc_dir, preview_loc_dir)
    continuity_audit = CharacterConsistencyManager.audit_scene_continuity_sequence(visual_paths, channel_slug="nexus_cinema")
    gate = evaluate_channel_quality_gates(
        channel_slug="nexus_cinema",
        made_for_kids=False,
        screenplay=sp_payload,
        models_used=["SG161222/RealVisXL_V4.0", "h94/IP-Adapter (ip-adapter-plus_sdxl_vit-h)", "hexgrad/Kokoro-82M"],
        voice_ids_used=["hero_male", "elder_wise", "companion_bright", "host_male"],
        actual_duration_seconds=total_dur,
        execution_providers_used=["procedural_local_ffmpeg"],
        scene_clip_paths=[str(v) for v in visual_paths],
        continuity_audit=continuity_audit,
    )
    master_sha = hashlib.sha256(master_mp4.read_bytes()).hexdigest()
    manifest = {
        "channel_slug": "nexus_cinema",
        "episode": 1,
        "title": sp_payload["title"],
        "execution_mode": "real_charref_animatic_preview_pending_neural_i2v",
        "honest_status": "Awaiting Kaggle GPU quota reset (2027-01-02T00:00:00Z) or HF_TOKEN for full neural I2V motion + animal lip-sync.",
        "duration_seconds": total_dur,
        "master_mp4": str(master_mp4),
        "master_sha256": master_sha,
        "master_bytes": master_mp4.stat().st_size,
        "contact_sheet": str(sheet_p),
        "srt_en": str(srt_en),
        "thumbnails": thumbs,
        "localization_languages": sorted(mla.get("bundles", {}).keys()),
        "continuity_audit": continuity_audit,
        "quality_gate": gate,
        "auto_publish_enabled": False,
        "founder_approval_status": "pending_review",
    }
    (out_dir / "preview_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def compose_nexus_cinema_episode_from_kaggle(episode_number: int, outputs_dir: Path) -> Dict[str, Any]:
    """Compose a full NEXUS Cinema episode MP4 + EN/TE/HI audio/captions + thumbnails + strict QA audit from real Kaggle GPU clips."""
    from engines.realism_composer import compose_upgraded_realistic_episode

    settings = load_settings()
    ep_dir = settings.storage_dir / "multi_channel" / "nexus_cinema" / f"ep_{episode_number:02d}"
    neural_dir = ep_dir / "animal_neural_production"
    neural_dir.mkdir(parents=True, exist_ok=True)

    search_roots = [outputs_dir / "ipadapter_outputs", outputs_dir]
    clips: List[Path] = []
    for root in search_roots:
        if root.exists():
            found = sorted(root.glob("repaired_clip_*.mp4")) or sorted(root.glob("clip_*.mp4"))
            if found:
                clips = found
                break
    if not clips:
        raise FileNotFoundError(f"No Kaggle MP4 clips found under {outputs_dir}")

    dbm = DatabaseManager(settings.database_url)
    with dbm.SessionLocal() as db:
        ch = db.query(ChannelProfile).filter(ChannelProfile.slug == "nexus_cinema").first()
        sr = db.query(SeriesBible).filter(SeriesBible.channel_id == ch.id).first()
        ep = db.query(SeriesEpisode).filter(SeriesEpisode.series_id == sr.id, SeriesEpisode.episode_number == episode_number).first()
        if episode_number == 2 and (ep_dir / "ep02_animal_screenplay.json").exists():
            sp = json.loads((ep_dir / "ep02_animal_screenplay.json").read_text(encoding="utf-8"))
        elif episode_number == 1 and (settings.storage_dir / "multi_channel" / "nexus_cinema" / "little_hero_ep01_preview" / "preview_manifest.json").exists():
            sp = {
                "channel_slug": "nexus_cinema",
                "channel_name": "NEXUS Cinema",
                "visual_style": "anthropomorphic_animals",
                "episode_number": 1,
                "episode_title": "A Son's Promise (The Little Hero Ep 01)",
                "characters": [
                    {"id": "chintu", "name": "Chintu", "species": "anthropomorphic macaque monkey", "appearance": "young slim upright brown macaque monkey", "clothing": "faded slate-blue rolled-sleeve cotton shirt with suspenders and khaki trousers", "voice_id": "hero_male"},
                    {"id": "amma", "name": "Amma", "species": "anthropomorphic macaque monkey", "appearance": "adult female macaque with grey-flecked muzzle", "clothing": "green sari with mustard border", "voice_id": "elder_wise"},
                    {"id": "raja", "name": "Raja", "species": "anthropomorphic macaque monkey", "appearance": "sleek dark-grey adult macaque", "clothing": "indigo velvet waistcoat and silk scarf", "voice_id": "raja"},
                    {"id": "sheru", "name": "Sheru", "species": "anthropomorphic golden-fawn dog", "appearance": "sturdy golden-fawn dog with floppy ears", "clothing": "cream cotton shirt and brown belt", "voice_id": "host_male"},
                ],
                "dialogue_lines": [
                    {"scene_number": 1, "speaker": "Amma", "voice_id": "amma", "emotion": "warm", "text": "Take this woven basket, Chintu. Keep your promise safe until home.", "sfx_cue": "footsteps"},
                    {"scene_number": 2, "speaker": "Chintu", "voice_id": "chintu", "emotion": "determined", "text": "Step by steady step, I'll deliver every fruit before noon!", "sfx_cue": "footsteps"},
                    {"scene_number": 3, "speaker": "Sheru", "voice_id": "sheru", "emotion": "excited", "text": "Watch your basket near the gate, Chintu—Raja is watching from the awning!", "sfx_cue": "cup_clink"},
                    {"scene_number": 4, "speaker": "Sheru", "voice_id": "sheru", "emotion": "tense", "text": "Stay steady, my friend—golden paws and loyal friends walk right behind you.", "sfx_cue": "footsteps"},
                    {"scene_number": 5, "speaker": "Raja", "voice_id": "raja", "emotion": "tense", "text": "Out of the lane, kid—look at that faded blue shirt blocking velvet!", "sfx_cue": "door_latch"},
                    {"scene_number": 6, "speaker": "Raja", "voice_id": "raja", "emotion": "concerned", "text": "Gold cuffs don't share cobblestones with torn sleeves—move aside!", "sfx_cue": "cup_clink"},
                    {"scene_number": 7, "speaker": "Chintu", "voice_id": "chintu", "emotion": "vulnerable_tense", "text": "Torn sleeve or not, every single fruit still goes back to Amma.", "sfx_cue": "paper_turn"},
                    {"scene_number": 8, "speaker": "Amma", "voice_id": "amma", "emotion": "empathetic_soft", "text": "Courage shines deeper than fine cloth, Chintu. Promise me you stay brave.", "sfx_cue": "room_tone"},
                    {"scene_number": 9, "speaker": "Chintu", "voice_id": "chintu", "emotion": "determined", "text": "I promise, Amma! Wait—who left this sealed envelope by our lantern step?", "sfx_cue": "sparkle"},
                ],
                "scenes": [
                    {
                        "scene_number": s["scene_index"],
                        "t2i_prompt": s["prompt"],
                        "visual_action": s["motion_prompt"],
                        "narration_text": s["narration"],
                    }
                    for s in json.loads((ep_dir / "animal_repair_kaggle" / "ip_adapter_spec.json").read_text(encoding="utf-8")).get("scenes", [])
                ],
            }
        else:
            sp = json.loads(ep.screenplay_json or "{}")

        dl_lines = sp.get("dialogue_lines", [])[:len(clips)]
        clips_use = clips[:len(dl_lines)]
        ep_title = sp.get("episode_title") or ep.title
        comp = compose_upgraded_realistic_episode(
            channel_slug="nexus_cinema",
            channel_name="NEXUS Cinema",
            episode_title=ep_title,
            scene_clips=clips_use,
            dialogue_lines=dl_lines,
            music_mood=ch.music_style_default or "emotional_strings_piano",
            accent_hex="#F59E0B",
            out_dir=neural_dir,
            language="en",
            width=1080,
            height=1920,
        )
        master_path = Path(comp["master_video_path"])
        build_scene_contact_sheet(clips_use[:9], neural_dir / "neural_contact_sheet.png")
        voices_used = sorted({str(d.get("voice_id") or "hero_male") for d in dl_lines})
        models_used = ["SG161222/RealVisXL_V4.0", "h94/IP-Adapter (ip-adapter-plus_sdxl_vit-h)", "Lightricks/LTX-Video-0.9.5", "hexgrad/Kokoro-82M"]
        realism = RealismInspector.inspect_episode_realism(
            channel_slug="nexus_cinema",
            episode_dir=neural_dir,
            master_video_path=master_path,
            screenplay=sp,
            models_used=models_used,
            voice_ids_used=voices_used,
            native_generation_resolution="480x832",
            lipsync_report=comp.get("lipsync_report"),
        )
        cc_detail = realism.get("character_consistency") or {}
        gate = evaluate_channel_quality_gates(
            channel_slug="nexus_cinema",
            made_for_kids=False,
            screenplay=sp,
            models_used=models_used,
            voice_ids_used=voices_used,
            actual_duration_seconds=comp["duration_seconds"],
            execution_providers_used=["kaggle_free_t4x2"],
            scene_clip_paths=[str(c) for c in clips_use],
            identity_audit=cc_detail if cc_detail.get("checked") else None,
            lipsync_report=comp.get("lipsync_report"),
            continuity_audit=realism.get("scene_continuity_audit"),
        )
        ep.screenplay_json = json.dumps(sp)
        ep.pilot_video_path = str(master_path)
        ep.pilot_video_sha256 = comp["master_sha256"]
        ep.thumbnail_paths_json = json.dumps(comp["thumbnails"]["alternatives"])
        ep.quality_report_json = json.dumps(gate)
        ep.status = "PILOT_READY" if gate.get("overall_passed") else "NEEDS_REVIEW"
        ep.approval_status = "pending_review"
        db.commit()
        from scheduler.daemon import MultiChannelProductionScheduler

        pre_wavs = {"en": [neural_dir / f"upgraded_line_{i + 1:02d}.wav" for i in range(len(dl_lines))]}
        prep = MultiChannelProductionScheduler(settings)._prepare_publishing_bundle(
            db, ch, sr, ep, neural_dir, gate, pre_synthesized_turn_wavs=pre_wavs
        )
    out_summary = {
        "channel_slug": "nexus_cinema",
        "episode_number": episode_number,
        "title": ep_title,
        "master_mp4": str(master_path),
        "master_sha256": comp["master_sha256"],
        "duration_seconds": comp["duration_seconds"],
        "clips_used": len(clips_use),
        "thumbnails": comp.get("thumbnails"),
        "realism_overall_score": realism.get("overall_realism_score"),
        "continuity_audit": realism.get("scene_continuity_audit"),
        "quality_gate": gate,
        "publishing_preparation": prep,
        "auto_publish_enabled": False,
        "approval_status": "pending_review",
    }
    (neural_dir / "production_summary.json").write_text(json.dumps(out_summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return out_summary


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="NEXUS Cinema anthropomorphic animal rebuild and Kaggle composer")
    parser.add_argument("--compose-ep2", action="store_true", help="Compose Ep 2 from Kaggle outputs")
    parser.add_argument("--compose-ep1", action="store_true", help="Compose Ep 1 from Kaggle outputs")
    args = parser.parse_args()
    settings = load_settings()
    if args.compose_ep2 or args.compose_ep1:
        res: Dict[str, Any] = {}
        if args.compose_ep2:
            res["ep02_neural"] = compose_nexus_cinema_episode_from_kaggle(
                2, settings.storage_dir / "multi_channel" / "nexus_cinema" / "ep_02" / "kaggle_outputs_animal"
            )
        if args.compose_ep1:
            res["ep01_neural"] = compose_nexus_cinema_episode_from_kaggle(
                1, settings.storage_dir / "multi_channel" / "nexus_cinema" / "ep_01" / "kaggle_outputs_animal"
            )
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        audit = audit_nexus_cinema_episodes_and_sync_db()
        pkg2 = prepare_ep02_animal_repair_package()
        pkg1 = prepare_ep01_animal_repair_package()
        print(json.dumps({"audit": audit, "ep02_repair_package": pkg2, "ep01_repair_package": pkg1}, indent=2, ensure_ascii=False))
