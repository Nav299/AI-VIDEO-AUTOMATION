"""Phase 3 tests: Multi-style profiles, character library, movement/emotion/lip-sync, 3D scene & API."""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from agents.character_library import CharacterLibraryService
from backend.config import Settings
from backend.main import create_app
from engines.character_intelligence import (
    ALL_EMOTIONS,
    EmotionIntelligenceEngine,
    RigCompatibilityError,
    SpeciesMovementEngine,
)


def _isolated_settings(storage_dir: Path) -> Settings:
    return Settings(
        app_name="NEXUS Phase 3 Test",
        env="test",
        api_host="127.0.0.1",
        api_port=8000,
        cors_origins=["*"],
        database_url=f"sqlite:///{(storage_dir / 'db' / 'p3_test.db').as_posix()}",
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


class TestPhase3Cinematic3D(unittest.TestCase):
    def test_character_registry_movement_retargeting_and_10_emotions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(_isolated_settings(Path(tmp)))
            try:
                with app.state.db_manager.session() as db:
                    rabbit = CharacterLibraryService.get_by_key(db, "clover_rabbit_3d")
                    elephant = CharacterLibraryService.get_by_key(db, "bobo_elephant_3d")
                    human_slot = CharacterLibraryService.get_by_key(db, "realistic_human_template")
                    assert rabbit and elephant and human_slot

                    self.assertTrue(rabbit["is_verified_ready"])
                    self.assertFalse(human_slot["is_verified_ready"])

                    # Species retargeting guard: quadruped cannot take humanoid 'wave'
                    with self.assertRaises(RigCompatibilityError):
                        SpeciesMovementEngine.validate_action(elephant, "wave")
                    self.assertEqual(SpeciesMovementEngine.validate_action(elephant, "trunk_greet"), "trunk_greet")
                    self.assertEqual(SpeciesMovementEngine.validate_action(rabbit, "wave"), "wave")

                    # Collision-aware placement separates overlapping positions
                    resolved = SpeciesMovementEngine.resolve_collision_placement(
                        [(0.0, 0.0, 0.0), (0.2, 0.0, 0.0)], [0.45, 0.65], margin=0.35
                    )
                    dist = abs(resolved[1][0] - resolved[0][0])
                    self.assertGreaterEqual(dist, 1.44)

                    # All 10 emotions verified on rabbit; rejected on unverified human slot
                    for emo in ALL_EMOTIONS:
                        pose = EmotionIntelligenceEngine.resolve_emotion(rabbit, emo)
                        self.assertEqual(pose.emotion, emo)
                    with self.assertRaises(RigCompatibilityError):
                        EmotionIntelligenceEngine.resolve_emotion(human_slot, "happy")
            finally:
                app.state.db_manager.dispose()

    def test_styles_capabilities_and_real_3d_scene_render(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(_isolated_settings(Path(tmp)))
            try:
                client = TestClient(app)

                # Styles & provider capabilities
                styles = {s["id"]: s for s in client.get("/api/styles").json()["styles"]}
                self.assertTrue(styles["2d_layered_animation"]["available"])
                self.assertTrue(styles["stylized_3d_software_rasterizer"]["available"])
                self.assertFalse(styles["realistic_fictional_humans"]["available"])
                self.assertFalse(styles["realistic_3d_animals"]["available"])
                self.assertFalse(styles["neural_ai_video"]["available"])

                # Creating a job with unverified style must return HTTP 400
                bad_style = client.post(
                    "/api/jobs",
                    json={
                        "mode": "autonomous",
                        "language": "en",
                        "target_format": "youtube_short",
                        "visual_style": "realistic_fictional_humans",
                    },
                )
                self.assertEqual(bad_style.status_code, 400)

                # Render genuine 540x960 3D scene with Piper phoneme lip-sync & emotions
                res3d = client.post(
                    "/api/scenes/3d-test",
                    json={
                        "visual_style": "stylized_3d_software_rasterizer",
                        "character_1_id": "clover_rabbit_3d",
                        "character_2_id": "bobo_elephant_3d",
                        "character_1_emotion_start": "curious",
                        "character_1_emotion_end": "happy",
                        "character_2_emotion_start": "sad",
                        "character_2_emotion_end": "happy",
                        "voice_id": "clover_rabbit",
                        "dialogue_text": "Hello Bobo! I will help you find your herd!",
                        "render_quality": "draft_540x960",
                    },
                )
                self.assertEqual(res3d.status_code, 200, res3d.text)
                data = res3d.json()
                mp4_path = Path(data["render_metrics"]["output_mp4"])
                self.assertTrue(mp4_path.exists())
                self.assertGreater(mp4_path.stat().st_size, 50_000)
                self.assertTrue(Path(data["blender_script_path"]).exists())
                self.assertGreaterEqual(len(data["sample_frame_urls"]), 4)
                self.assertGreater(data["lip_sync"]["phoneme_count"], 10)

                # Verify MP4 streams cleanly via API + FFprobe check
                self.assertEqual(client.get(data["video_url"]).status_code, 200)
                self.assertEqual(client.get(data["blender_script_url"]).status_code, 200)
                probe = subprocess.run(
                    ["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height", "-of", "csv=p=0", str(mp4_path)],
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                self.assertIn("h264,540,960", probe.stdout)
                self.assertIn("aac", probe.stdout)
            finally:
                app.state.db_manager.dispose()


if __name__ == "__main__":
    unittest.main()
