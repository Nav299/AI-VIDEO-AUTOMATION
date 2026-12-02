"""Unit tests for AI content brain, multilingual story generation, and child-safety validation."""

from __future__ import annotations

import unittest
from pathlib import Path

from agents.safety_validator import ChildSafetyValidator
from agents.story_brain import StoryBrainAgent
from agents.topic_selector import AutonomousTopicSelector
from backend.config import load_settings


class TestContentBrain(unittest.TestCase):
    def setUp(self) -> None:
        self.settings = load_settings(Path("nonexistent.env"))
        self.selector = AutonomousTopicSelector()
        self.brain = StoryBrainAgent(self.settings)
        self.validator = ChildSafetyValidator()

    def test_autonomous_topic_anti_repetition(self) -> None:
        t1 = self.selector.select_topic("en", existing_titles=[])
        t2 = self.selector.select_topic("en", existing_titles=[t1.title])
        self.assertNotEqual(t1.topic_id, t2.topic_id)

    def test_multilingual_story_generation_and_safety_pass(self) -> None:
        for lang in ("en", "te", "hi"):
            topic = self.selector.select_topic(lang)  # type: ignore[arg-type]
            plan = self.brain.generate_story_plan(
                mode="autonomous",
                language=lang,  # type: ignore[arg-type]
                target_format="youtube_short",
                topic=topic,
            )
            self.assertGreaterEqual(len(plan.scenes), 3)
            self.assertGreaterEqual(len(plan.characters), 1)
            self.assertTrue(plan.made_for_kids)
            report = self.validator.validate(plan)
            self.assertTrue(report.passed, f"Expected {lang} plan to pass safety: {report.reasons}")
            self.assertTrue(report.language_script_valid)
            self.assertTrue(report.format_duration_valid)

    def test_user_prompt_mode_and_unsafe_blocking(self) -> None:
        safe_plan = self.brain.generate_story_plan(
            mode="user_prompt",
            language="en",
            target_format="instagram_reel",
            user_prompt="A cheerful little rabbit plants sunflower seeds with friends",
        )
        self.assertTrue(self.validator.validate(safe_plan).passed)

        unsafe_plan = self.brain.generate_story_plan(
            mode="user_prompt",
            language="en",
            target_format="youtube_short",
            user_prompt="A horror story with a knife and blood in the dark",
        )
        unsafe_report = self.validator.validate(unsafe_plan)
        self.assertFalse(unsafe_report.passed)
        self.assertEqual(unsafe_report.age_appropriateness, "blocked")
        self.assertTrue(len(unsafe_report.flagged_terms) >= 1)


if __name__ == "__main__":
    unittest.main()
