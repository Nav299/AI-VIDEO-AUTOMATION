"""Tests verifying NEXUS Cinema anthropomorphic animal canon and strict isolation from the other 4 channels."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from agents.cinema_story_engine import CinemaShotValidator, generate_cinema_episode
from agents.dialogue_screenplay_engine import build_dialogue_screenplay
from agents.quality_factual_gates import evaluate_channel_quality_gates
from backend.config import load_settings
from backend.main import create_app
from engines.character_consistency import get_channel_visual_bible


class TestNexusCinemaAnimalCanon(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.storage_dir = Path(self.tmp_dir.name) / "storage"
        self.db_path = Path(self.tmp_dir.name) / "test_nc_animal.db"
        self._old_storage = os.environ.get("NEXUS_STORAGE_DIR")
        self._old_db = os.environ.get("NEXUS_DATABASE_URL")
        os.environ["NEXUS_STORAGE_DIR"] = str(self.storage_dir)
        os.environ["NEXUS_DATABASE_URL"] = f"sqlite:///{self.db_path.as_posix()}"
        self.app = create_app(load_settings())
        self.client_cm = TestClient(self.app)
        self.client = self.client_cm.__enter__()

    def tearDown(self) -> None:
        self.client_cm.__exit__(None, None, None)
        self.app.state.db_manager.dispose()
        if self._old_storage is None:
            os.environ.pop("NEXUS_STORAGE_DIR", None)
        else:
            os.environ["NEXUS_STORAGE_DIR"] = self._old_storage
        if self._old_db is None:
            os.environ.pop("NEXUS_DATABASE_URL", None)
        else:
            os.environ["NEXUS_DATABASE_URL"] = self._old_db
        self.tmp_dir.cleanup()

    def test_nexus_cinema_uses_anthropomorphic_animals_and_isolates_other_channels(self) -> None:
        from agents.channel_series_engine import DEFAULT_FIVE_CHANNELS

        bp_by_slug = {b["slug"]: b for b in DEFAULT_FIVE_CHANNELS}
        chans = {c["slug"]: c for c in self.client.get("/api/channels").json()["channels"]}
        self.assertEqual(chans["nexus_cinema"]["visual_style_default"], "anthropomorphic_animals")
        # Channel isolation: preserve exact visual styles of all 4 other channels
        for other in ("knowledgestream_ai", "origins_uncovered", "wildheart_stories", "beyond_reality"):
            self.assertEqual(chans[other]["visual_style_default"], bp_by_slug[other]["visual_style_default"])
        self.assertEqual(chans["origins_uncovered"]["visual_style_default"], "historical_reconstruction")

        bible = get_channel_visual_bible("nexus_cinema")
        self.assertEqual(bible.get("required_species_rule"), "anthropomorphic_animals_only")
        self.assertIn("human actor", bible["negative_additions"].lower())

        series_resp = self.client.get(f"/api/channels/{chans['nexus_cinema']['id']}/series").json()
        sr0 = series_resp["series"][0]
        chars = sr0.get("characters") or sr0.get("character_registry") or []
        species = {str(c.get("species", "")).lower() for c in chars}
        self.assertFalse(any(s == "human" for s in species))
        joined = " ".join(species)
        for req in ("lion", "tig", "wolf", "fox", "rabbit", "dog", "cat", "bear", "macaque"):
            self.assertIn(req, joined)

    def test_quality_gate_blocks_human_actors_only_for_nexus_cinema(self) -> None:
        human_sp = {
            "target_duration_seconds": 45,
            "disclosure": "Fictional drama.",
            "characters": [{"id": "kabir", "name": "Kabir Sen", "species": "human"}],
            "dialogue_lines": [
                {"speaker": "Kabir", "voice_id": "hero_male", "emotion": "calm", "text": f"Unique human line {i} at station?"}
                for i in range(9)
            ],
            "scenes": [{"scene_number": i, "visual_action": f"action {i}", "keyframe_prompt": "human man in shirt"} for i in range(1, 10)],
        }
        g_nc = evaluate_channel_quality_gates(
            channel_slug="nexus_cinema",
            made_for_kids=False,
            screenplay=human_sp,
            models_used=["Lightricks/LTX-Video-0.9.5"],
            voice_ids_used=["hero_male"],
            actual_duration_seconds=50.0,
        )
        self.assertFalse(g_nc["overall_passed"])
        self.assertTrue(any("NEXUS_CINEMA_HUMAN_CHARACTER_BLOCKED" in b for b in g_nc["blockers"]))

        # Verify Origins Uncovered is NOT blocked by the NEXUS Cinema animal gate
        g_orig = evaluate_channel_quality_gates(
            channel_slug="origins_uncovered",
            made_for_kids=False,
            screenplay=human_sp,
            models_used=["Lightricks/LTX-Video-0.9.5"],
            voice_ids_used=["host_male"],
            actual_duration_seconds=50.0,
            sources_provided=["PNAS 2024 Archaeological Report"],
        )
        self.assertTrue(g_orig["overall_passed"], g_orig["blockers"])

    def test_cinema_story_engine_and_dialogue_screenplay_generate_animal_casts(self) -> None:
        plan = generate_cinema_episode(load_settings(), 1, {})
        self.assertEqual(CinemaShotValidator.validate_shot_plan(plan.shots)["defects"], [])
        self.assertNotIn("indian male", json_dump := " ".join(s.visual_prompt.lower() for s in plan.shots))
        self.assertNotIn("human skin", json_dump)
        self.assertIn("macaque", json_dump)

        sp = build_dialogue_screenplay(
            channel_slug="nexus_cinema",
            channel_name="NEXUS Cinema",
            visual_style="anthropomorphic_animals",
            episode_title="Roof Chase Over Lantern Alley",
            premise="Fox Tara and tigress Zoya leap across rooftops.",
            characters=None,
            locations=["Lantern Market"],
            target_duration_seconds=45,
            use_live_llm=False,
        )
        self.assertEqual(sp["visual_style"], "anthropomorphic_animals")
        g = evaluate_channel_quality_gates(
            channel_slug="nexus_cinema",
            made_for_kids=False,
            screenplay=sp,
            models_used=["Lightricks/LTX-Video-0.9.5"],
            voice_ids_used=["hero_male", "hero_female"],
            actual_duration_seconds=48.0,
        )
        self.assertTrue(g["checks"]["anthropomorphic_animal_canon"]["passed"])


if __name__ == "__main__":
    unittest.main()
