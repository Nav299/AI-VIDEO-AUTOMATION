"""Prepare Origins Uncovered Ep 3 selective repair (scenes 1 & 4) and build a single Founder Review Dashboard."""

from __future__ import annotations

import base64
import html
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from backend.config import ROOT_DIR, load_settings
from backend.database import DatabaseManager
from backend.db_models import ChannelProfile, SeriesBible, SeriesEpisode
from engines.character_consistency import CharacterConsistencyManager


def _encode_ref_b64(path: Path, max_side: int = 576) -> str:
    from io import BytesIO
    from PIL import Image

    im = Image.open(path).convert("RGB")
    im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    buf = BytesIO()
    im.save(buf, format="JPEG", quality=90, optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def prepare_origins_ep03_repair_package() -> Dict[str, Any]:
    """Export documentary-style Kaggle IP-Adapter + LTX repair package for Origins Ep 3 scenes 1 and 4 only."""
    settings = load_settings()
    ep3_dir = settings.storage_dir / "multi_channel" / "origins_uncovered" / "ep_03"
    pkg_dir = ep3_dir / "continuity_repair_kaggle"
    out_frames = ep3_dir / "kaggle_outputs" / "nexus_outputs"

    anchors_b64: Dict[str, str] = {}
    for key, cand in (
        ("julian_vance", out_frames / "ref_scene_01.png"),
        ("elena_morales", out_frames / "ref_scene_04.png"),
    ):
        if cand.exists():
            anchors_b64[key] = _encode_ref_b64(cand, max_side=576)

    prev_end_b64: Dict[int, str] = {}
    s3_last = out_frames / "scene_03_last.png"
    if s3_last.exists():
        prev_end_b64[4] = _encode_ref_b64(s3_last, max_side=512)

    scenes = [
        {
            "scene_index": 1,
            "character_key": "julian_vance",
            "narration": "Why did archaeologists rethink how humans discovered cooking with animal fats and plant oils?",
            "prompt": (
                "Dr. Julian Vance mid-40s historian in khaki linen field shirt with leather field satchel at sunlit "
                "ancient river-valley settlement excavation courtyard, warm golden sunlight, 35mm documentary still, 9:16"
            ),
            "motion_prompt": (
                "Smooth gentle documentary camera push-in toward Dr. Julian Vance keeping rock-solid temporal lighting, "
                "subtle eye blink and thoughtful nod beside sunlit stonework, soft atmospheric breeze, zero flicker"
            ),
            "negative_prompt": "temporal flicker, morph jump, cartoon, split screen, static freeze frame, modern hoodie",
            "continue_from_prev": False,
            "continuity_strength": 0.55,
        },
        {
            "scene_index": 4,
            "character_key": "elena_morales",
            "narration": "Comparative finds from Zohar et al. 2022 reinforce the lipids cooking timeline.",
            "prompt": (
                "Dr. Elena Morales mid-30s archaeologist with tied dark curly hair in olive canvas field vest over slate henley, "
                "over-the-shoulder documentary frame near prehistoric woodland hearth reconstruction, matched warm light, 9:16"
            ),
            "motion_prompt": (
                "Continuous smooth camera arc continuing from scene 3 color palette, Dr. Elena Morales inspecting stratigraphy chart "
                "with natural blinking and composed documentary poise, gentle ambient lighting, stable anatomy"
            ),
            "negative_prompt": "abrupt color jump, split screen, cartoon, static freeze frame, extra fingers",
            "continue_from_prev": True,
            "continuity_strength": 0.64,
        },
    ]

    pkg_files = CharacterConsistencyManager.export_ip_adapter_multi_angle_kaggle_package(
        package_dir=pkg_dir,
        channel_slug="origins_uncovered",
        character_pack={"name": "Origins Uncovered Ep 3 Documentary Cast (Julian & Elena)"},
        scenes=scenes,
        kaggle_username="naveen321nrom",
        anchor_images_b64=anchors_b64,
        prev_end_anchors_b64=prev_end_b64,
        num_frames=121,
        kernel_slug="nexus-origins-uncovered-ep03-repair",
    )
    return {
        "package_dir": str(pkg_dir),
        "scenes_targeted": [1, 4],
        "embedded_anchors": sorted(anchors_b64.keys()),
        "embedded_prev_end_seeds": sorted(prev_end_b64.keys()),
        "files": {k: str(v) for k, v in pkg_files.items()},
    }


def _rel(target: Path, base: Path) -> str:
    try:
        return os.path.relpath(target, base).replace("\\", "/")
    except ValueError:
        return target.as_uri()


def build_single_founder_review_dashboard() -> Dict[str, Any]:
    """Generate standalone HTML review dashboard linking all playable videos, EN/TE/HI audio, thumbnails, and quality reports."""
    settings = load_settings()
    dash_path = settings.storage_dir / "founder_review_dashboard.html"
    base_dir = dash_path.parent
    mc_dir = settings.storage_dir / "multi_channel"

    items: List[Dict[str, Any]] = []

    def _collect_item(
        channel: str,
        title: str,
        badge: str,
        video_p: Path,
        loc_dir: Path,
        thumb_paths: List[Path],
        report_paths: List[Path],
        notes: str,
    ) -> None:
        audio_tracks = {}
        srt_tracks = {}
        meta_tracks = {}
        for lg in ("en", "te", "hi"):
            ap = loc_dir / lg / f"audio_track_{lg}_48k.m4a"
            sp = loc_dir / lg / "captions_speaker.srt"
            mp = loc_dir / lg / f"metadata_{lg}.json"
            if ap.exists():
                audio_tracks[lg] = _rel(ap, base_dir)
            if sp.exists():
                srt_tracks[lg] = _rel(sp, base_dir)
            if mp.exists():
                meta_tracks[lg] = json.loads(mp.read_text(encoding="utf-8"))
        reports: Dict[str, Any] = {}
        for rp in report_paths:
            if rp.exists():
                try:
                    reports[rp.name] = json.loads(rp.read_text(encoding="utf-8"))
                except Exception:
                    reports[rp.name] = {"path": str(rp)}
        items.append({
            "channel": channel,
            "title": title,
            "badge": badge,
            "video": _rel(video_p, base_dir) if video_p.exists() else None,
            "video_exists": video_p.exists(),
            "video_bytes": video_p.stat().st_size if video_p.exists() else 0,
            "audio": audio_tracks,
            "srts": srt_tracks,
            "metadata": meta_tracks,
            "thumbs": [_rel(tp, base_dir) for tp in thumb_paths if tp.exists()],
            "reports": reports,
            "notes": notes,
        })

    # 1. NEXUS Cinema Ep 2 Neural Animal Production (Dec 31 Priority)
    ep2_dir = mc_dir / "nexus_cinema" / "ep_02"
    ep2_neural = ep2_dir / "animal_neural_production"
    _collect_item(
        channel="NEXUS Cinema (`nexus_cinema`) — Ep 02 (Neural LTX Animal Master)",
        title="Two Umbrellas at Bhola Cafe (12-Scene Neural Animal Master)",
        badge="HOLD (pending_review) / Auto checks PASSED, awaiting founder visual + audio approval",
        video_p=ep2_neural / "pilot_master_1080x1920.mp4",
        loc_dir=ep2_dir / "localization",
        thumb_paths=[
            ep2_neural / "thumbnails" / "thumb_A_cinematic_clean.png",
            ep2_neural / "thumbnails" / "thumb_B_high_contrast_hook.png",
            ep2_neural / "neural_contact_sheet.png",
        ],
        report_paths=[
            ep2_neural / "production_summary.json",
            ep2_neural / "publish_preparation.json",
        ],
        notes="Generated from 12 Kaggle LTX-Video-0.9.5 + IP-Adapter animal clips (61.1s, 11/11 transitions continuous, min_sim 0.498). Note: no MuseTalk/LatentSync animal lip-sync pass run yet.",
    )

    # 2. NEXUS Cinema Ep 1 Neural Animal Production (Scenes 1-9 incl. repaired 4, 5, 9)
    ep1_dir = mc_dir / "nexus_cinema" / "ep_01"
    ep1_neural = ep1_dir / "animal_neural_production"
    _collect_item(
        channel="NEXUS Cinema (`nexus_cinema`) — Ep 01 (Neural LTX Animal Master)",
        title="A Son's Promise (The Little Hero Ep 01 — 9-Scene Neural Master)",
        badge="NEEDS_REVIEW / Scenes [4, 5] held honestly by continuity gate (min_sim 0.344)",
        video_p=ep1_neural / "pilot_master_1080x1920.mp4",
        loc_dir=ep1_dir / "localization",
        thumb_paths=[
            ep1_neural / "thumbnails" / "thumb_A_cinematic_clean.png",
            ep1_neural / "thumbnails" / "thumb_B_high_contrast_hook.png",
            ep1_neural / "neural_contact_sheet.png",
        ],
        report_paths=[
            ep1_neural / "production_summary.json",
            ep1_neural / "publish_preparation.json",
        ],
        notes="Scene 9 continuity repaired cleanly; scenes 4 & 5 transition (Sheru white-bg charref -> Raja exterior) flagged honestly at 0.344. Kept held pending repair/approval.",
    )

    # 2b. NEXUS Cinema Ep 1 Charref Preview Baseline (side-by-side reference)
    lh_dir = mc_dir / "nexus_cinema" / "little_hero_ep01_preview"
    _collect_item(
        channel="NEXUS Cinema (`nexus_cinema`) — Ep 01 Baseline Preview",
        title="A Son's Promise (Charref Baseline Preview)",
        badge="REFERENCE PREVIEW (Superseded by Neural Master above)",
        video_p=lh_dir / "THE_LITTLE_HERO_EP01_ANIMAL_PREVIEW_1080x1920.mp4",
        loc_dir=lh_dir / "localization",
        thumb_paths=[
            lh_dir / "thumbnails" / "little_hero_ep01_thumb_1280x720.jpg",
            lh_dir / "thumbnails" / "little_hero_ep01_thumb_1080x1920.jpg",
            lh_dir / "little_hero_contact_sheet.png",
        ],
        report_paths=[lh_dir / "preview_manifest.json"],
        notes="Baseline charref animatic preview preserved for founder side-by-side comparison against the neural LTX-Video master.",
    )

    # 3. Origins Uncovered Ep 3
    orig3 = mc_dir / "origins_uncovered" / "ep_03"
    _collect_item(
        channel="Origins Uncovered (`origins_uncovered`) — Ep 03",
        title="How Humans Discovered Cooking With Animal Fats and Plant Oils",
        badge="NEEDS_REVIEW / Scenes [1, 4] selective documentary repair prepared",
        video_p=orig3 / "pilot_master_1080x1920.mp4",
        loc_dir=orig3 / "localization",
        thumb_paths=[
            orig3 / "thumbnails" / "thumb_A_cinematic_clean.png",
            orig3 / "pilot_contact_sheet.png",
        ],
        report_paths=[orig3 / "realism_report.json", orig3 / "publish_preparation.json"],
        notes="Documentary style preserved (overall_realism_score 8.12). Selective Kaggle repair package prepared for scenes [1, 4].",
    )

    # 4. Beyond Reality Ep 1 V3
    br1 = mc_dir / "beyond_reality" / "ep_01"
    v3_cand = br1 / "beyond_reality_ep01_v3_1080x1920.mp4"
    _collect_item(
        channel="Beyond Reality Studio (`beyond_reality`) — Ep 01",
        title="Beyond Reality Ep 01 (V3 Recovery Prepared)",
        badge="NEEDS_REVIEW / Scenes [3, 4, 6] V3 LTX tuple-fix package prepared",
        video_p=v3_cand if v3_cand.exists() else (br1 / "pilot_master_1080x1920.mp4"),
        loc_dir=br1 / "localization",
        thumb_paths=[
            br1 / "thumbnails" / "thumb_A_cinematic_clean.png",
            br1 / "pilot_contact_sheet.png",
        ],
        report_paths=[br1 / "realism_report.json", br1 / "publish_preparation.json"],
        notes="Regenerated continuity_repair_kaggle with fixed LTX encode_prompt tuple unpacking; ready to push once Kaggle GPU slot frees.",
    )

    # 5 & 6: WildHeart & KnowledgeStream latest existing episodes if present
    for slug, label in [("wildheart_stories", "WildHeart Tales"), ("knowledgestream_ai", "KnowledgeStream AI")]:
        cand_ep = mc_dir / slug / "ep_01"
        if cand_ep.exists():
            _collect_item(
                channel=f"{label} (`{slug}`) — Ep 01",
                title=f"{label} Ep 01",
                badge="Preserved (Auto-publish disabled)",
                video_p=cand_ep / "pilot_master_1080x1920.mp4",
                loc_dir=cand_ep / "localization",
                thumb_paths=[cand_ep / "thumbnails" / "thumb_A_cinematic_clean.png", cand_ep / "pilot_contact_sheet.png"],
                report_paths=[cand_ep / "realism_report.json", cand_ep / "publish_preparation.json"],
                notes="Existing creative direction & timetable preserved unchanged.",
            )

    cards_html = []
    for idx, it in enumerate(items, 1):
        vid_html = (
            f'<video controls preload="metadata" style="width:100%;max-height:420px;background:#000;border-radius:8px">'
            f'<source src="{html.escape(it["video"])}" type="video/mp4"></video>'
            if it["video_exists"]
            else '<div class="empty">Neural MP4 awaiting Kaggle GPU completion / local composition.</div>'
        )
        aud_html = "".join(
            f'<div class="aud-row"><strong>{lg.upper()}</strong> '
            f'<audio controls preload="none" src="{html.escape(src)}"></audio>'
            + (f' <a href="{html.escape(it["srts"][lg])}" target="_blank">SRT</a>' if lg in it["srts"] else "")
            + "</div>"
            for lg, src in it["audio"].items()
        ) or '<div class="empty">No localized audio bundles exported in this folder yet.</div>'
        thumbs_html = "".join(
            f'<a href="{html.escape(tp)}" target="_blank"><img src="{html.escape(tp)}" alt="thumb" style="max-height:140px;border-radius:6px;border:1px solid #334155"></a>'
            for tp in it["thumbs"]
        )
        meta_snippet = ""
        if "en" in it["metadata"]:
            m = it["metadata"]["en"]
            tags = ", ".join((m.get("tags") or [])[:8])
            meta_snippet = f"<p class='meta'><strong>EN Title:</strong> {html.escape(str(m.get('title', '')))}<br><strong>Tags:</strong> {html.escape(tags)}</p>"
        rep_summary = html.dumps if hasattr(html, "dumps") else json.dumps(
            {k: (v.get("quality_gate") or {"overall_realism_score": v.get("overall_realism_score"), "honest_status": v.get("honest_status"), "overall_passed": v.get("overall_passed"), "blockers": v.get("blockers")})
             for k, v in it["reports"].items()},
            indent=2,
        )
        cards_html.append(
            f"""
            <section class="card">
              <div class="head">
                <div>
                  <div class="chan">{html.escape(it['channel'])}</div>
                  <h2>{idx}. {html.escape(it['title'])}</h2>
                </div>
                <span class="badge">{html.escape(it['badge'])}</span>
              </div>
              <p class="notes">{html.escape(it['notes'])}</p>
              <div class="grid">
                <div>{vid_html}</div>
                <div>
                  <h3>Multilingual Audio &amp; Captions (EN / TE / HI)</h3>
                  {aud_html}
                  {meta_snippet}
                </div>
              </div>
              <div class="thumbs">{thumbs_html}</div>
              <details><summary>Quality &amp; Gate Report JSON</summary><pre>{html.escape(rep_summary)}</pre></details>
            </section>
            """
        )

    doc = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>NEXUS AI Studio — Founder Production Review Dashboard</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; background: #0b1120; color: #e2e8f0; margin: 0; padding: 24px; }}
    h1 {{ margin-top: 0; color: #f8fafc; }}
    .banner {{ background: #1e293b; border-left: 4px solid #f59e0b; padding: 12px 16px; border-radius: 8px; margin-bottom: 20px; }}
    .card {{ background: #111827; border: 1px solid #1f2937; border-radius: 12px; padding: 18px; margin-bottom: 20px; }}
    .head {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap; }}
    .chan {{ font-size: 12px; text-transform: uppercase; letter-spacing: .06em; color: #38bdf8; }}
    h2 {{ margin: 4px 0 8px; font-size: 18px; }}
    .badge {{ background: #78350f; color: #fde68a; padding: 4px 10px; border-radius: 999px; font-size: 12px; }}
    .notes {{ color: #94a3b8; font-size: 13px; margin: 0 0 12px; }}
    .grid {{ display: grid; grid-template-columns: minmax(260px, 360px) 1fr; gap: 16px; }}
    .aud-row {{ display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }}
    .thumbs {{ display: flex; gap: 10px; flex-wrap: wrap; margin-top: 12px; }}
    .meta {{ font-size: 12px; color: #cbd5e1; }}
    .empty {{ padding: 16px; background: #1e293b; border-radius: 8px; color: #94a3b8; font-size: 13px; }}
    details {{ margin-top: 12px; }}
    pre {{ background: #020617; padding: 12px; border-radius: 8px; overflow-x: auto; font-size: 12px; color: #a5f3fc; }}
  </style>
</head>
<body>
  <h1>NEXUS AI Studio — Single Founder Review Dashboard</h1>
  <div class="banner">
    <strong>Auto-Publish Status:</strong> DISABLED (<code>NEXUS_AUTO_PUBLISH_ENABLED=false</code>, <code>require_human_approval=true</code>) ·
    <strong>Generated:</strong> {datetime.now(timezone.utc).isoformat()} ·
    <strong>Policy:</strong> Defective or queued episodes remain held until quality gates and founder review pass.
  </div>
  {"".join(cards_html)}
</body>
</html>"""
    dash_path.write_text(doc, encoding="utf-8")
    return {
        "dashboard_path": str(dash_path),
        "items_count": len(items),
        "playable_videos": sum(1 for i in items if i["video_exists"]),
    }


if __name__ == "__main__":
    ep3 = prepare_origins_ep03_repair_package()
    dash = build_single_founder_review_dashboard()
    print(json.dumps({"origins_ep03_repair_package": ep3, "founder_review_dashboard": dash}, indent=2))
