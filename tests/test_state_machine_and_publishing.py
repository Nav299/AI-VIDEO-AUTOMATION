"""Unit tests for job state machine and publishing compliance gates."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from backend.config import Settings
from backend.database import DatabaseManager
from backend.db_models import ProductionJob, PublishRecord
from backend.state_machine import InvalidStateTransitionError, JobState, JobStateMachine
from publishing.compliance import PublishingComplianceGuard


def _make_test_settings(storage_dir: Path, auto_publish: bool = False, daily_limit: int = 1) -> Settings:
    return Settings(
        app_name="NEXUS Test",
        env="test",
        api_host="127.0.0.1",
        api_port=8000,
        cors_origins=["*"],
        database_url=f"sqlite:///{(storage_dir / 'test.db').as_posix()}",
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
        auto_publish_enabled=auto_publish,
        require_human_approval=True,
        daily_publish_limit=daily_limit,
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


class TestStateMachineAndPublishing(unittest.TestCase):
    def test_state_machine_valid_and_invalid_transitions(self) -> None:
        job = ProductionJob(mode="autonomous", language="en", target_format="youtube_short")
        JobStateMachine.transition(job, JobState.TOPIC_SELECTED, "picked topic")
        JobStateMachine.transition(job, JobState.STORY_GENERATED, "generated story")
        self.assertEqual(job.state, JobState.STORY_GENERATED.value)
        with self.assertRaises(InvalidStateTransitionError):
            JobStateMachine.transition(job, JobState.PUBLISHED, "cannot jump straight to published")

    def test_publishing_gates_approval_kill_switch_duplicate_and_quota(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            storage = Path(tmp)
            settings = _make_test_settings(storage, auto_publish=False, daily_limit=1)
            db_mgr = DatabaseManager.from_settings(settings)
            db_mgr.create_tables()

            try:
                with db_mgr.session() as db:
                    job = ProductionJob(
                        title="Gate Test",
                        mode="autonomous",
                        language="en",
                        target_format="youtube_short",
                        output_video_path=str(storage / "fake.mp4"),
                        content_hash="abc123hash",
                        approval_status="pending",
                    )
                    db.add(job)
                    db.flush()

                    guard = PublishingComplianceGuard(settings)
                    # 1. Blocked by approval
                    r1 = guard.check_gates(db, job, "youtube", False, True, True)
                    self.assertFalse(r1.allowed)
                    self.assertEqual(r1.block_code, "blocked_approval")

                    # 2. Approve job, still blocked for live API because auto_publish_enabled=False
                    job.approval_status = "approved"
                    r2 = guard.check_gates(db, job, "youtube", True, True, True)
                    self.assertFalse(r2.allowed)
                    self.assertEqual(r2.block_code, "blocked_auto_publish_disabled")

                    # 3. Blocked if made_for_kids is False
                    r3 = guard.check_gates(db, job, "youtube", False, False, True)
                    self.assertFalse(r3.allowed)
                    self.assertEqual(r3.block_code, "blocked_coppa_kids_flag")

                    # 4. Dry-run allowed when approved + kids + disclosure
                    r4 = guard.check_gates(db, job, "youtube", False, True, True)
                    self.assertTrue(r4.allowed)

                    # 5. Record published item and test duplicate + daily limit
                    db.add(
                        PublishRecord(
                            job_id=job.id,
                            platform="youtube",
                            format_type="youtube_short",
                            status="published",
                            content_hash="abc123hash",
                        )
                    )
                    db.flush()
                    r5 = guard.check_gates(db, job, "youtube", False, True, True)
                    self.assertFalse(r5.allowed)
                    self.assertEqual(r5.block_code, "blocked_duplicate")

                    # Different hash, live API enabled -> hits daily limit (1/1)
                    settings_live = _make_test_settings(storage, auto_publish=True, daily_limit=1)
                    guard_live = PublishingComplianceGuard(settings_live)
                    job.content_hash = "different_hash_999"
                    r6 = guard_live.check_gates(db, job, "youtube", True, True, True)
                    self.assertFalse(r6.allowed)
                    self.assertEqual(r6.block_code, "blocked_daily_limit")
            finally:
                db_mgr.dispose()


if __name__ == "__main__":
    unittest.main()
