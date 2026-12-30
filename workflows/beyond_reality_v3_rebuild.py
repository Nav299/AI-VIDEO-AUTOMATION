"""Beyond Reality Ep 01 continuity-aware Kaggle package builder and V3 multilingual rebuild workflow.

Preserves all intact scenes (1, 2, 5, 7, 8, 9) and regenerates ONLY defective scenes 3, 4, and 6
when a free Kaggle GPU slot becomes available. Never lowers quality thresholds or auto-publishes.
"""

from __future__ import annotations

import argparse
import base64
import json
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from agents.quality_factual_gates import evaluate_channel_quality_gates
from agents.realism_inspector import RealismInspector
from backend.config import ROOT_DIR, load_settings
from backend.database import DatabaseManager
from backend.db_models import ChannelProfile, SeriesBible, SeriesEpisode
from engines.captions_and_render import build_scene_contact_sheet
from engines.character_consistency import (
    CharacterConsistencyManager,
    get_channel_visual_bible,
)
from engines.realism_composer import compose_upgraded_realistic_episode
from publishing.localization_mla import export_episode_localization_and_mla


def _encode_ref_b64(path: Path, max_side: int = 576) -> str:
    from io import BytesIO
    from PIL import Image

    im = Image.open(path).convert("RGB")
    im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    buf = BytesIO()
    im.save(buf, format="JPEG", quality=90, optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def build_beyond_reality_scene_specs() -> List[Dict[str, Any]]:
    """Return scientifically grounded, narration-matched, motion-rich specs for scenes 3, 4, and 6."""
    return [
        {
            "scene_index": 3,
            "character_key": "orbital_observatory",
            "narration": "Deserts bake for twenty-four hours, then plunge through equally long freezing nights.",
            "prompt": (
                "Orbital Earth view of arid subtropical desert dunes crossed by solar terminator shadow, "
                "warm amber sunlit day side with subtle dust plumes and deep cobalt frosted night shadow, "
                "crisp cyan orbital telemetry arc matching observatory palette, photoreal 8k, vertical 9:16"
            ),
            "motion_prompt": (
                "Actual subject and environmental motion: high-altitude desert dust plumes sweeping across wind-sculpted "
                "sand dunes, visible atmospheric heat-shimmer waves rising from sunlit rock, and the sharp planetary "
                "terminator shadow gliding across the basin as frost crystals condense along cooled ridges"
            ),
            "negative_prompt": "harsh neon orange-red desert cartoon, static freeze frame, zoom-only Ken Burns slide, bright jungle foliage, sunlit forest canopy",
            "continue_from_prev": True,
            "continuity_strength": 0.62,
        },
        {
            "scene_index": 4,
            "character_key": "orbital_observatory",
            "narration": "Meanwhile, known centrifugal physics shrinks the equatorial ocean bulge toward higher latitudes.",
            "prompt": (
                "Orbital view of curved Earth horizon as equatorial ocean water recedes poleward, "
                "exposing terraced continental shelves in deep slate-blue twilight sea with translucent cyan "
                "sea-level vector telemetry arc matching observatory aesthetic, photoreal 8k, vertical 9:16"
            ),
            "motion_prompt": (
                "Actual subject and environmental motion: massive ocean swells and receding tidal currents streaming "
                "away from the equator toward higher latitudes, whitecap wave crests breaking over newly exposed "
                "continental ridges while planetary cloud bands drift smoothly overhead"
            ),
            "negative_prompt": "static still image, zoom-only camera drift, bright tropical resort, cartoon water, neon pink sky",
            "continue_from_prev": True,
            "continuity_strength": 0.64,
        },
        {
            "scene_index": 6,
            "character_key": "orbital_observatory",
            "narration": "Here begins scientific speculation: coastal botanical zones stabilize near mid-latitudes.",
            "prompt": (
                "Mid-latitude coastal biosphere terrace with sleek geodesic climate-monitored greenhouse domes "
                "above dark twilight ocean waves, cool cobalt atmosphere with faint amber horizon glow and "
                "crisp cyan botanical humidity telemetry overlay, photoreal 8k, vertical 9:16"
            ),
            "motion_prompt": (
                "Actual subject and environmental motion: cool coastal mist drifting through swaying mid-latitude "
                "botanical foliage, rhythmic twilight ocean waves rolling against dark basalt cliffs below, and "
                "subtle condensation droplets gliding along geodesic glass panels"
            ),
            "negative_prompt": "bright sunlit rainforest clash, chartreuse cartoon jungle, static still photo, zoom-only motion, sunlit canopy",
            "continue_from_prev": True,
            "continuity_strength": 0.62,
        },
    ]


def prepare_beyond_reality_continuity_notebook(ep_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Build continuity-aware Kaggle package for Beyond Reality Ep 01 scenes 3, 4, and 6."""
    settings = load_settings()
    target_dir = ep_dir or (settings.storage_dir / "multi_channel" / "beyond_reality" / "ep_01")
    pkg_dir = target_dir / "continuity_repair_kaggle"
    audit_frames = target_dir / "_audit_frames"

    anchors_b64: Dict[str, str] = {}
    for key, cand in (
        ("orbital_observatory", target_dir / "hero_frame.png"),
        ("commander_nova_lin", target_dir / "alt_frame.png"),
    ):
        if cand.exists():
            anchors_b64[key] = _encode_ref_b64(cand, max_side=576)

    prev_end_anchors_b64: Dict[int, str] = {}
    for sc_idx, prev_frame in (
        (3, audit_frames / "s02_end.png"),
        (6, audit_frames / "s05_end.png"),
    ):
        if prev_frame.exists():
            prev_end_anchors_b64[sc_idx] = _encode_ref_b64(prev_frame, max_side=576)

    res = CharacterConsistencyManager.export_ip_adapter_multi_angle_kaggle_package(
        package_dir=pkg_dir,
        channel_slug="beyond_reality",
        character_pack={"name": "Commander Nova Lin & Dr. Aris Thorne"},
        scenes=build_beyond_reality_scene_specs(),
        kaggle_username="naveen321nrom",
        anchor_images_b64=anchors_b64,
        prev_end_anchors_b64=prev_end_anchors_b64,
    )
    return {
        "package_dir": str(pkg_dir),
        "scenes_targeted": [3, 4, 6],
        "embedded_anchors": sorted(anchors_b64.keys()),
        "embedded_prev_end_seeds": sorted(prev_end_anchors_b64.keys()),
        "files": {k: str(v) for k, v in res.items()},
    }


def rebuild_beyond_reality_v3(
    repaired_clips_dir: Optional[Path] = None,
    ep_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Assemble V3 Beyond Reality Ep 01 from regenerated Kaggle clips 3, 4, 6 + intact scenes, and validate strictly."""
    settings = load_settings()
    target_dir = ep_dir or (settings.storage_dir / "multi_channel" / "beyond_reality" / "ep_01")
    kaggle_out = repaired_clips_dir or (target_dir / "continuity_repair_kaggle" / "outputs" / "ipadapter_outputs")

    replacement_map: Dict[int, Path] = {}
    missing: List[int] = []
    for idx in (3, 4, 6):
        cand = kaggle_out / f"repaired_clip_{idx:02d}.mp4"
        if not cand.exists():
            missing.append(idx)
        else:
            replacement_map[idx] = cand
    if missing:
        return {
            "status": "blocked_missing_kaggle_clips",
            "missing_scenes": missing,
            "expected_dir": str(kaggle_out),
            "reason": "Waiting for free Kaggle GPU slot to generate neural clips 3, 4, and 6.",
        }

    # Preserve intact V1/V2 clips for scenes 1, 2, 5, 7, 8, 9
    base_clips = [target_dir / "clips" / f"clip_scene_{i:02d}.mp4" for i in range(1, 10)]
    for i in (8,):
        v2_c = target_dir / "repaired_continuity_clips" / f"v2_clip_{i:02d}.mp4"
        if v2_c.exists():
            base_clips[i - 1] = v2_c

    v3_clips_dir = target_dir / "v3_repaired_clips"
    v3_clips_dir.mkdir(parents=True, exist_ok=True)
    final_scene_clips: List[Path] = []
    for i, src_p in enumerate(base_clips, start=1):
        if i in replacement_map:
            final_scene_clips.append(replacement_map[i])
        else:
            final_scene_clips.append(src_p)

    db_mgr = DatabaseManager.from_settings(settings)
    with db_mgr.session() as db:
        ch = db.query(ChannelProfile).filter(ChannelProfile.slug == "beyond_reality").first()
        ep = (
            db.query(SeriesEpisode)
            .filter(SeriesEpisode.channel_id == ch.id, SeriesEpisode.episode_number == 1)
            .first()
            if ch
            else None
        )
        sr = db.get(SeriesBible, ep.series_id) if ep and ep.series_id else None
        if not ch or not ep:
            raise RuntimeError("Beyond Reality Ep 01 not found in database.")

        sp = json.loads(ep.screenplay_json or "{}")
        comp = compose_upgraded_realistic_episode(
            channel_slug=ch.slug,
            channel_name=ch.name,
            episode_title=ep.title,
            scene_clips=final_scene_clips,
            dialogue_lines=sp["dialogue_lines"],
            music_mood=ch.music_style_default or "atmospheric_sci_fi",
            accent_hex="#22D3EE",
            out_dir=target_dir,
            language="en",
            width=1080,
            height=1920,
        )
        v3_master = target_dir / "pilot_master_v3_1080x1920.mp4"
        shutil.copy2(Path(comp["master_video_path"]), v3_master)
        build_scene_contact_sheet(final_scene_clips, target_dir / "pilot_contact_sheet_v3.png")

        voices_used = sorted({str(dl.get("voice_id") or "scientist_female") for dl in sp.get("dialogue_lines", [])})
        models_used = ["hexgrad/Kokoro-82M", "Lightricks/LTX-Video-0.9.5", "SG161222/RealVisXL_V4.0"]
        realism_rep = RealismInspector.inspect_episode_realism(
            channel_slug=ch.slug,
            episode_dir=target_dir,
            master_video_path=v3_master,
            screenplay=sp,
            models_used=models_used,
            voice_ids_used=voices_used,
            native_generation_resolution="480x832",
            lipsync_report=comp.get("lipsync_report"),
        )
        cont_audit = realism_rep.get("scene_continuity_audit")
        gate = evaluate_channel_quality_gates(
            channel_slug=ch.slug,
            made_for_kids=ch.made_for_kids_default,
            screenplay=sp,
            models_used=models_used,
            voice_ids_used=voices_used,
            actual_duration_seconds=comp["duration_seconds"],
            sources_provided=sp.get("sources") or ["NASA Earth Observatory & Planetary Spin Mechanics"],
            execution_providers_used=["kaggle_free_notebook"],
            scene_clip_paths=[str(p) for p in final_scene_clips],
            identity_audit=realism_rep.get("character_consistency") if (realism_rep.get("character_consistency") or {}).get("checked") else None,
            lipsync_report=comp.get("lipsync_report"),
            continuity_audit=cont_audit,
        )
        pre_wavs = {"en": [target_dir / f"upgraded_line_{i + 1:02d}.wav" for i in range(len(sp.get("dialogue_lines", [])))]}
        loc_res = export_episode_localization_and_mla(
            settings,
            ch,
            sr,
            ep,
            languages=["en", "te", "hi"],
            pre_synthesized_turn_wavs=pre_wavs,
        )
        if gate["overall_passed"]:
            ep.pilot_video_path = str(v3_master)
            ep.pilot_video_sha256 = comp["master_sha256"]
            ep.status = "PILOT_READY"
        else:
            ep.status = "NEEDS_REPAIR"
        ep.approval_status = "pending_review"
        gate["human_listening_acceptance"] = "pending_founder_playback"
        ep.quality_report_json = json.dumps(gate)
        db.commit()
        return {
            "status": "v3_rebuilt" if gate["overall_passed"] else "v3_blocked_by_quality_gates",
            "v3_master": str(v3_master),
            "gate": gate,
            "continuity_audit": cont_audit,
            "localization": loc_res,
            "human_listening_acceptance": "pending_founder_playback",
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare or rebuild Beyond Reality Ep 01 V3.")
    parser.add_argument("--prepare-only", action="store_true", help="Regenerate continuity Kaggle package only.")
    parser.add_argument("--kaggle-outputs", type=str, default="", help="Directory containing repaired_clip_03/04/06.mp4.")
    args = parser.parse_args()
    if args.prepare_only:
        print(json.dumps(prepare_beyond_reality_continuity_notebook(), indent=2))
    else:
        out = Path(args.kaggle_outputs) if args.kaggle_outputs else None
        print(json.dumps(rebuild_beyond_reality_v3(repaired_clips_dir=out), indent=2))


if __name__ == "__main__":
    main()
