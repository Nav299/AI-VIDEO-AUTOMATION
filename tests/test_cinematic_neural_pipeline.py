"""Tests for Cinematic Generative AI Prompt Director, Neural Provider Checks & Free GPU Feasibility."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from agents.cinematic_prompt_director import CinematicPromptDirector
from backend.config import Settings
from backend.main import create_app


def _test_settings(storage_dir: Path) -> Settings:
    return Settings(
        app_name="NEXUS Neural Test",
        env="test",
        api_host="127.0.0.1",
        api_port=8000,
        cors_origins=["*"],
        database_url=f"sqlite:///{(storage_dir / 'db' / 'neural_test.db').as_posix()}",
        storage_dir=storage_dir,
        llm_provider="local_rule_engine",
        llm_base_url="",
        llm_model="",
        llm_api_key="",
        image_provider="procedural_2d_illustrator",
        video_provider="procedural_layered_2d_animation",
        comfyui_url="",
        tts_provider="piper_tts_onnx",
        music_provider="procedural_chime_music",
        sfx_provider="procedural_sfx",
        captions_provider="ass_subtitle_generator",
        auto_publish_enabled=False,
        require_human_approval=True,
        daily_publish_limit=2,
        default_made_for_kids=True,
        default_synthetic_media_disclosure=True,
        youtube_client_id="",
        youtube_client_secret="",
        youtube_refresh_token="",
        meta_app_id="",
        meta_app_secret="",
        meta_access_token="",
        instagram_ig_user_id="",
        facebook_page_id="",
    )


class TestCinematicNeuralPipeline(unittest.TestCase):
    def test_cinematic_prompt_director_benchmark_and_multi_scene(self) -> None:
        pkg = CinematicPromptDirector.compose_benchmark_scene(visual_style="anthropomorphic_animals")
        self.assertEqual(len(pkg.shots), 1)
        shot = pkg.shots[0]
        self.assertIn("monkey", shot.t2i_reference_prompt.lower())
        self.assertIn("lion cub", shot.t2i_reference_prompt.lower())
        self.assertIn("shirt", shot.clothing.lower())
        self.assertTrue(len(shot.negative_prompt) > 20)

        multi = CinematicPromptDirector.compose_multi_scene_story(
            visual_style="photorealistic_animals",
            premise="A stray puppy finds a lost duckling in the rain near a quiet village",
            scene_count=4,
        )
        self.assertEqual(len(multi.shots), 4)
        self.assertIn("puppy", multi.story_premise.lower())

    def test_neural_endpoints_honestly_report_blocked_without_gpu(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(_test_settings(Path(tmp)))
            try:
                client = TestClient(app)

                styles = {s["id"]: s for s in client.get("/api/styles").json()["styles"]}
                self.assertFalse(styles["anthropomorphic_animals"]["available"])
                self.assertFalse(styles["photorealistic_animals"]["available"])
                self.assertFalse(styles["photorealistic_humans"]["available"])
                self.assertFalse(styles["cinematic_3d_cartoon"]["available"])
                self.assertTrue(styles["2d_layered_animation"]["available"])

                research = client.get("/api/neural/research").json()
                self.assertFalse(research["free_gpu_and_min_cost"]["local_execution_feasible"])
                self.assertGreaterEqual(len(research["free_gpu_and_min_cost"]["minimum_cost_alternatives"]), 3)

                plan = client.post(
                    "/api/neural/benchmark-plan",
                    json={"visual_style": "anthropomorphic_animals", "scene_count": 1},
                ).json()
                self.assertEqual(plan["execution_status"], "BLOCKED")
                self.assertFalse(plan["execution_available"])
                self.assertIn("t2i_flux_schnell", plan["comfyui_workflows"])
                self.assertIn("i2v_wan2_2", plan["comfyui_workflows"])

                run_res = client.post(
                    "/api/neural/benchmark-run",
                    json={"visual_style": "anthropomorphic_animals"},
                )
                self.assertEqual(run_res.status_code, 503)
                self.assertEqual(run_res.json()["detail"]["status"], "BLOCKED")
            finally:
                app.state.db_manager.dispose()


if __name__ == "__main__":
    unittest.main()
