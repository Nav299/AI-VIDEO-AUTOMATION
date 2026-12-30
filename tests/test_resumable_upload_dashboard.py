"""Zero-GPU tests for 5-channel resumable upload APIs, approval-only gates, and metadata editing."""

from __future__ import annotations

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.config import load_settings
from backend.db_models import ChannelProfile
from backend.main import create_app
from publishing.multi_channel_youtube import MultiChannelYouTubeService


class TestResumableUploadDashboard(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        cfg = load_settings()
        storage = self.root / "storage"
        storage.mkdir(parents=True, exist_ok=True)
        self.settings = replace(
            cfg,
            storage_dir=storage,
            database_url=f"sqlite:///{(self.root / 'test.db').as_posix()}",
            auto_publish_enabled=False,
        )
        self.app = create_app(self.settings)
        self.client = TestClient(self.app)
        self.client.__enter__()

    def tearDown(self) -> None:
        self.client.__exit__(None, None, None)
        self.app.state.db_manager.engine.dispose()
        self._tmp.cleanup()

    def test_five_channels_and_approval_only_resumable_gate(self) -> None:
        chans = self.client.get("/api/channels").json()["channels"]
        slugs = {c["slug"] for c in chans}
        self.assertEqual(
            slugs,
            {"knowledgestream_ai", "nexus_cinema", "origins_uncovered", "wildheart_stories", "beyond_reality"},
        )

        # Activate Channel 5 cleanly inside isolated test DB
        with self.app.state.db_manager.SessionLocal() as db:
            br = db.query(ChannelProfile).filter_by(slug="beyond_reality").first()
            assert br is not None
            br.name = "Beyond Reality Studio"
            br.is_active = True
            db.commit()
            br_id = br.id

        tok = self.client.get("/api/security/session-token").json()["admin_token"]
        hdrs = {"X-Nexus-Admin-Token": tok}

        # 1. Approval-only gate must BLOCK upload session without human_approved=True
        blocked_res = self.client.post(
            f"/api/channels/{br_id}/resumable-upload/init",
            headers=hdrs,
            json={
                "target_channel_slug": "beyond_reality",
                "title": "What If Earth Stopped Spinning for 5 Seconds?",
                "privacy_status": "private",
                "file_name": "beyond_reality_ep001_final.mp4",
                "file_size_bytes": 6453760,
                "human_approved": False,
                "licensing_cleared": True,
            },
        )
        self.assertEqual(blocked_res.status_code, 200)
        bdata = blocked_res.json()
        self.assertIsNone(bdata["session_uri"])
        self.assertEqual(bdata["job"]["status"], "BLOCKED")
        self.assertIn("APPROVAL_ONLY_REQUIRED", bdata["job"]["blocker_reason"])

        # 2. Public visibility must remain blocked while auto_publish_enabled=False
        pub_res = self.client.post(
            f"/api/channels/{br_id}/resumable-upload/init",
            headers=hdrs,
            json={
                "target_channel_slug": "beyond_reality",
                "title": "Public Attempt",
                "privacy_status": "public",
                "file_name": "ep1.mp4",
                "file_size_bytes": 1000,
                "human_approved": True,
                "licensing_cleared": True,
            },
        )
        self.assertEqual(pub_res.status_code, 200)
        self.assertEqual(pub_res.json()["job"]["status"], "BLOCKED")
        self.assertIn("PUBLIC_PUBLISHING_DISABLED", pub_res.json()["job"]["blocker_reason"])

    def test_resumable_chunk_complete_thumbnail_and_metadata_edit_mocked(self) -> None:
        self.client.get("/api/channels")
        with self.app.state.db_manager.SessionLocal() as db:
            ks = db.query(ChannelProfile).filter_by(slug="knowledgestream_ai").first()
            assert ks is not None
            svc = MultiChannelYouTubeService(self.settings)
            with patch.object(
                svc.oauth_wizard,
                "ensure_valid_access_token",
                return_value={
                    "client_id": "cid",
                    "client_secret": "csec",
                    "refresh_token": "rtok_secret_never_exposed",
                    "access_token": "acc_secret_never_exposed",
                    "source": "local_token_vault",
                },
            ):
                init_out = svc.init_resumable_upload(
                    db=db,
                    channel=ks,
                    target_channel_slug="knowledgestream_ai",
                    title="Local Test Upload",
                    description="Desc",
                    tags=["nexus", "ai"],
                    category_id="28",
                    playlist_name="Season 1",
                    scheduled_for=None,
                    privacy_status="private",
                    made_for_kids=False,
                    contains_synthetic_media=True,
                    file_name="clip.mp4",
                    file_size_bytes=10,
                    content_hash="abc123def456",
                    human_approved=True,
                    licensing_cleared=True,
                    approved_by="Naveen Roman",
                    post_fn=lambda _u, **_kw: {"location": "https://upload.example.invalid/resumable/1"},
                )

            self.assertEqual(init_out["session_uri"], "https://upload.example.invalid/resumable/1")
            serialized_str = json.dumps(init_out)
            self.assertNotIn("acc_secret_never_exposed", serialized_str)
            self.assertNotIn("rtok_secret_never_exposed", serialized_str)

            job_id = init_out["job"]["id"]
            from backend.db_models import ChannelPublishJob

            job = db.get(ChannelPublishJob, job_id)
            assert job is not None

            # Upload 2 chunks (5 + 5 bytes)
            c1 = svc.upload_resumable_chunk(
                db=db,
                job=job,
                chunk_bytes=b"12345",
                start_byte=0,
                total_bytes=10,
                put_fn=lambda _u, **_kw: {"status_code": 308, "json": {}},
            )
            self.assertFalse(c1["completed"])
            self.assertEqual(c1["progress_pct"], 50.0)

            c2 = svc.upload_resumable_chunk(
                db=db,
                job=job,
                chunk_bytes=b"67890",
                start_byte=5,
                total_bytes=10,
                put_fn=lambda _u, **_kw: {"status_code": 200, "json": {"id": "yt_vid_999"}},
            )
            self.assertTrue(c2["completed"])
            self.assertEqual(c2["external_video_id"], "yt_vid_999")
            self.assertEqual(c2["job"]["status"], "UPLOADED_PRIVATE")

            # Thumbnail + metadata update
            with patch.object(
                svc.oauth_wizard,
                "ensure_valid_access_token",
                return_value={
                    "client_id": "cid",
                    "client_secret": "csec",
                    "refresh_token": "rtok",
                    "access_token": "acc",
                    "source": "local_token_vault",
                },
            ):
                t_res = svc.set_video_thumbnail(
                    db=db,
                    channel=ks,
                    job=job,
                    image_bytes=b"\xff\xd8\xff\xe0" + b"0" * 32,
                    post_fn=lambda _u, **_kw: {"items": [{"default": {"url": "ok"}}]},
                )
                self.assertTrue(t_res["ok"])

                updated = svc.update_publish_job_metadata(
                    db=db,
                    channel=ks,
                    job=job,
                    title="Updated Title",
                    description="Updated Description",
                    tags=["updated", "tag"],
                    sync_youtube=True,
                    put_fn=lambda _u, **_kw: {"id": "yt_vid_999"},
                )
                self.assertEqual(updated.title, "Updated Title")
                with self.assertRaises(ValueError):
                    svc.update_publish_job_metadata(db=db, channel=ks, job=job, privacy_status="public")

        all_jobs = self.client.get("/api/publish-jobs").json()["publish_jobs"]
        self.assertTrue(any(j["id"] == job_id and j["title"] == "Updated Title" for j in all_jobs))


if __name__ == "__main__":
    unittest.main()
