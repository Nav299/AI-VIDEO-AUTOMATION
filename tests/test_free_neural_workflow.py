"""Tests for zero-cost Kaggle/Colab notebook export, quota auto-pause, asset import, and FFmpeg composition."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from backend.config import load_settings
from backend.main import create_app


class FreeNeuralWorkflowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.storage_dir = Path(self.tmp_dir.name) / "storage"
        self.db_path = Path(self.tmp_dir.name) / "test_free.db"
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

    def test_quotas_and_audited_repos(self) -> None:
        res = self.client.get("/api/free-workflow/quotas")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["budget_inr"], 0)
        self.assertTrue(data["paid_services_disabled"])
        repo_names = {r["repo"] for r in data["audited_repos"]}
        self.assertIn("Square-Zero-Labs/Wan2GP-on-Colab", repo_names)
        self.assertIn("indiser/comfyui-kaggle-setup", repo_names)
        self.assertIn("IgorCSIS/nifty-vid", repo_names)
        self.assertIn("mrnhilk/free-ai-video-gen", repo_names)
        self.assertIn("Wan-Video/Wan2.2", repo_names)

    def test_notebook_package_export_clean_and_valid(self) -> None:
        create_res = self.client.post(
            "/api/free-workflow/jobs",
            json={
                "title": "Monkey & Lion Test",
                "provider": "kaggle_free_notebook",
                "visual_style": "anthropomorphic_animals",
                "premise": "A baby monkey wearing a simple cloth shirt comforts a frightened lion cub in a sunlit forest.",
                "aspect_ratio": "9:16",
            },
        )
        self.assertEqual(create_res.status_code, 200)
        run = create_res.json()
        self.assertEqual(run["state"], "PACKAGE_READY")
        self.assertEqual(run["resolution"], "480x832")

        zip_res = self.client.get(f"/api/free-workflow/jobs/{run['id']}/download/package_zip")
        self.assertEqual(zip_res.status_code, 200)
        zip_path = Path(self.tmp_dir.name) / "pkg.zip"
        zip_path.write_bytes(zip_res.content)

        with zipfile.ZipFile(zip_path, "r") as zf:
            names = set(zf.namelist())
            self.assertIn("prompts.json", names)
            self.assertIn("nexus_kaggle_t4_480p_story.ipynb", names)
            self.assertIn("nexus_colab_t4_480p_story.ipynb", names)
            self.assertIn("kernel-metadata.json", names)

            import ast
            kaggle_nb = json.loads(zf.read("nexus_kaggle_t4_480p_story.ipynb").decode("utf-8"))
            self.assertEqual(kaggle_nb["nbformat"], 4)
            for cell in kaggle_nb["cells"]:
                if cell.get("cell_type") == "code":
                    py_lines = [ln for ln in "".join(cell["source"]).splitlines() if not ln.strip().startswith("!")]
                    ast.parse("\n".join(py_lines))
            code_src = "\n".join(
                "".join(c["source"]) for c in kaggle_nb["cells"] if c.get("cell_type") == "code"
            ).lower()
            self.assertIn("wan2.2-ti2v-5b", code_src)
            self.assertIn("umt5encodermodel", code_src)
            self.assertIn("uint8", code_src)
            self.assertNotIn("ngrok", code_src)
            self.assertNotIn("pinggy", code_src)
            self.assertNotIn("cloudflared", code_src)

    def test_hf_quota_auto_pause_behavior(self) -> None:
        create_res = self.client.post("/api/free-workflow/jobs", json={"title": "Quota Pause Check"})
        run_id = create_res.json()["id"]

        p_res = self.client.post(
            "/api/free-workflow/quotas/hf-pause",
            json={"paused": True, "reason": "Simulated ZeroGPU daily quota limit"},
        )
        self.assertEqual(p_res.status_code, 200)
        self.assertTrue(p_res.json()["quota_ledger"]["hf_zero_gpu_paused"])

        run_res = self.client.post(f"/api/free-workflow/jobs/{run_id}/run-hf")
        self.assertEqual(run_res.status_code, 200)
        self.assertEqual(run_res.json()["state"], "PAUSED_QUOTA_OR_UNAVAILABLE")

    def test_import_image_and_video_then_compose(self) -> None:
        from PIL import Image

        create_res = self.client.post(
            "/api/free-workflow/jobs",
            json={
                "title": "Import Compose Test",
                "narration_text": "Gentle kindness helps every little friend feel safe and brave.",
                "aspect_ratio": "9:16",
            },
        )
        run_id = create_res.json()["id"]

        # Import valid PNG
        png_path = Path(self.tmp_dir.name) / "ref.png"
        Image.new("RGB", (480, 832), (80, 140, 90)).save(png_path, format="PNG")
        ref_res = self.client.post(
            f"/api/free-workflow/jobs/{run_id}/import-reference-image",
            headers={"Content-Type": "application/octet-stream", "x-filename": "ref.png"},
            content=png_path.read_bytes(),
        )
        self.assertEqual(ref_res.status_code, 200)
        self.assertEqual(ref_res.json()["state"], "REF_IMAGE_IMPORTED")
        self.assertIsNotNone(ref_res.json()["ref_image_sha256"])

        # Synthetic 2s MP4 purely inside test fixture for validating ffprobe + FFmpeg composition
        test_mp4 = Path(self.tmp_dir.name) / "clip.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=forestgreen:s=480x832:d=2",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(test_mp4),
            ],
            capture_output=True, check=True,
        )
        vid_res = self.client.post(
            f"/api/free-workflow/jobs/{run_id}/import-video",
            headers={"Content-Type": "application/octet-stream", "x-filename": "clip.mp4"},
            content=test_mp4.read_bytes(),
        )
        self.assertEqual(vid_res.status_code, 200)
        self.assertEqual(vid_res.json()["state"], "NEURAL_CLIP_READY")

        comp_res = self.client.post(
            f"/api/free-workflow/jobs/{run_id}/compose",
            json={"target_width": 540, "target_height": 960},
        )
        self.assertEqual(comp_res.status_code, 200)
        composed = comp_res.json()
        self.assertEqual(composed["state"], "COMPOSED_READY")
        self.assertTrue(Path(composed["composed_video_path"]).exists())
        self.assertTrue(Path(composed["captions_srt_path"]).exists())


if __name__ == "__main__":
    unittest.main()
