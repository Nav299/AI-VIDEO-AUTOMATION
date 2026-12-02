"""Tests for 6-12 scene screenplay, defect detection, checkpointing, quota auto-pause, and freeze-free composition."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.config import load_settings
from backend.main import create_app


class MultiSceneStoryProductionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.storage_dir = Path(self.tmp_dir.name) / "storage"
        self.db_path = Path(self.tmp_dir.name) / "test_stories.db"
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

    def test_autonomous_styles_safety_and_concise_narration(self) -> None:
        titles = set()
        for style in ("anthropomorphic_animals", "photorealistic_animals", "photorealistic_humans", "cinematic_3d_cartoon"):
            res = self.client.post(
                "/api/stories",
                json={"mode": "autonomous", "visual_style": style, "scene_count": 6},
            )
            self.assertEqual(res.status_code, 200)
            story = res.json()
            titles.add(story["title"])
            self.assertEqual(len(story["scenes"]), 6)
            self.assertEqual(story["target_duration_seconds"], 30)
            for sc in story["scenes"]:
                self.assertLessEqual(len(sc["narration_text"].split()), 12)
        self.assertGreaterEqual(len(titles), 2)

        bad = self.client.post(
            "/api/stories",
            json={"mode": "user_prompt", "user_prompt": "A story with blood and murder violence", "scene_count": 6},
        )
        self.assertEqual(bad.status_code, 400)

    def test_defect_screening_checkpoints_and_synced_composition(self) -> None:
        res = self.client.post(
            "/api/stories",
            json={
                "mode": "user_prompt",
                "visual_style": "anthropomorphic_animals",
                "scene_count": 6,
                "user_prompt": "A small realistic baby monkey wearing a cream shirt comforts a frightened lion cub in a forest.",
            },
        )
        self.assertEqual(res.status_code, 200)
        story = res.json()
        pid = story["id"]

        # 1. Defect rejection check: static solid color clip should fail motion_diff/std_dev check -> REJECTED_DEFECTIVE
        bad_mp4 = Path(self.tmp_dir.name) / "static_bad.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=black:s=480x832:d=3.5",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(bad_mp4),
            ],
            capture_output=True, check=True,
        )
        imp_bad = self.client.post(
            f"/api/stories/{pid}/scenes/1/import-clip",
            headers={"Content-Type": "application/octet-stream", "x-filename": "static_bad.mp4"},
            content=bad_mp4.read_bytes(),
        )
        self.assertEqual(imp_bad.status_code, 200)
        self.assertEqual(imp_bad.json()["scenes"][0]["status"], "REJECTED_DEFECTIVE")

        # 2. Healthy dynamic 480x832 synthetic 4s clips (test-only fixture) for scenes 1..2
        good_mp4 = Path(self.tmp_dir.name) / "moving_good.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc2=size=480x832:rate=16:duration=4.2",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(good_mp4),
            ],
            capture_output=True, check=True,
        )
        clip_bytes = good_mp4.read_bytes()
        for idx in (1, 2):
            imp_ok = self.client.post(
                f"/api/stories/{pid}/scenes/{idx}/import-clip",
                headers={"Content-Type": "application/octet-stream", "x-filename": f"good_{idx}.mp4"},
                content=clip_bytes,
            )
            self.assertEqual(imp_ok.status_code, 200)
            self.assertEqual(imp_ok.json()["scenes"][idx - 1]["status"], "CLIP_READY")

        # 3. Quota pause preserves scenes 1..2 and stops cleanly on scene 3 without re-running 1..2
        self.client.post(
            "/api/free-workflow/quotas/hf-pause",
            json={"paused": True, "reason": "Test daily quota wall"},
        )
        run_res = self.client.post(f"/api/stories/{pid}/resume", json={"max_scenes_this_batch": 6})
        self.assertEqual(run_res.status_code, 200)
        after_pause = run_res.json()
        self.assertEqual(after_pause["state"], "PAUSED_QUOTA")
        self.assertEqual(after_pause["completed_scenes"], 2)
        self.assertEqual(after_pause["scenes"][0]["status"], "CLIP_READY")
        self.assertEqual(after_pause["scenes"][1]["status"], "CLIP_READY")
        self.assertEqual(after_pause["scenes"][2]["status"], "PAUSED_QUOTA")

        # 4. Compose synced 1080x1920 video with zero excessive freeze frames + consistency sheet
        comp = self.client.post(
            f"/api/stories/{pid}/compose",
            json={"target_width": 1080, "target_height": 1920},
        )
        self.assertEqual(comp.status_code, 200)
        composed = comp.json()
        self.assertEqual(composed["state"], "COMPOSED_READY")
        meta = composed["composed_meta"]
        self.assertEqual(meta["native_neural_resolution"], "480x832")
        self.assertEqual(meta["upscaled_output_resolution"], "1080x1920")
        self.assertLessEqual(meta["max_freeze_hold_seconds"], 0.45)
        self.assertTrue(Path(composed["consistency_sheet_path"]).exists())
        self.assertTrue(Path(composed["composed_video_path"]).exists())

    def test_kaggle_auth_human_review_llm_label_and_license_audit(self) -> None:
        # 1. License audit: unlicensed repos excluded from code reuse, HF Space labeled experimental_demo_only
        quotas = self.client.get("/api/free-workflow/quotas").json()
        repos = {r["repo"]: r for r in quotas["audited_repos"]}
        self.assertFalse(repos["indiser/comfyui-kaggle-setup"]["code_reuse_permitted"])
        self.assertFalse(repos["mrnhilk/free-ai-video-gen"]["code_reuse_permitted"])
        providers = {p["id"]: p for p in quotas["providers"]}
        self.assertEqual(providers["hf_public_space"]["provider_scope"], "experimental_demo_only")
        self.assertFalse(providers["hf_public_space"]["commercial_production_permitted"])

        # 2. Create story + verify honest LLM labeling
        res = self.client.post("/api/stories", json={"mode": "autonomous", "scene_count": 6})
        self.assertEqual(res.status_code, 200)
        story = res.json()
        pid = story["id"]
        self.assertIn(story["generation_mode"], ("live_llm", "deterministic_template_composer"))

        # 3. Human visual review endpoint sets explicit human verdict without replacing it with automation
        rev = self.client.post(
            f"/api/stories/{pid}/scenes/3/review",
            json={"approved": False, "notes": "Extra limb defect observed in manual review"},
        )
        self.assertEqual(rev.status_code, 200)
        sc3 = rev.json()["scenes"][2]
        self.assertEqual(sc3["status"], "REJECTED_DEFECTIVE")
        self.assertEqual(sc3["quality_check"]["human_review_status"], "REJECTED")

        # 4. Kaggle status & push return honest AUTH_REQUIRED if no local kaggle.json configured
        k_stat = self.client.get("/api/kaggle/status").json()
        if not k_stat["credentials_configured"]:
            push = self.client.post(f"/api/stories/{pid}/kaggle/push", json={}).json()
            self.assertFalse(push["submitted"])
            self.assertEqual(push["status"], "AUTH_REQUIRED")


if __name__ == "__main__":
    unittest.main()
