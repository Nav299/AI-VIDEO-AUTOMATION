"""End-to-end integration tests: FastAPI endpoints + real FFmpeg rendering + provenance."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app


def _build_isolated_settings(storage_dir: Path) -> Settings:
    return Settings(
        app_name="NEXUS AI Studio Test",
        env="test",
        api_host="127.0.0.1",
        api_port=8000,
        cors_origins=["*"],
        database_url=f"sqlite:///{(storage_dir / 'db' / 'test_studio.db').as_posix()}",
        storage_dir=storage_dir,
        llm_provider="local_rule_engine",
        llm_base_url="",
        llm_model="",
        llm_api_key="",
        image_provider="procedural_2d_illustrator",
        video_provider="layered_2d_motion_fallback",
        comfyui_url="",
        tts_provider="piper_or_fallback",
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


class TestEndToEndPipelineAndAPI(unittest.TestCase):
    def test_full_video_production_and_api_flow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            storage = Path(tmp)
            app = create_app(_build_isolated_settings(storage))
            try:
                client = TestClient(app)

                # 1. Health, Hardware, Models, Security endpoints
                self.assertEqual(client.get("/api/health").status_code, 200)
                hw = client.get("/api/system/hardware").json()
                self.assertTrue(hw["ffmpeg_available"])
                models = client.get("/api/models/catalog").json()
                self.assertGreaterEqual(models["count"], 13)
                sec = client.get("/api/security/status").json()
                self.assertFalse(sec["auto_publish_enabled"])
                self.assertTrue(sec["require_human_approval"])

                # 2. Run a real end-to-end Telugu YouTube Short job (real Pillow + WAV + FFmpeg render!)
                resp = client.post(
                    "/api/jobs",
                    json={
                        "mode": "autonomous",
                        "language": "te",
                        "target_format": "youtube_short",
                        "auto_run": True,
                    },
                )
                self.assertEqual(resp.status_code, 201, resp.text)
                job = resp.json()
                self.assertEqual(job["state"], "READY_FOR_REVIEW", job.get("error_message"))
                self.assertEqual(job["rendering_mode"], "layered_2d_motion_fallback")
                self.assertFalse(job["render_manifest"]["is_ai_video_generation"])
                self.assertTrue(Path(job["output_video_path"]).exists())
                self.assertGreater(Path(job["output_video_path"]).stat().st_size, 10_000)
                self.assertTrue(Path(job["thumbnail_path"]).exists())

                # 3. Provenance check
                prov = client.get(f"/api/jobs/{job['id']}/provenance").json()
                self.assertGreaterEqual(prov["count"], 8)
                self.assertTrue(all(item["commercial_use_allowed"] for item in prov["items"]))

                # 4. Publish blocked before approval
                pub_blocked = client.post(
                    f"/api/jobs/{job['id']}/publish",
                    json={"platform": "youtube", "execute_live_api": False},
                ).json()
                self.assertEqual(pub_blocked["status"], "blocked_approval")

                # 5. Approve and dry-run publish, then check duplicate prevention
                app_resp = client.post(
                    f"/api/jobs/{job['id']}/approve",
                    json={"reviewer": "qa_lead", "notes": "Looks great"},
                )
                self.assertEqual(app_resp.status_code, 200)
                self.assertEqual(app_resp.json()["state"], "APPROVED")

                pub_ok = client.post(
                    f"/api/jobs/{job['id']}/publish",
                    json={"platform": "youtube", "execute_live_api": False},
                ).json()
                self.assertEqual(pub_ok["status"], "dry_run_validated")

                pub_dup = client.post(
                    f"/api/jobs/{job['id']}/publish",
                    json={"platform": "youtube", "execute_live_api": False},
                ).json()
                self.assertEqual(pub_dup["status"], "blocked_duplicate")

                # 6. Unsafe story prompt rejected by safety gate
                unsafe_resp = client.post(
                    "/api/jobs",
                    json={
                        "mode": "user_prompt",
                        "language": "en",
                        "target_format": "instagram_reel",
                        "user_prompt": "A scary demon with a knife",
                        "auto_run": True,
                    },
                ).json()
                self.assertEqual(unsafe_resp["state"], "SAFETY_REJECTED")

                # 7. Analytics & Scheduler status
                summary = client.get("/api/analytics/summary").json()
                self.assertEqual(summary["total_jobs"], 2)
                self.assertTrue(summary["provenance"]["all_clear_for_commercial"])
                sched = client.get("/api/scheduler/status").json()
                self.assertFalse(sched["enabled"])
            finally:
                app.state.db_manager.dispose()


if __name__ == "__main__":
    unittest.main()
