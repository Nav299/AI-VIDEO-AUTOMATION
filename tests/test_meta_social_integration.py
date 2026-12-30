"""Zero-GPU tests for channel-isolated Meta Business OAuth, Page/IG discovery, approval-only Reels staging & data deletion."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from backend.config import load_settings
from backend.db_models import ChannelProfile
from backend.main import create_app
from publishing.meta_oauth_wizard import MetaOAuthWizard
from publishing.multi_channel_meta import MultiChannelMetaService


def _make_signed_request(payload: dict, secret: str) -> str:
    raw_payload = base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("ascii").rstrip("=")
    sig = hmac.new(secret.encode("utf-8"), raw_payload.encode("ascii"), hashlib.sha256).digest()
    raw_sig = base64.urlsafe_b64encode(sig).decode("ascii").rstrip("=")
    return f"{raw_sig}.{raw_payload}"


class TestMetaSocialIntegration(unittest.TestCase):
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
            meta_app_id="1234567890",
            meta_app_secret="meta_test_secret_never_exposed",
        )
        self.app = create_app(self.settings)
        self.client = TestClient(self.app)
        self.client.__enter__()

    def tearDown(self) -> None:
        self.client.__exit__(None, None, None)
        self.app.state.db_manager.engine.dispose()
        self._tmp.cleanup()

    def test_meta_oauth_discovery_cross_channel_isolation_and_youtube_preserved(self) -> None:
        chans = self.client.get("/api/channels").json()["channels"]
        ks = next(c for c in chans if c["slug"] == "knowledgestream_ai")
        nc = next(c for c in chans if c["slug"] == "nexus_cinema")
        tok = self.client.get("/api/security/session-token").json()["admin_token"]
        hdrs = {"X-Nexus-Admin-Token": tok}

        # Preserve pre-existing isolated YouTube vault for ks
        yt_vault = self.settings.storage_dir / "oauth_tokens" / "knowledgestream_ai.json"
        yt_vault.parent.mkdir(parents=True, exist_ok=True)
        yt_vault.write_text('{"verified_channel_id":"UC_KEEP_ME"}', encoding="utf-8")

        # 1. Start Meta OAuth via HTTP API (both standard scope & config_id paths)
        start_res = self.client.post(
            f"/api/channels/{ks['id']}/meta/oauth/start",
            headers=hdrs,
            json={"config_id": "cfg_bus_001"},
        )
        self.assertEqual(start_res.status_code, 200)
        sdata = start_res.json()
        self.assertTrue(sdata["uses_business_config_id"])
        q = parse_qs(urlparse(sdata["authorize_url"]).query)
        self.assertEqual(q["config_id"], ["cfg_bus_001"])
        self.assertNotIn("meta_test_secret_never_exposed", sdata["authorize_url"])

        # 2. Simulate callback returning 2 Facebook Pages + linked IG accounts
        def _fake_graph_get(path: str, params: dict):
            if path == "oauth/access_token" and "code" in params:
                return {"access_token": "short_user_tok_secret", "expires_in": 3600}
            if path == "oauth/access_token" and params.get("grant_type") == "fb_exchange_token":
                return {"access_token": "long_user_tok_secret_60d", "expires_in": 5184000}
            if path == "me":
                return {"id": "app_user_999", "name": "Studio Admin"}
            if path == "me/accounts":
                return {
                    "data": [
                        {
                            "id": "page_ks_101",
                            "name": "KnowledgeStream AI Page",
                            "access_token": "page_tok_ks_secret",
                            "tasks": ["CREATE_CONTENT", "MODERATE"],
                            "instagram_business_account": {"id": "ig_ks_201", "username": "knowledgestream_ai", "name": "KnowledgeStream AI"},
                        },
                        {
                            "id": "page_nc_102",
                            "name": "NEXUS Cinema Page",
                            "access_token": "page_tok_nc_secret",
                            "tasks": ["CREATE_CONTENT"],
                            "instagram_business_account": {"id": "ig_nc_202", "username": "nexus_cinema", "name": "NEXUS Cinema"},
                        },
                    ]
                }
            raise AssertionError(f"Unexpected Graph path: {path}")

        wiz = MetaOAuthWizard(self.settings)
        with self.app.state.db_manager.SessionLocal() as db:
            ks_obj = db.get(ChannelProfile, ks["id"])
            nc_obj = db.get(ChannelProfile, nc["id"])
            assert ks_obj and nc_obj
            cb = wiz.complete_callback(db=db, code="meta_auth_code", state=sdata["state"], graph_get_fn=_fake_graph_get)
            self.assertTrue(cb["connected"])
            self.assertTrue(cb["selection_required"])
            self.assertEqual(len(cb["discovered_accounts"]), 2)
            # Replay same state must fail
            with self.assertRaises(ValueError):
                wiz.complete_callback(db=db, code="meta_auth_code", state=sdata["state"], graph_get_fn=_fake_graph_get)

            # Bind Page 1 + IG 1 to knowledgestream_ai
            b1 = wiz.select_bound_assets(db=db, channel=ks_obj, page_id="page_ks_101", ig_user_id="ig_ks_201")
            self.assertEqual(b1["bound_page_id"], "page_ks_101")
            self.assertEqual(b1["bound_ig_user_id"], "ig_ks_201")

            # Prepare nc with same accounts and confirm cross-channel Page/IG binding is blocked
            s_nc = wiz.start_authorization(nc_obj)
            wiz.complete_callback(db=db, code="c2", state=s_nc["state"], graph_get_fn=_fake_graph_get)
            with self.assertRaises(ValueError) as ctx:
                wiz.select_bound_assets(db=db, channel=nc_obj, page_id="page_ks_101")
            self.assertIn("CROSS_CHANNEL_META_PAGE_BLOCKED", str(ctx.exception))

            # Bind distinct Page 2 + IG 2 cleanly to nexus_cinema
            b2 = wiz.select_bound_assets(db=db, channel=nc_obj, page_id="page_nc_102", ig_user_id="ig_nc_202")
            self.assertEqual(b2["bound_page_id"], "page_nc_102")

        # 3. Ensure status endpoint & serialized payloads never expose secrets
        st_http = self.client.get(f"/api/channels/{ks['id']}/meta/oauth/status").json()
        self.assertTrue(st_http["page_connected"])
        self.assertTrue(st_http["instagram_connected"])
        self.assertNotIn("long_user_tok_secret_60d", json.dumps(st_http))
        self.assertNotIn("page_tok_ks_secret", json.dumps(st_http))
        self.assertNotIn("meta_test_secret_never_exposed", json.dumps(st_http))

        # 4. Data Deletion Callback removes Meta vaults cleanly and leaves YouTube vault untouched
        sr = _make_signed_request({"user_id": "app_user_999", "issued_at": 1735400000}, self.settings.meta_app_secret)
        del_res = self.client.post("/api/meta/data-deletion", data={"signed_request": sr})
        self.assertEqual(del_res.status_code, 200)
        dd = del_res.json()
        self.assertIn("confirmation_code", dd)
        self.assertEqual(set(dd["purged_channels"]), {"knowledgestream_ai", "nexus_cinema"})
        self.assertTrue(yt_vault.exists())
        status_check = self.client.get(f"/api/meta/deletion-status?code={dd['confirmation_code']}").json()
        self.assertEqual(status_check["status"], "deleted")

    def test_meta_reels_approval_only_gate_and_resumable_upload_mocked(self) -> None:
        chans = self.client.get("/api/channels").json()["channels"]
        ks = next(c for c in chans if c["slug"] == "knowledgestream_ai")
        tok = self.client.get("/api/security/session-token").json()["admin_token"]
        hdrs = {"X-Nexus-Admin-Token": tok}

        mp4 = self.root / "sample_reel.mp4"
        mp4.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"0" * 64)

        # 1. HTTP route blocks unapproved live request cleanly
        res_unapproved = self.client.post(
            f"/api/channels/{ks['id']}/meta/stage-reel",
            headers=hdrs,
            json={
                "target_channel_slug": "knowledgestream_ai",
                "platform": "instagram",
                "caption": "Test Reel",
                "video_path": str(mp4),
                "content_hash": "hash001",
                "human_approved": False,
                "licensing_cleared": True,
                "execute_live_publish": True,
            },
        )
        self.assertEqual(res_unapproved.status_code, 200)
        self.assertEqual(res_unapproved.json()["status"], "blocked")
        self.assertTrue(any("APPROVAL_ONLY_REQUIRED" in b for b in res_unapproved.json()["blockers"]))
        self.assertTrue(any("PUBLIC_PUBLISHING_DISABLED" in b for b in res_unapproved.json()["blockers"]))

        # 2. Music rights restriction blocks cross-posting YouTube-native audio to Instagram
        res_music = self.client.post(
            f"/api/channels/{ks['id']}/meta/stage-reel",
            headers=hdrs,
            json={
                "target_channel_slug": "knowledgestream_ai",
                "platform": "instagram",
                "caption": "Test Reel",
                "video_path": str(mp4),
                "content_hash": "hash002",
                "track_restriction": "youtube_shorts_native_only",
                "human_approved": True,
                "licensing_cleared": True,
                "execute_live_publish": False,
            },
        )
        self.assertEqual(res_music.json()["status"], "blocked")
        self.assertTrue(any("MUSIC_RIGHTS_BLOCKED" in b for b in res_music.json()["blockers"]))

        # 3. Clean approved dry-run passes without external network calls
        res_ok = self.client.post(
            f"/api/channels/{ks['id']}/meta/stage-reel",
            headers=hdrs,
            json={
                "target_channel_slug": "knowledgestream_ai",
                "platform": "facebook",
                "caption": "Clean Reel",
                "video_path": str(mp4),
                "content_hash": "hash003",
                "human_approved": True,
                "licensing_cleared": True,
                "execute_live_publish": False,
            },
        )
        self.assertEqual(res_ok.json()["status"], "dry_run_validated")

        # 4. Resumable upload sequence verified with auto_publish_enabled=True in isolated service instance
        live_settings = replace(self.settings, auto_publish_enabled=True)
        svc = MultiChannelMetaService(live_settings)
        fb_calls = []

        def _fake_fb_post(url: str, **kwargs):
            fb_calls.append(url)
            if url.endswith("/video_reels") and kwargs.get("data", {}).get("upload_phase") == "start":
                return {"video_id": "fb_vid_777", "upload_url": "https://rupload.facebook.com/video-upload/v22.0/fb_vid_777"}
            return {"success": True}

        with self.app.state.db_manager.SessionLocal() as db:
            ks_obj = db.get(ChannelProfile, ks["id"])
            assert ks_obj
            wiz = svc.oauth_wizard
            wiz._write_vault(
                ks_obj.slug,
                {
                    "app_id": "123",
                    "app_secret": "sec",
                    "user_access_token": "utok",
                    "page_access_token": "ptok",
                    "bound_page_id": "page_777",
                    "bound_ig_user_id": "ig_777",
                },
            )
            out_fb = svc.stage_or_publish_reel(
                db=db,
                channel=ks_obj,
                target_channel_slug="knowledgestream_ai",
                platform="facebook",
                caption="Approved FB Reel",
                video_path=str(mp4),
                content_hash="hash_fb_live",
                human_approved=True,
                licensing_cleared=True,
                execute_live_publish=True,
                post_fn=_fake_fb_post,
            )
            self.assertEqual(out_fb["status"], "published")
            self.assertEqual(out_fb["external_post_id"], "fb_vid_777")
            self.assertEqual(len(fb_calls), 3)

            # 5. Live Instagram Reels container + rupload + status + publish sequence
            ig_calls = []

            def _fake_ig_post(url: str, **kwargs):
                ig_calls.append(url)
                if url.endswith("/media"):
                    return {"id": "ig_container_888", "uri": "https://rupload.facebook.com/ig-api-upload/v22.0/ig_container_888"}
                if url.endswith("/media_publish"):
                    return {"id": "ig_media_999"}
                return {"success": True}

            def _fake_ig_get(url: str, **kwargs):
                ig_calls.append(url)
                return {"status_code": "FINISHED", "status": "Ready"}

            out_ig = svc.stage_or_publish_reel(
                db=db,
                channel=ks_obj,
                target_channel_slug="knowledgestream_ai",
                platform="instagram",
                caption="Approved IG Reel",
                video_path=str(mp4),
                content_hash="hash_ig_live",
                human_approved=True,
                licensing_cleared=True,
                execute_live_publish=True,
                post_fn=_fake_ig_post,
                get_fn=_fake_ig_get,
            )
            self.assertEqual(out_ig["status"], "published")
            self.assertEqual(out_ig["external_post_id"], "ig_media_999")
            self.assertEqual(len(ig_calls), 4)

        # 6. Verify /api/channels exposes safe meta_credentials and /meta/publish-records lists records
        all_chans = self.client.get("/api/channels").json()["channels"]
        self.assertEqual(len(all_chans), 5)
        self.assertTrue(all("meta_credentials" in c for c in all_chans))
        recs = self.client.get(f"/api/channels/{ks['id']}/meta/publish-records").json()["records"]
        self.assertGreaterEqual(len(recs), 3)
        self.assertNotIn("ptok", json.dumps(recs))

    def test_single_story_publishing_orchestrator_meta_reels(self) -> None:
        from backend.db_models import ProductionJob
        from publishing.publishers import PublishingOrchestrator

        mp4 = self.root / "story_reel.mp4"
        mp4.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"0" * 64)
        live_settings = replace(
            self.settings,
            auto_publish_enabled=True,
            meta_access_token="meta_tok_test",
            facebook_page_id="fb_page_123",
            instagram_ig_user_id="ig_user_456",
        )
        orch = PublishingOrchestrator(live_settings)
        job = ProductionJob(
            title="Kind Owl",
            mode="user_prompt",
            language="en",
            target_format="instagram_reel",
            output_video_path=str(mp4),
            content_hash="storyhash1",
            approval_status="approved",
        )
        fb_id = orch._upload_meta_official(
            "facebook",
            job,
            {"caption": "Kind Owl FB"},
            post_fn=lambda url, **kw: {"video_id": "fb_story_1"} if url.endswith("/video_reels") else {"success": True},
        )
        self.assertEqual(fb_id, "fb_story_1")
        ig_id = orch._upload_meta_official(
            "instagram",
            job,
            {"caption": "Kind Owl IG"},
            post_fn=lambda url, **kw: {"id": "ig_c_1"} if url.endswith("/media") else {"id": "ig_pub_1"},
            get_fn=lambda url, **kw: {"status_code": "FINISHED"},
        )
        self.assertEqual(ig_id, "ig_pub_1")


if __name__ == "__main__":
    unittest.main()
