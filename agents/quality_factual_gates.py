"""Channel-specific quality, factual accuracy, COPPA, synthetic disclosure & licensing gates."""

from __future__ import annotations

import json
from typing import Any, Dict, List

from agents.music_director import MusicDirectorAgent


_UNSUPPORTED_CLAIM_WORDS = {
    "guaranteed",
    "100% accuracy",
    "zero bugs forever",
    "instant millionaire",
    "miracle cure",
}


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

    # 3. Dialogue timing & text sanity
    dialogue_lines = screenplay.get("dialogue_lines") or []
    full_text = " ".join(str(ln.get("text", "")) for ln in dialogue_lines).lower()
    checks["dialogue_count"] = len(dialogue_lines)

    # 4. Channel-specific factual / safety accuracy
    if channel_slug in {"origins_uncovered", "beyond_reality"}:
        srcs = [s for s in (sources_provided or []) if str(s).strip()]
        has_label = bool(screenplay.get("disclosure"))
        checks["factual_sourcing"] = {
            "sources_count": len(srcs),
            "distinguishes_evidence_vs_speculation": has_label,
            "passed": len(srcs) >= 1 and has_label,
        }
        if not srcs:
            blockers.append(f"Channel '{channel_slug}' requires at least 1 verifiable reference source citation.")
        if not has_label:
            blockers.append(f"Channel '{channel_slug}' requires explicit evidence vs dramatization/speculation labeling.")

    elif channel_slug == "knowledgestream_ai":
        bad_claims = [w for w in _UNSUPPORTED_CLAIM_WORDS if w in full_text]
        checks["product_claim_accuracy"] = {"unsupported_phrases": bad_claims, "passed": len(bad_claims) == 0}
        if bad_claims:
            blockers.append(f"Unsupported promotional claims found in KnowledgeStream script: {bad_claims}")

    elif channel_slug == "wildheart_stories":
        fictional_ok = "not real" in str(screenplay.get("disclosure", "")).lower() or "fictional" in str(screenplay.get("disclosure", "")).lower()
        checks["animal_fictional_disclosure"] = {"passed": fictional_ok}
        if not fictional_ok:
            blockers.append("WildHeart Stories must explicitly disclose AI-generated fictional animal scenes (not real rescue footage).")

    # 5. COPPA & Synthetic Media classification
    checks["coppa_and_synthetic"] = {
        "made_for_kids": bool(made_for_kids),
        "contains_synthetic_media": True,
        "child_targeted_safety": (channel_slug != "wildheart_stories" or made_for_kids is True),
    }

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
        "blockers": blockers,
        "warnings": warnings,
        "checks": checks,
    }
