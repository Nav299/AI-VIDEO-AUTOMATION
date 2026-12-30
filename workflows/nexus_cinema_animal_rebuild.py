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

    scenes_payload = [
        {
            "scene_index": sc["scene_number"],
            "character_key": "chintu" if idx % 2 == 0 else "sheru",
            "narration": sc.get("narration_text") or sc.get("dialogue", ""),
            "prompt": (
                f"Anthropomorphic animal cinema frame, {sc.get('t2i_prompt') or sc.get('keyframe_prompt') or ''}; "
                "warm tungsten tea-house glow contrasting blue monsoon drizzle, expressive fur, ears and tail"
            ),
            "motion_prompt": (
                f"Natural fluid anthropomorphic animal acting: bipedal posture shifts, gentle breathing, ear and tail movement, "
                f"blinking amber eyes, species-appropriate muzzle lip articulation while speaking '{(sc.get('narration_text') or sc.get('dialogue', ''))[:60]}'"
            ),
            "negative_prompt": "human actor, human face, human skin, animal-human skin hybrid, static freeze frame, cartoon",
            "continue_from_prev": idx > 0,
            "continuity_strength": 0.62,
        }
        for idx, sc in enumerate(animal_sp["scenes"])
    ]

    pkg_files = CharacterConsistencyManager.export_ip_adapter_multi_angle_kaggle_package(
        package_dir=pkg_dir,
        channel_slug="nexus_cinema",
        character_pack={"name": "Chintu, Tara, Sheru, Raja & Amma"},
        scenes=scenes_payload,
        kaggle_username="naveen321nrom",
        anchor_images_b64=anchors_b64,
    )
    return {
        "package_dir": str(pkg_dir),
        "screenplay_path": str(ep2_animal_sp_path),
        "scenes_prepared": len(scenes_payload),
        "embedded_animal_anchors": sorted(anchors_b64.keys()),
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


if __name__ == "__main__":
    audit = audit_nexus_cinema_episodes_and_sync_db()
    pkg = prepare_ep02_animal_repair_package()
    preview = build_little_hero_animal_preview()
    print(json.dumps({"audit": audit, "ep02_repair_package": pkg, "little_hero_preview": preview}, indent=2, ensure_ascii=False))
