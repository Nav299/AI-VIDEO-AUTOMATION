"""End-to-end integration tests: FastAPI endpoints + Piper TTS + Layered 2D animation + FFmpeg + provenance."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.db_models import ProductionJob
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


class TestEndToEndPipelineAndAPI(unittest.TestCase):
    def test_full_english_piper_layered_2d_and_api_flow(self) -> None:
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

                # 2. Run a real English 8-scene YouTube Short job (real Piper TTS + 24fps layered 2D + FFmpeg!)
                resp = client.post(
                    "/api/jobs",
                    json={
                        "mode": "user_prompt",
                        "language": "en",
                        "target_format": "youtube_short",
                        "user_prompt": "The Clever Squirrel and the Acorn Bridge",
                        "auto_run": True,
                    },
                )
                self.assertEqual(resp.status_code, 201, resp.text)
                job = resp.json()
                self.assertEqual(job["state"], "READY_FOR_REVIEW", job.get("error_message"))
                self.assertEqual(job["rendering_mode"], "procedural_layered_2d_animation")
                self.assertFalse(job["render_manifest"]["is_ai_video_generation"])
                self.assertEqual(job["render_manifest"]["tts_provider"], "piper_tts_onnx")
                self.assertEqual(job["render_manifest"]["scene_count"], 8)
                self.assertEqual(job["story_plan"]["generation_mode"], "deterministic_story_composer")
                self.assertIsNotNone(job["story_plan"]["llm_blocker_reason"])

                self.assertTrue(Path(job["output_video_path"]).exists())
                self.assertGreater(Path(job["output_video_path"]).stat().st_size, 100_000)
                self.assertTrue(Path(job["thumbnail_path"]).exists())
                self.assertTrue(Path(job["contact_sheet_path"]).exists())
                self.assertTrue(Path(job["narration_wav_path"]).exists())
                self.assertTrue(Path(job["captions_srt_path"]).exists())

                # Verify downloadable endpoints return 200
                self.assertEqual(client.get(f"/api/jobs/{job['id']}/video").status_code, 200)
                self.assertEqual(client.get(f"/api/jobs/{job['id']}/thumbnail").status_code, 200)
                self.assertEqual(client.get(f"/api/jobs/{job['id']}/contact-sheet").status_code, 200)
                self.assertEqual(client.get(f"/api/jobs/{job['id']}/narration").status_code, 200)
                self.assertEqual(client.get(f"/api/jobs/{job['id']}/captions").status_code, 200)

                # 3. Duplicate prompt & duplicate run protection
                dup_create = client.post(
                    "/api/jobs",
                    json={
                        "mode": "user_prompt",
                        "language": "en",
                        "target_format": "youtube_short",
                        "user_prompt": "The Clever Squirrel and the Acorn Bridge",
                        "auto_run": False,
                    },
                )
                self.assertEqual(dup_create.status_code, 409)

                dup_run = client.post(f"/api/jobs/{job['id']}/run")
                self.assertEqual(dup_run.status_code, 409)

                # 4. Provenance check
                prov = client.get(f"/api/jobs/{job['id']}/provenance").json()
                self.assertGreaterEqual(prov["count"], 18)
                self.assertTrue(all(item["commercial_use_allowed"] for item in prov["items"]))

                # 5. Publish blocked before approval
                admin_hdrs = {"X-Nexus-Admin-Token": client.get("/api/security/session-token").json()["admin_token"]}
                pub_blocked = client.post(
                    f"/api/jobs/{job['id']}/publish",
                    headers=admin_hdrs,
                    json={"platform": "youtube", "execute_live_api": False},
                ).json()
                self.assertEqual(pub_blocked["status"], "blocked_approval")

                # 6. Approve and dry-run publish, then check duplicate publish prevention
                app_resp = client.post(
                    f"/api/jobs/{job['id']}/approve",
                    json={"reviewer": "qa_lead", "notes": "Looks great"},
                )
                self.assertEqual(app_resp.status_code, 200)
                self.assertEqual(app_resp.json()["state"], "APPROVED")

                pub_ok = client.post(
                    f"/api/jobs/{job['id']}/publish",
                    headers=admin_hdrs,
                    json={"platform": "youtube", "execute_live_api": False},
                ).json()
                self.assertEqual(pub_ok["status"], "dry_run_validated")

                pub_dup = client.post(
                    f"/api/jobs/{job['id']}/publish",
                    headers=admin_hdrs,
                    json={"platform": "youtube", "execute_live_api": False},
                ).json()
                self.assertEqual(pub_dup["status"], "blocked_duplicate")

                # 7. Unsafe story prompt rejected by safety gate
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

                # 8. Failed job recovery & safe retry
                with app.state.db_manager.session() as db:
                    failed_job = ProductionJob(
                        mode="autonomous",
                        language="en",
                        target_format="youtube_short",
                        state="FAILED",
                        error_message="Simulated transient error",
                    )
                    db.add(failed_job)
                    db.flush()
                    failed_id = failed_job.id

                retry_resp = client.post(f"/api/jobs/{failed_id}/retry")
                self.assertEqual(retry_resp.status_code, 200)
                self.assertEqual(retry_resp.json()["state"], "READY_FOR_REVIEW")

                # 9. Analytics & Scheduler status
                summary = client.get("/api/analytics/summary").json()
                self.assertEqual(summary["total_jobs"], 3)
                self.assertTrue(summary["provenance"]["all_clear_for_commercial"])
                sched = client.get("/api/scheduler/status").json()
                self.assertFalse(sched["enabled"])
            finally:
                app.state.db_manager.dispose()


if __name__ == "__main__":
    unittest.main()
