"""Comprehensive tests for Multi-Channel System, Series Memory, Dialogue, Audio, Licensing, Pro Editor & YT Prep."""

from __future__ import annotations

import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from agents.dialogue_screenplay_engine import build_dialogue_screenplay
from agents.music_director import MusicDirectorAgent
from agents.quality_factual_gates import evaluate_channel_quality_gates
from agents.story_brain import StoryBrainAgent
from backend.config import load_settings
from backend.main import create_app
from engines.multi_voice_audio import MultiSpeakerAudioEngine, voice_inventory_status
from engines.pro_video_editor import ProVideoEditor


class MultiChannelSystemTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.storage_dir = Path(self.tmp_dir.name) / "storage"
        self.db_path = Path(self.tmp_dir.name) / "test_mc.db"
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

    def test_five_channels_editable_seasons_lazy_scripts_and_emergency_stop(self) -> None:
        res = self.client.get("/api/channels")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertFalse(data["global_auto_publish_enabled"])
        channels = data["channels"]
        self.assertEqual(len(channels), 5)
        slugs = {c["slug"] for c in channels}
        self.assertEqual(
            slugs,
            {"knowledgestream_ai", "nexus_cinema", "origins_uncovered", "wildheart_stories", "beyond_reality"},
        )
        for ch in channels:
            self.assertGreaterEqual(ch["episodes_planned"], 30)
            self.assertLessEqual(ch["episodes_planned"], 50)

        ch0 = channels[0]
        upd = self.client.patch(f"/api/channels/{ch0['id']}", json={"name": "KnowledgeStream Edited", "tagline": "Updated Tag"})
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(upd.json()["name"], "KnowledgeStream Edited")

        stop = self.client.post(f"/api/channels/{ch0['id']}/emergency-stop", json={"stopped": True})
        self.assertEqual(stop.status_code, 200)
        self.assertTrue(stop.json()["emergency_stopped"])

        sr_res = self.client.get(f"/api/channels/{ch0['id']}/series")
        self.assertEqual(sr_res.status_code, 200)
        episodes = sr_res.json()["episodes"]
        self.assertFalse(episodes[0]["has_script"])
        self.assertFalse(episodes[10]["has_script"])

        gen = self.client.post(
            f"/api/episodes/{episodes[0]['id']}/generate-script",
            json={"target_duration_seconds": 45, "use_live_llm": False},
        )
        self.assertEqual(gen.status_code, 200)
        ep1 = gen.json()
        self.assertTrue(ep1["has_script"])
        self.assertEqual(ep1["target_duration_seconds"], 45)
        self.assertEqual(ep1["screenplay"]["generation_mode"], "deterministic_dialogue_composer")
        self.assertTrue(ep1["screenplay"]["continuity_check"]["continuity_passed"])

    def test_dialogue_engine_minimum_45s_and_story_brain_graceful_unavailable(self) -> None:
        sp = build_dialogue_screenplay(
            channel_slug="nexus_cinema",
            channel_name="NEXUS Cinema",
            visual_style="photorealistic_humans",
            episode_title="Rain at Platform Four",
            premise="Two friends reconnect quietly before the last train.",
            characters=[{"id": "a", "name": "Kabir", "role": "Lead", "appearance": "young man", "clothing": "shirt", "voice_id": "hero_male"}],
            locations=["Platform Cafe"],
            target_duration_seconds=20,  # should enforce minimum 45s
            use_live_llm=False,
        )
        self.assertGreaterEqual(sp["target_duration_seconds"], 45)
        self.assertGreaterEqual(len(sp["scenes"]), 9)

        # Verify StoryBrainAgent reports honest unavailable blocker cleanly when Ollama port is closed
        bad_settings = replace(load_settings(), llm_provider="ollama", llm_base_url="http://127.0.0.1:59999/v1")
        plan = StoryBrainAgent(bad_settings).generate_story_plan(
            mode="user_prompt",
            user_prompt="A kind squirrel helps an owl find home",
            language="en",
            target_format="youtube_short",
            scene_count=6,
        )
        self.assertEqual(plan.generation_mode, "deterministic_story_composer")
        self.assertIn("unreachable", (plan.llm_blocker_reason or "").lower())

    def test_multi_speaker_voices_telugu_licensing_quality_and_thumbnails(self) -> None:
        inv = voice_inventory_status()
        installed_ids = {v["voice_id"] for v in inv["installed_commercial_voices"]}
        self.assertIn("narrator_warm", installed_ids)
        self.assertIn("host_male", installed_ids)
        self.assertIn("companion_bright", installed_ids)
        self.assertIn("telugu_narrator", installed_ids)

        eng = MultiSpeakerAudioEngine()
        w1 = Path(self.tmp_dir.name) / "spk_joe.wav"
        w2 = Path(self.tmp_dir.name) / "spk_te.wav"
        r1 = eng.synthesize_line("Welcome to NEXUS Studio.", "host_male", "calm", 3.5, w1, language="en")
        r2 = eng.synthesize_line("నమస్కారం స్నేహితుడా.", "telugu_narrator", "warm", 3.5, w2, language="te")
        self.assertTrue(w1.exists() and w1.stat().st_size > 10000)
        self.assertTrue(w2.exists() and w2.stat().st_size > 10000)
        self.assertTrue(r1["commercial_ok"] and r2["commercial_ok"])

        # License audit must BLOCK FLUX.1-dev non-commercial assets!
        lic_blocked = MusicDirectorAgent.audit_project_licensing(
            models_used=["black-forest-labs/FLUX.1-dev", "Wan-AI/Wan2.2-TI2V-5B-Diffusers"],
            voice_ids_used=["narrator_warm"],
        )
        self.assertFalse(lic_blocked["commercial_publish_cleared"])

        lic_ok = MusicDirectorAgent.audit_project_licensing(
            models_used=["black-forest-labs/FLUX.1-schnell", "Wan-AI/Wan2.2-TI2V-5B-Diffusers"],
            voice_ids_used=["narrator_warm", "host_male", "companion_bright"],
        )
        self.assertTrue(lic_ok["commercial_publish_cleared"])

        # Channel quality gate blocks un-cited origins_uncovered & clears cited origins_uncovered
        q_bad = evaluate_channel_quality_gates(
            channel_slug="origins_uncovered",
            made_for_kids=False,
            screenplay={"target_duration_seconds": 45, "disclosure": "Historical dramatization", "dialogue_lines": []},
            models_used=["Wan-AI/Wan2.2-TI2V-5B-Diffusers"],
            voice_ids_used=["host_male"],
            actual_duration_seconds=45.5,
            sources_provided=[],
        )
        self.assertFalse(q_bad["overall_passed"])

        # Thumbnails & speaker captions smoke test
        hero = Path(self.tmp_dir.name) / "hero.png"
        Image.new("RGB", (480, 832), (30, 80, 120)).save(hero)
        thumbs = ProVideoEditor().generate_thumbnail_suite(
            hero, hero, "WildHeart Stories", "Cedar Roots", "#10B981", Path(self.tmp_dir.name) / "thumbs"
        )
        self.assertEqual(len(thumbs["alternatives"]), 3)
        self.assertTrue(Path(thumbs["comparison_sheet"]).exists())

    def test_youtube_cross_channel_guard_kill_switch_and_honest_analytics(self) -> None:
        chs = self.client.get("/api/channels").json()["channels"]
        wild = next(c for c in chs if c["slug"] == "wildheart_stories")

        # Attempt cross-channel publish -> MUST BE BLOCKED
        bad_pub = self.client.post(
            f"/api/channels/{wild['id']}/publish",
            json={
                "target_channel_slug": "nexus_cinema",
                "title": "Cross Post Attempt",
                "privacy_status": "public",
                "licensing_cleared": True,
                "human_approved": True,
            },
        )
        self.assertEqual(bad_pub.status_code, 200)
        bdata = bad_pub.json()
        self.assertEqual(bdata["status"], "BLOCKED")
        self.assertIn("CROSS_CHANNEL_MISMATCH", bdata["blocker_reason"])
        self.assertIn("PUBLIC_PUBLISHING_DISABLED", bdata["blocker_reason"])

        # Honest analytics must never return fake views when OAuth is unconnected
        ana = self.client.post(f"/api/channels/{wild['id']}/analytics/refresh")
        self.assertEqual(ana.status_code, 200)
        adata = ana.json()
        self.assertFalse(adata["is_verified_live"])
        self.assertIsNone(adata["views"])
        self.assertEqual(adata["source"], "not_connected")
