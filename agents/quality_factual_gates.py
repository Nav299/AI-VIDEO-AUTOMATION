"""Channel-specific quality, factual accuracy, COPPA, synthetic disclosure & licensing gates."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from agents.music_director import MusicDirectorAgent


_UNSUPPORTED_CLAIM_WORDS = {
    "guaranteed",
    "100% accuracy",
    "zero bugs forever",
    "instant millionaire",
    "miracle cure",
}

_GENERIC_TEMPLATE_PHRASES = (
    "check what just shifted here",
    "steady now. let us trace",
    "nothing stays quiet for long",
    "did you hear that signal beyond the ridge",
)


def _normalize_line(txt: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", "", txt.lower())).strip()


_SUPPORTED_ANIMAL_SPECIES = (
    "lion", "tiger", "tigress", "wolf", "fox", "rabbit", "hare", "dog", "hound",
    "cat", "panther", "leopard", "bear", "monkey", "macaque", "capuchin", "deer",
    "owl", "eagle", "squirrel", "badger", "otter", "horse", "elephant",
)

_HUMAN_ACTOR_FORBIDDEN_TERMS = (
    "species\": \"human",
    "photorealistic_humans",
    "human actor",
    "human actors",
    "human face",
    "human faces",
    "south asian man",
    "south asian woman",
    "indian male",
    "indian female",
    "natural skin tone",
    "elderly man",
)


def evaluate_channel_quality_gates(
    channel_slug: str,
    made_for_kids: bool,
    screenplay: Dict[str, Any],
    models_used: List[str],
    voice_ids_used: List[str],
    actual_duration_seconds: float,
    defect_failures: int = 0,
    sources_provided: Optional[List[str]] = None,
    max_freeze_hold_seconds: float = 0.0,
    execution_providers_used: Optional[List[str]] = None,
    track_restriction: str = "any_platform",
    track_commercial_ok: bool = True,
    scene_clip_paths: Optional[List[str]] = None,
    identity_audit: Optional[Dict[str, Any]] = None,
    lipsync_report: Optional[Dict[str, Any]] = None,
    continuity_audit: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Run holistic Section 10 quality, factual accuracy, COPPA & licensing gate checks."""
    blockers: List[str] = []
    warnings: List[str] = []
    checks: Dict[str, Any] = {}

    # 1. Strict 45.000s minimum duration & freeze-frame checks
    target_dur = int(screenplay.get("target_duration_seconds") or 45)
    min_ok = actual_duration_seconds >= 45.0 if target_dur >= 45 else actual_duration_seconds >= 25.0
    checks["duration"] = {
        "target_seconds": target_dur,
        "actual_seconds": round(actual_duration_seconds, 3),
        "max_freeze_hold_seconds": round(max_freeze_hold_seconds, 3),
        "passed": bool(min_ok and max_freeze_hold_seconds <= 0.6),
    }
    if not min_ok:
        blockers.append(f"Rendered video duration ({actual_duration_seconds:.2f}s) is below minimum threshold.")
    if max_freeze_hold_seconds > 0.6:
        blockers.append(f"Excessive freeze-frame hold detected ({max_freeze_hold_seconds:.2f}s > 0.6s).")

    # 2. Visual defects
    checks["visual_defects"] = {"failed_scenes": defect_failures, "passed": defect_failures == 0}
    if defect_failures > 0:
        blockers.append(f"{defect_failures} scene(s) failed visual defect screening.")

    # 3. Dialogue timing, originality & semantic repetition gates
    dialogue_lines = screenplay.get("dialogue_lines") or []
    scenes = screenplay.get("scenes") or []
    full_text = " ".join(str(ln.get("text", "")) for ln in dialogue_lines).lower()
    checks["dialogue_count"] = len(dialogue_lines)

    norm_lines = [_normalize_line(str(ln.get("text", ""))) for ln in dialogue_lines if str(ln.get("text", "")).strip()]
    unique_line_ratio = (len(set(norm_lines)) / len(norm_lines)) if norm_lines else 0.0
    template_hits = [p for p in _GENERIC_TEMPLATE_PHRASES if p in full_text]
    norm_visuals = [_normalize_line(str(sc.get("visual_action") or sc.get("keyframe_prompt") or "")) for sc in scenes if sc.get("visual_action") or sc.get("keyframe_prompt")]
    unique_visual_prompt_ratio = (len(set(norm_visuals)) / len(norm_visuals)) if norm_visuals else 1.0

    is_fallback_flagged = bool(
        screenplay.get("is_generic_fallback")
        or screenplay.get("generation_mode") in {"deterministic_template_fallback", "deterministic_dialogue_composer"}
        or len(template_hits) >= 2
    )
    rep_ok = (unique_line_ratio >= 0.78 or len(norm_lines) < 4) and unique_visual_prompt_ratio >= 0.75
    checks["semantic_repetition"] = {
        "total_lines": len(norm_lines),
        "unique_lines": len(set(norm_lines)),
        "unique_line_ratio": round(unique_line_ratio, 3),
        "unique_visual_prompt_ratio": round(unique_visual_prompt_ratio, 3),
        "template_phrase_hits": template_hits,
        "passed": bool(rep_ok and not template_hits),
    }
    if not rep_ok:
        blockers.append(
            f"Semantic repetition detected (unique dialogue ratio={unique_line_ratio:.2f}, unique visual prompts={unique_visual_prompt_ratio:.2f}); regenerate distinct episode script."
        )
    if template_hits:
        blockers.append(f"Generic fallback template phrases detected: {template_hits}. Replace with original script before publishing.")

    checks["originality"] = {
        "is_generic_fallback": is_fallback_flagged,
        "public_publish_allowed": not is_fallback_flagged,
        "passed": not is_fallback_flagged,
    }
    if is_fallback_flagged:
        warnings.append("Generic fallback episode blocked from public publishing under YouTube originality policy.")

    # 3b. Visual diversity check across rendered/staged scene visuals when paths exist
    visual_hashes: List[str] = []
    for cp in scene_clip_paths or []:
        p = Path(str(cp))
        png_sidecar = p.with_suffix(".png")
        sample_p = png_sidecar if png_sidecar.exists() else (p if p.exists() else None)
        if sample_p is not None:
            h = hashlib.sha256(sample_p.read_bytes()[:262144]).hexdigest()
            visual_hashes.append(h)
    visual_diversity_ratio = (len(set(visual_hashes)) / len(visual_hashes)) if visual_hashes else 1.0
    vis_ok = (len(visual_hashes) < 4) or (visual_diversity_ratio >= 0.70)
    checks["visual_diversity"] = {
        "checked_scenes": len(visual_hashes),
        "unique_visual_assets": len(set(visual_hashes)),
        "visual_diversity_ratio": round(visual_diversity_ratio, 3),
        "passed": vis_ok,
    }
    if not vis_ok:
        blockers.append(
            f"Low visual diversity ({len(set(visual_hashes))}/{len(visual_hashes)} unique visuals). Replace repeated banner/logo frames with distinct demonstrations."
        )

    # 4. Channel-specific factual / safety accuracy
    if channel_slug in {"origins_uncovered", "beyond_reality"}:
        srcs = [s for s in (sources_provided or []) if str(s).strip() and "automated verified" not in str(s).lower()]
        has_label = bool(screenplay.get("disclosure"))
        checks["factual_sourcing"] = {
            "sources_count": len(srcs),
            "min_sources_required": 1,
            "distinguishes_evidence_vs_speculation": has_label,
            "passed": len(srcs) >= 1 and has_label,
        }
        if not srcs:
            blockers.append(f"Channel '{channel_slug}' requires at least 1 concrete verifiable source citation.")
        if not has_label:
            blockers.append(f"Channel '{channel_slug}' requires explicit evidence vs dramatization/speculation labeling.")

    elif channel_slug == "knowledgestream_ai":
        bad_claims = [w for w in _UNSUPPORTED_CLAIM_WORDS if w in full_text]
        checks["product_claim_accuracy"] = {"unsupported_phrases": bad_claims, "passed": len(bad_claims) == 0}
        if bad_claims:
            blockers.append(f"Unsupported promotional claims found in KnowledgeStream script: {bad_claims}")
        srcs = [s for s in (sources_provided or []) if str(s).strip() and "automated verified" not in str(s).lower()]
        checks["factual_sourcing"] = {"sources_count": len(srcs), "passed": len(srcs) >= 1 or bool(screenplay.get("is_generic_fallback"))}
        if not srcs and not screenplay.get("is_generic_fallback"):
            warnings.append("KnowledgeStream AI episodes for public release should cite specific measured product/benchmark paths.")

    elif channel_slug == "wildheart_stories":
        fictional_ok = "not real" in str(screenplay.get("disclosure", "")).lower() or "fictional" in str(screenplay.get("disclosure", "")).lower()
        checks["animal_fictional_disclosure"] = {"passed": fictional_ok}
        if not fictional_ok:
            blockers.append("WildHeart Tales must explicitly disclose AI-generated fictional animal scenes (not real rescue footage).")

    elif channel_slug == "nexus_cinema":
        chars = screenplay.get("characters") or []
        pos_chars = [
            {k: v for k, v in (c or {}).items() if "negative" not in str(k).lower()}
            if isinstance(c, dict)
            else c
            for c in (chars if isinstance(chars, list) else [])
        ]
        pos_scenes = [
            {k: v for k, v in (sc or {}).items() if "negative" not in str(k).lower()}
            if isinstance(sc, dict)
            else sc
            for sc in (screenplay.get("scenes") or [])
        ]
        pos_payload = {
            "title": screenplay.get("title"),
            "visual_style": screenplay.get("visual_style"),
            "premise": screenplay.get("premise"),
            "characters": pos_chars,
            "scenes": pos_scenes,
            "dialogue_lines": screenplay.get("dialogue_lines"),
        }
        sp_json_low = json.dumps(pos_payload, ensure_ascii=False).lower()
        human_chars = [
            c.get("name") or c.get("id")
            for c in (chars if isinstance(chars, list) else [])
            if str((c or {}).get("species", "")).strip().lower() == "human"
        ]
        human_hits = [term for term in _HUMAN_ACTOR_FORBIDDEN_TERMS if term in sp_json_low]
        animal_species_detected = sorted({sp for sp in _SUPPORTED_ANIMAL_SPECIES if sp in sp_json_low})
        animal_ok = bool(animal_species_detected) and not human_chars and not human_hits
        checks["anthropomorphic_animal_canon"] = {
            "channel_isolated": True,
            "animal_species_detected": animal_species_detected,
            "human_characters_found": human_chars,
            "forbidden_human_terms": human_hits,
            "passed": animal_ok,
        }
        if not animal_ok:
            blockers.append(
                f"NEXUS_CINEMA_HUMAN_CHARACTER_BLOCKED: NEXUS Cinema strictly requires anthropomorphic animal actors "
                f"(human_chars={human_chars}, forbidden_terms={human_hits}, species={animal_species_detected})."
            )

    # 5. COPPA & Synthetic Media classification
    checks["coppa_and_synthetic"] = {
        "made_for_kids": bool(made_for_kids),
        "contains_synthetic_media": True,
        "child_targeted_safety": (channel_slug != "wildheart_stories" or made_for_kids is True),
    }

    # 5b. Character identity drift / face morphing / anatomy & lip-sync quality gates
    if identity_audit is not None:
        id_ok = bool(identity_audit.get("identity_consistent"))
        bad_idx = identity_audit.get("defective_scene_indices") or []
        checks["character_identity"] = {
            "scenes_checked": identity_audit.get("scenes_checked", 0),
            "defective_scene_indices": bad_idx,
            "passed": id_ok,
        }
        if not id_ok:
            blockers.append(
                f"IDENTITY_DRIFT_OR_DEFECT_BLOCKED: Unresolved identity drift, facial/hair morphing, or artifacts detected in scenes {bad_idx}."
            )

    if lipsync_report is not None:
        sync_broken = bool(lipsync_report.get("visibly_incorrect") or lipsync_report.get("failed"))
        checks["lipsync_quality"] = {
            "is_neural_lipsync": bool(lipsync_report.get("is_neural_lipsync")),
            "visibly_incorrect": sync_broken,
            "passed": not sync_broken,
        }
        if sync_broken:
            blockers.append("LIPSYNC_DEFECT_BLOCKED: Visibly incorrect or desynchronized mouth movement blocked from approval.")

    if continuity_audit is not None and continuity_audit.get("checked"):
        cont_ok = bool(continuity_audit.get("passed")) and float(continuity_audit.get("min_transition_similarity", 1.0)) >= 0.42
        bad_cont = continuity_audit.get("defective_scene_indices") or []
        checks["scene_continuity"] = {
            "clips_audited": continuity_audit.get("clips_audited", 0),
            "min_transition_similarity": continuity_audit.get("min_transition_similarity", 0.0),
            "mean_transition_similarity": continuity_audit.get("mean_transition_similarity", 0.0),
            "defective_scene_indices": bad_cont,
            "passed": cont_ok,
        }
        if not cont_ok:
            blockers.append(
                f"SCENE_CONTINUITY_DEFECT_BLOCKED: Abrupt visual discontinuity or low-motion detected in scenes {bad_cont} "
                f"(min_sim={continuity_audit.get('min_transition_similarity')}). Regenerate defective scenes cleanly."
            )

    # 6. License & execution-provider audit
    lic = MusicDirectorAgent.audit_project_licensing(
        models_used=models_used,
        voice_ids_used=voice_ids_used,
        execution_providers_used=execution_providers_used,
        track_restriction=track_restriction,
        track_commercial_ok=track_commercial_ok,
    )
    checks["licensing"] = lic
    if not lic["commercial_publish_cleared"]:
        blockers.extend(lic["blockers"])

    return {
        "overall_passed": len(blockers) == 0,
        "public_publish_cleared": len(blockers) == 0 and bool(lic.get("commercial_publish_cleared")) and not is_fallback_flagged,
        "blockers": blockers,
        "warnings": warnings,
        "checks": checks,
    }
