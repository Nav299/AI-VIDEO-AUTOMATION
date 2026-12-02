"""Child-appropriateness and structural validation for generated stories."""

from __future__ import annotations

import re
from typing import List, Set

from agents.schemas import SafetyValidationReport, StoryPlan


_BANNED_TERMS: Set[str] = {
    "blood",
    "murder",
    "kill",
    "weapon",
    "gun",
    "knife",
    "horror",
    "ghost",
    "demon",
    "alcohol",
    "drug",
    "gambling",
    "suicide",
    "hate",
    "curse",
    "violence",
    "scary",
    "bloody",
    "death",
    "dead",
    "खून",
    "हत्या",
    "हथियार",
    "शराब",
    "रक्तं",
    "చంపడం",
    "ఆయుధం",
}


class ChildSafetyValidator:
    """Validates story content, script integrity, and format duration constraints."""

    def validate(self, plan: StoryPlan) -> SafetyValidationReport:
        combined_parts: List[str] = [
            plan.title,
            plan.logline,
            plan.moral_lesson,
        ]
        for scene in plan.scenes:
            combined_parts.append(scene.title)
            combined_parts.append(scene.narration_text)
            combined_parts.append(scene.visual_prompt)
            for line in scene.dialogue_lines:
                combined_parts.append(line.text)

        full_text = " ".join(combined_parts)
        lowered = full_text.lower()
        tokens = set(re.findall(r"[\w\u0900-\u097F\u0C00-\u0C7F]+", lowered))
        flagged = sorted(term for term in _BANNED_TERMS if term in tokens or term in lowered)

        reasons: List[str] = []
        if flagged:
            reasons.append(f"Blocked unsafe terms for children: {', '.join(flagged)}")

        moral_ok = len(plan.moral_lesson.strip()) >= 8
        if not moral_ok:
            reasons.append("Moral lesson is missing or too brief.")

        script_valid = self._check_language_script(plan.language, full_text)
        if not script_valid:
            reasons.append(f"Expected script characters for language '{plan.language}' were not detected.")

        format_duration_valid = self._check_format_duration(plan)
        if not format_duration_valid:
            reasons.append(
                f"Total duration {plan.total_duration_seconds}s is outside target bounds for {plan.target_format}."
            )

        passed = not flagged and moral_ok and script_valid and format_duration_valid
        risk_score = min(1.0, len(flagged) * 0.45 + (0.0 if moral_ok else 0.2) + (0.0 if format_duration_valid else 0.15))

        return SafetyValidationReport(
            passed=passed,
            risk_score=round(risk_score, 3),
            flagged_terms=flagged,
            age_appropriateness="blocked" if flagged else ("safe_for_kids" if passed else "needs_review"),
            moral_check=moral_ok,
            language_script_valid=script_valid,
            format_duration_valid=format_duration_valid,
            reasons=reasons or ["Passed all child-safety, script, and duration checks."],
            checked_text_excerpt=full_text[:220],
        )

    @staticmethod
    def _check_language_script(language: str, text: str) -> bool:
        if language == "te":
            return bool(re.search(r"[\u0C00-\u0C7F]", text))
        if language == "hi":
            return bool(re.search(r"[\u0900-\u097F]", text))
        return bool(re.search(r"[A-Za-z]", text))

    @staticmethod
    def _check_format_duration(plan: StoryPlan) -> bool:
        total = plan.total_duration_seconds
        if plan.target_format in {"youtube_short", "instagram_reel", "facebook_reel"}:
            return 10.0 <= total <= 75.0
        return 60.0 <= total <= 1200.0
