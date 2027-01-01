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
        self.admin_headers = {
            "X-Nexus-Admin-Token": self.client.get("/api/security/session-token").json()["admin_token"]
        }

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
            hero, hero, "WildHeart Tales", "Cedar Roots", "#10B981", Path(self.tmp_dir.name) / "thumbs"
        )
        self.assertEqual(len(thumbs["alternatives"]), 3)
        self.assertTrue(Path(thumbs["comparison_sheet"]).exists())

    def test_youtube_cross_channel_guard_kill_switch_and_honest_analytics(self) -> None:
        chs = self.client.get("/api/channels").json()["channels"]
        wild = next(c for c in chs if c["slug"] == "wildheart_stories")

        # Attempt cross-channel publish -> MUST BE BLOCKED
        bad_pub = self.client.post(
            f"/api/channels/{wild['id']}/publish",
            headers=self.admin_headers,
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

    def test_strict_45s_duration_provider_licensing_and_cc_attribution(self) -> None:
        # Build dummy 9-scene screenplay cleanly
        sp = build_dialogue_screenplay(
            channel_slug="wildheart_stories",
            channel_name="WildHeart Tales",
            visual_style="anthropomorphic_animals",
            episode_title="Cedar Test",
            premise="A squirrel and lion cub find music beneath cedar roots.",
            characters=[
                {"id": "c1", "name": "Barnaby", "role": "Hero", "appearance": "red squirrel", "clothing": "green vest", "voice_id": "companion_bright"},
                {"id": "c2", "name": "Leo", "role": "Friend", "appearance": "lion cub", "clothing": "tan scarf", "voice_id": "narrator_warm"},
            ],
            locations=["golden cedar forest"],
            target_duration_seconds=45,
            use_live_llm=False,
        )
        # 44.9s MUST fail strict 45.000s check
        fail_dur = evaluate_channel_quality_gates(
            channel_slug="wildheart_stories",
            made_for_kids=True,
            screenplay=sp,
            models_used=["Wan-AI/Wan2.2-TI2V-5B-Diffusers"],
            voice_ids_used=["narrator_warm"],
            actual_duration_seconds=44.9,
            execution_providers_used=["kaggle_free_notebook"],
        )
        self.assertFalse(fail_dur["overall_passed"])
        self.assertTrue(any("below minimum threshold" in b for b in fail_dur["blockers"]))

        # hf_public_space MUST block commercial_publish_cleared even at 45.5s
        fail_prov = self.client.post(
            "/api/license-audit",
            json={
                "models_used": ["FLUX.1-schnell", "Wan2.2-TI2V-5B"],
                "voice_ids_used": ["companion_bright", "telugu_narrator"],
                "execution_providers_used": ["kaggle_free_notebook", "hf_public_space"],
            },
        ).json()
        self.assertFalse(fail_prov["commercial_publish_cleared"])
        self.assertTrue(any("hf_public_space" in b for b in fail_prov["blockers"]))
        self.assertIn("CC BY 4.0", fail_prov["attribution_footer"])

        # Pure Kaggle + Apache-2.0 models + 45.0s passes cleanly and returns CC BY footer
        ok_gate = evaluate_channel_quality_gates(
            channel_slug="wildheart_stories",
            made_for_kids=True,
            screenplay=sp,
            models_used=["FLUX.1-schnell", "Wan2.2-TI2V-5B"],
            voice_ids_used=["companion_bright", "narrator_warm"],
            actual_duration_seconds=45.0,
            execution_providers_used=["kaggle_free_notebook"],
        )
        self.assertTrue(ok_gate["overall_passed"])
        self.assertTrue(ok_gate["checks"]["licensing"]["commercial_publish_cleared"])

    def test_commercial_hindi_kokoro_and_honest_lipsync_classification(self) -> None:
        from engines.multi_voice_audio import evaluate_lipsync_capability

        inv = voice_inventory_status()
        self.assertIn("en", inv["supported_languages"])
        self.assertIn("te", inv["supported_languages"])
        self.assertIn("hi", inv["supported_languages"])

        # Synthesize Hindi turn using Apache-2.0 Kokoro ONNX
        out_wav = Path(self.tmp_dir.name) / "hi_check.wav"
        res = MultiSpeakerAudioEngine().synthesize_line(
            text="नमस्ते, यह एक परीक्षण है।",
            voice_id="hindi_female",
            emotion="warm",
            target_window_s=3.5,
            output_wav=out_wav,
            language="hi",
        )
        self.assertEqual(res["backend"], "kokoro")
        self.assertTrue(out_wav.exists())
        self.assertGreater(res["speech_duration_seconds"], 0.8)

        # Procedural viseme mode never mislabeled as neural face lip-sync
        proc_cap = evaluate_lipsync_capability("procedural_2d", gpu_available=False)
        self.assertFalse(proc_cap["is_neural_lipsync"])
        cpu_neural = evaluate_lipsync_capability("neural_video", gpu_available=False)
        self.assertFalse(cpu_neural["is_neural_lipsync"])

    def test_branding_kits_oauth_guide_and_attribution_append(self) -> None:
        kits_res = self.client.get("/api/channels/branding-kits")
        self.assertEqual(kits_res.status_code, 200)
        kits = kits_res.json()["branding_kits"]
        self.assertEqual(len(kits), 5)
        for k in kits:
            if k["slug"] == "beyond_reality":
                self.assertFalse(k["handle_availability_verified"])
            else:
                self.assertTrue(k["handle_availability_verified"])
                self.assertTrue(k.get("youtube_handle", "").startswith("@"))
            self.assertTrue(Path(k["logo_png"]).exists())
            self.assertTrue(Path(k["banner_png"]).exists())
            self.assertEqual(len(k["first_5_episode_titles"]), 5)
            self.assertGreaterEqual(len(k.get("keywords", [])), 4)
            self.assertGreaterEqual(len(k.get("playlists", [])), 3)

        guide = self.client.get("/api/oauth-setup-guide")
        self.assertEqual(guide.status_code, 200)
        self.assertIn("YT_WILDHEART", guide.json()["markdown"])
        self.assertIn("YT_NEXUS_CINEMA", guide.json()["markdown"])

        # Dry-run publish job appends attribution footer cleanly
        chs = self.client.get("/api/channels").json()["channels"]
        wild = next(c for c in chs if c["slug"] == "wildheart_stories")
        dummy_vid = Path(self.tmp_dir.name) / "ep1.mp4"
        dummy_vid.write_bytes(b"fake_mp4_header")
        job = self.client.post(
            f"/api/channels/{wild['id']}/publish",
            headers=self.admin_headers,
            json={
                "target_channel_slug": "wildheart_stories",
                "title": "Attribution Test",
                "description": "Original story.",
                "content_hash": "abc123",
                "video_path": str(dummy_vid),
                "privacy_status": "private",
                "licensing_cleared": True,
                "human_approved": True,
                "attribution_footer": "Attribution: Voice (companion_bright): CC BY 4.0 (LibriTTS-R OpenSLR 141)",
            },
        ).json()
        self.assertEqual(job["status"], "DRY_RUN_VALIDATED")
        self.assertTrue(any("Appended required attribution footer" in line for line in job["audit_log"]))

    def test_kaggle_duplicate_gpu_queue_guard(self) -> None:
        from unittest.mock import patch
        from engines.kaggle_runner import KaggleRunner

        pkg = Path(self.tmp_dir.name) / "pkg"
        pkg.mkdir(parents=True, exist_ok=True)
        (pkg / "kernel-metadata.json").write_text('{"id": "naveen321nrom/nexus-speed-benchmark-v1"}', encoding="utf-8")

        runner = KaggleRunner()
        with patch.object(runner, "auth_status", return_value={"credentials_configured": True, "username": "naveen321nrom"}), \
             patch.object(runner, "get_kernel_status", return_value={"status": "OK", "raw": 'has status "KernelWorkerStatus.QUEUED"'}):
            res = runner.push_kernel(pkg)
            self.assertFalse(res["submitted"])
            self.assertEqual(res["status"], "ALREADY_QUEUED_OR_RUNNING")

    def test_youtube_identity_isolation_without_secrets_exposed(self) -> None:
        chs = self.client.get("/api/channels").json()["channels"]
        wild = next(c for c in chs if c["slug"] == "wildheart_stories")
        cine = next(c for c in chs if c["slug"] == "nexus_cinema")

        # Unconfigured returns NOT_CONFIGURED cleanly
        res_unconf = self.client.get(f"/api/channels/{wild['id']}/verify-identity")
        self.assertEqual(res_unconf.status_code, 200)
        d = res_unconf.json()
        self.assertEqual(d["status"], "NOT_CONFIGURED")
        self.assertFalse(d["identity_verified"])
        self.assertIn("YT_WILDHEART_CLIENT_ID", d["isolation_check"])

        # Setting YT_WILDHEART_* does NOT configure nexus_cinema (strict isolation)
        old_env = {k: os.environ.get(k) for k in ("YT_WILDHEART_CLIENT_ID", "YT_WILDHEART_CLIENT_SECRET", "YT_WILDHEART_REFRESH_TOKEN")}
        try:
            os.environ["YT_WILDHEART_CLIENT_ID"] = "dummy-id"
            os.environ["YT_WILDHEART_CLIENT_SECRET"] = "dummy-secret"
            os.environ["YT_WILDHEART_REFRESH_TOKEN"] = "dummy-refresh"
            res_cine = self.client.get(f"/api/channels/{cine['id']}/verify-identity").json()
            self.assertEqual(res_cine["status"], "NOT_CONFIGURED")
            self.assertFalse(res_cine["oauth_configured"])
            self.assertNotIn("dummy-secret", str(res_cine))
        finally:
            for k, v in old_env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_persistent_quota_aware_multi_channel_scheduler(self) -> None:
        from scheduler.daemon import MultiChannelProductionScheduler

        settings = self.app.state.settings
        with self.app.state.db_manager.SessionLocal() as db:
            # Trigger channel seeding
            self.client.get("/api/channels")
            sched1 = MultiChannelProductionScheduler(settings)
            sched1.register_active_kernel("naveen321nrom/nexus-wildheart-wan22-v3", "wildheart_stories", 1, "RUNNING")

            # Recreate fresh scheduler instance to verify persistence across restarts
            sched2 = MultiChannelProductionScheduler(settings)
            plan = sched2.plan_next_batch(db)
            self.assertEqual(plan["max_episodes_per_channel_per_tick"], 1)
            self.assertEqual(len(plan["active_gpu_sessions"]), 1)

            # Duplicate wildheart Ep 1 GPU submission MUST be prevented while active
            skipped_wh = [d for d in plan["deferred_or_skipped"] if d["channel_slug"] == "wildheart_stories"]
            self.assertTrue(any("Duplicate GPU submission prevented" in d["reason"] for d in skipped_wh))

            # Verify LTX chosen for human/origins/beyond and local UI walkthrough chosen for knowledgestream_ai
            by_slug = {p["channel_slug"]: p for p in plan["planned_next"]}
            if "knowledgestream_ai" in by_slug:
                self.assertEqual(by_slug["knowledgestream_ai"]["selected_provider"], "local_ffmpeg_ui_screenshots")
            if "nexus_cinema" in by_slug:
                self.assertEqual(by_slug["nexus_cinema"]["selected_model"], "Lightricks/LTX-Video-0.9.5")

        # Live route check
        r = self.client.get("/api/scheduler/multi-channel/plan")
        self.assertEqual(r.status_code, 200)

    def test_thumbnail_suite_overflow_validation(self) -> None:
        from PIL import Image
        from engines.pro_video_editor import ProVideoEditor

        thumb_dir = self.storage_dir / "thumb_overflow_test"
        frames: list[Path] = []
        for idx in range(2):
            fp = self.storage_dir / f"frame_{idx}.png"
            Image.new("RGB", (1080, 1920), (18 + idx * 10, 32, 64)).save(fp)
            frames.append(fp)

        res = ProVideoEditor().generate_thumbnail_suite(
            hero_frame=frames[0],
            alt_frame=frames[1],
            channel_name="KnowledgeStream AI",
            episode_title="Running 5B Parameter Video Diffusion Models on 15GB Free Cloud GPUs",
            accent_hex="#38BDF8",
            out_dir=thumb_dir,
            aspect="9:16",
        )
        self.assertTrue(res["text_overflow_validated"])
        self.assertEqual(len(res["overflow_report"]), 3)
        for rep in res["overflow_report"]:
            self.assertFalse(rep["overflow_detected"])
            self.assertLessEqual(len(rep["lines"]), 2)
            self.assertTrue(all(w <= rep["max_allowed_width_px"] for w in rep["measured_line_widths_px"]))

    def test_autonomous_scheduler_execute_cycle_and_restart_recovery(self) -> None:
        import json
        import subprocess
        from PIL import Image
        from scheduler.daemon import MultiChannelProductionScheduler

        settings = self.app.state.settings
        # Seed channels & series
        chans = self.client.get("/api/channels").json()["channels"]
        ks = next(c for c in chans if c["slug"] == "knowledgestream_ai")
        eps = self.client.get(f"/api/channels/{ks['id']}/series").json()["episodes"]
        ep1 = eps[0]

        ep_dir = settings.storage_dir / "multi_channel" / "knowledgestream_ai" / f"ep_{ep1['episode_number']:02d}"
        clips_dir = ep_dir / "clips"
        clips_dir.mkdir(parents=True, exist_ok=True)

        rendered_indices: list[int] = []

        def _fake_clip_provider(_ch, _ep, sp, scene_jobs, _ep_dir):
            out = []
            for sj in scene_jobs:
                mp4 = clips_dir / f"test_clip_{sj['scene_index']:02d}.mp4"
                if sj.get("status") == "CLIP_READY" and mp4.exists():
                    out.append(mp4)
                    continue
                rendered_indices.append(sj["scene_index"])
                sidx = int(sj["scene_index"])
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-f", "lavfi",
                        "-i", "gradients=s=1080x960:d=5.04:r=24:c0=#0B1528:c1=#1E3A5F:seed=42:speed=0.01",
                        "-vf", f"crop=540:960:x='round({(sidx - 1) * 28}+t*55)':y=0,scale=1080:1920:flags=lanczos",
                        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(mp4),
                    ],
                    capture_output=True, check=True, timeout=60,
                )
                out.append(mp4)
            return out

        # Pre-populate mid-flight state: Scenes 1-3 already CLIP_READY before simulated restart
        pre_jobs = [
            {"scene_index": idx, "status": "CLIP_READY" if idx <= 3 else "PENDING", "model_selected": "local_ffmpeg_ui_screenshots", "provider": "local_ffmpeg_ui_screenshots", "clip_path": str(clips_dir / f"test_clip_{idx:02d}.mp4") if idx <= 3 else None}
            for idx in range(1, 10)
        ]
        for idx in (1, 2, 3):
            mp4 = clips_dir / f"test_clip_{idx:02d}.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-f", "lavfi",
                    "-i", "gradients=s=1080x960:d=5.04:r=24:c0=#0B1528:c1=#1E3A5F:seed=42:speed=0.01",
                    "-vf", f"crop=540:960:x='round({(idx - 1) * 28}+t*55)':y=0,scale=1080:1920:flags=lanczos",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(mp4),
                ],
                capture_output=True, check=True, timeout=60,
            )
        (ep_dir / "scene_jobs.json").write_text(json.dumps(pre_jobs), encoding="utf-8")

        sched1 = MultiChannelProductionScheduler(settings)
        st = sched1._load_state()
        st["in_flight_episode"] = {
            "episode_id": ep1["id"],
            "channel_slug": "knowledgestream_ai",
            "episode_number": ep1["episode_number"],
            "stage": "SCENE_JOBS_CREATED",
            "scene_jobs": [j["scene_index"] for j in pre_jobs],
        }
        sched1._save_state(st)

        # Simulated restart with fresh instance resumes only missing scenes 4-9
        sched2 = MultiChannelProductionScheduler(settings)
        with self.app.state.db_manager.SessionLocal() as db:
            res = sched2.execute_cycle(db, force_channel_slug="knowledgestream_ai", clip_provider_fn=_fake_clip_provider)

        self.assertEqual(res["status"], "completed_for_human_review")
        self.assertEqual(res["episode_status"], "PILOT_READY")
        self.assertEqual(res["approval_status"], "pending_review")
        self.assertGreaterEqual(res["duration_seconds"], 45.0)
        self.assertTrue(res["overall_passed"])
        self.assertTrue(res["commercial_publish_cleared"])
        self.assertTrue(res["thumbnail_overflow_validated"])
        self.assertEqual(rendered_indices, [4, 5, 6, 7, 8, 9])

        # Verify HTTP execute route enforces Kaggle concurrency quota without making network calls
        sched2.register_active_kernel("naveen321nrom/nexus-wildheart-ep01", "wildheart_stories", 1, "RUNNING")
        sched2.register_active_kernel("naveen321nrom/nexus-origins-ep01", "origins_uncovered", 1, "RUNNING")
        r = self.client.post(
            "/api/scheduler/multi-channel/execute?force_channel_slug=beyond_reality",
            headers=self.admin_headers,
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "deferred_quota_exhausted")

    def test_cloud_workflow_submit_poll_retrieve_compose_and_failed_recovery(self) -> None:
        import shutil
        import subprocess
        from PIL import Image
        from scheduler.daemon import MultiChannelProductionScheduler

        settings = self.app.state.settings
        chans = self.client.get("/api/channels").json()["channels"]
        self.assertEqual(len(chans), 5)

        sample_dir = self.storage_dir / "mock_kaggle_clips"
        sample_dir.mkdir(parents=True, exist_ok=True)
        for i in range(1, 10):
            mp4 = sample_dir / f"clip_scene_{i:02d}.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-f", "lavfi",
                    "-i", "gradients=s=1080x960:d=5.04:r=24:c0=#101A2F:c1=#26466D:seed=42:speed=0.01",
                    "-vf", f"crop=540:960:x='round({(i - 1) * 28}+t*55)':y=0",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(mp4),
                ],
                capture_output=True, check=True, timeout=60,
            )

        class MockKaggleRunner:
            def __init__(self) -> None:
                self.phase = "NONE"
                self.push_calls = 0

            def auth_status(self):
                return {"credentials_configured": True, "username": "mockuser"}

            def get_kernel_status(self, kernel_id: str):
                return {"kernel_id": kernel_id, "status": "OK", "raw": f'{kernel_id} has status "KernelWorkerStatus.{self.phase}"'}

            def push_kernel(self, _pkg_dir):
                self.push_calls += 1
                self.phase = "QUEUED"
                return {"submitted": True, "status": "SUBMITTED", "kernel_id": "mockuser/nexus-beyond-reality-ep01"}

            def download_kernel_output(self, kernel_id: str, output_dir: Path):
                output_dir.mkdir(parents=True, exist_ok=True)
                files = []
                for p in sorted(sample_dir.glob("*.mp4")):
                    dst = output_dir / p.name
                    shutil.copy2(p, dst)
                    files.append(str(dst))
                return {"downloaded": True, "kernel_id": kernel_id, "files": files}

        kr = MockKaggleRunner()
        sched = MultiChannelProductionScheduler(settings)
        with self.app.state.db_manager.SessionLocal() as db:
            # 1. Submit cloud GPU episode (use active channel beyond_reality; nexus_cinema is paused)
            r1 = sched.execute_cycle(db, force_channel_slug="beyond_reality", gpu_runner=kr)
            self.assertEqual(r1["status"], "remote_gpu_submitted")
            self.assertEqual(kr.push_calls, 1)

            # 2. Duplicate prevention while QUEUED
            r2 = sched.execute_cycle(db, force_channel_slug="beyond_reality", gpu_runner=kr)
            self.assertEqual(r2["status"], "deferred_duplicate_gpu")
            self.assertEqual(kr.push_calls, 1)

            # 3. Failed GPU job recovery clears active lock cleanly
            kr.phase = "ERROR"
            r3 = sched.execute_cycle(db, force_channel_slug="beyond_reality", gpu_runner=kr)
            self.assertEqual(r3["status"], "recovered_from_failed_gpu_job")
            self.assertTrue(r3["retry_eligible"])

            # 4. Concurrent execution safety lock check
            self.assertTrue(MultiChannelProductionScheduler._EXECUTION_LOCK.acquire(blocking=False))
            try:
                r_conc = sched.execute_cycle(db, force_channel_slug="beyond_reality", gpu_runner=kr)
                self.assertEqual(r_conc["status"], "skipped_concurrent_execution")
            finally:
                MultiChannelProductionScheduler._EXECUTION_LOCK.release()

            # 5. Retry submit -> COMPLETE -> pull outputs -> compose >=45s -> pending_review
            kr.phase = "NONE"
            r4 = sched.execute_cycle(db, force_channel_slug="beyond_reality", gpu_runner=kr)
            self.assertEqual(r4["status"], "remote_gpu_submitted")
            self.assertEqual(kr.push_calls, 2)

            kr.phase = "COMPLETE"
            r5 = sched.execute_cycle(db, force_channel_slug="beyond_reality", gpu_runner=kr)
            self.assertEqual(r5["status"], "completed_for_human_review")
            self.assertEqual(r5["episode_status"], "PILOT_READY")
            self.assertEqual(r5["approval_status"], "pending_review")
            self.assertGreaterEqual(r5["duration_seconds"], 45.0)
            self.assertTrue(r5["overall_passed"])
            self.assertTrue(r5["commercial_publish_cleared"])

    def test_periodic_scheduler_background_ticks_and_toggle(self) -> None:
        import time

        # Ensure periodic runner is stopped cleanly initially
        st0 = self.client.get("/api/scheduler/multi-channel/periodic-status").json()
        self.assertFalse(st0["running"])
        self.assertTrue(st0["requires_os_service_for_24_7_reboot_survival"])

        # Start periodic runner at 1s interval and verify background ticks execute automatically
        t_on = self.client.post(
            "/api/scheduler/multi-channel/periodic-toggle?enabled=true&interval_seconds=1",
            headers=self.admin_headers,
        )
        self.assertEqual(t_on.status_code, 200)
        self.assertTrue(t_on.json()["enabled"])

        time.sleep(2.2)
        st1 = self.client.get("/api/scheduler/multi-channel/periodic-status").json()
        self.assertGreaterEqual(st1["ticks_executed"], 1)

        t_off = self.client.post(
            "/api/scheduler/multi-channel/periodic-toggle?enabled=false",
            headers=self.admin_headers,
        )
        self.assertEqual(t_off.status_code, 200)
        self.assertFalse(t_off.json()["running"])

    def test_youtube_oauth_wizard_pkce_isolation_refresh_disconnect_and_growth(self) -> None:
        import json
        from publishing.multi_channel_youtube import MultiChannelYouTubeService

        chans = self.client.get("/api/channels").json()["channels"]
        ks = next(c for c in chans if c["slug"] == "knowledgestream_ai")
        cine = next(c for c in chans if c["slug"] == "nexus_cinema")

        # 1. Start wizard for KnowledgeStream AI (no client_secret leaked in response)
        r_start = self.client.post(
            f"/api/channels/{ks['id']}/oauth/start",
            headers=self.admin_headers,
            json={"client_id": "test-client-id-123", "client_secret": "super-secret-xyz"},
        )
        self.assertEqual(r_start.status_code, 200)
        start_d = r_start.json()
        self.assertIn("code_challenge_method=S256", start_d["authorize_url"])
        self.assertIn("http%3A%2F%2F127.0.0.1%3A8000%2Fapi%2Fyoutube%2Foauth%2Fcallback", start_d["authorize_url"])
        self.assertNotIn("super-secret-xyz", json.dumps(start_d))
        self.assertFalse(start_d["manual_refresh_token_copy_required"])

        # 2. Simulate loopback token exchange + channel mismatch rejection when bound to different channel
        svc = MultiChannelYouTubeService(self.app.state.settings)
        with self.app.state.db_manager.SessionLocal() as db:
            from backend.db_models import ChannelProfile
            ks_row = db.get(ChannelProfile, ks["id"])
            ks_row.youtube_channel_ref = "UC_EXPECTED_KS"
            db.commit()

            with self.assertRaises(ValueError):
                svc.oauth_wizard.complete_callback(
                    db=db,
                    code="auth-code-1",
                    state=start_d["state"],
                    token_post_fn=lambda _u, _d: {"access_token": "acc-1", "refresh_token": "ref-1", "expires_in": 3600},
                    channel_lookup_fn=lambda *_a: {"actual_channel_id": "UC_WRONG_CHAN", "actual_channel_title": "Wrong"},
                )

            # Re-start and succeed with matching channel ID
            start_d2 = self.client.post(
                f"/api/channels/{ks['id']}/oauth/start",
                headers=self.admin_headers,
                json={},
            ).json()
            done = svc.oauth_wizard.complete_callback(
                db=db,
                code="auth-code-2",
                state=start_d2["state"],
                token_post_fn=lambda _u, _d: {"access_token": "acc-ok", "refresh_token": "ref-ok", "expires_in": 3600},
                channel_lookup_fn=lambda *_a: {"actual_channel_id": "UC_EXPECTED_KS", "actual_channel_title": "KnowledgeStream Official"},
            )
            self.assertTrue(done["connected"])
            self.assertEqual(done["verified_channel_id"], "UC_EXPECTED_KS")

            # Verify strict cross-channel isolation (NEXUS Cinema stays NOT CONNECTED)
            st_ks = self.client.get(f"/api/channels/{ks['id']}/oauth/status").json()
            st_cine = self.client.get(f"/api/channels/{cine['id']}/oauth/status").json()
            self.assertTrue(st_ks["oauth_configured"])
            self.assertEqual(st_ks["credential_source"], "local_token_vault")
            self.assertFalse(st_cine["oauth_configured"])
            self.assertNotIn("ref-ok", json.dumps(st_ks))
            self.assertNotIn("super-secret-xyz", json.dumps(st_ks))

            # Verify refresh works cleanly
            ref_res = svc.oauth_wizard.refresh_channel_token(
                ks_row,
                token_post_fn=lambda _u, _d: {"access_token": "acc-refreshed", "expires_in": 3600},
            )
            self.assertTrue(ref_res["refreshed"])

            # Verify growth analytics computes live retention & episode comparisons cleanly without fabricating revenue
            class _Exec:
                def __init__(self, payload): self._p = payload
                def execute(self): return self._p
            class _Reports:
                def query(self, **kw):
                    m = kw.get("metrics", "")
                    if "dimensions" in kw:
                        return _Exec({"rows": [["vid_ep1", 420, 310.5, 44.2, 68.5, 31], ["vid_ep2", 180, 95.0, 31.6, 49.0, 12]]})
                    if m == "estimatedRevenue":
                        raise RuntimeError("Channel not in YPP")
                    return _Exec({"rows": [[600, 405.5, 40.5, 19, 43, 8]]})
            class _FakeYTA:
                def reports(self): return _Reports()

            snap = svc.fetch_channel_analytics(db, ks_row, yta_client=_FakeYTA())
            self.assertTrue(snap.is_verified_live)
            self.assertEqual(snap.views, 600)
            self.assertIsNone(snap.estimated_revenue_usd)
            self.assertAlmostEqual(snap.retention_pct or 0.0, 58.75, places=2)
            tb = json.loads(snap.traffic_sources_json)
            self.assertEqual(len(tb["episode_comparisons"]), 2)
            self.assertTrue(any("vid_ep1" in r for r in tb["data_driven_recommendations"]))

        # Disconnect wipes ONLY KnowledgeStream token vault cleanly
        r_disc = self.client.delete(f"/api/channels/{ks['id']}/oauth/disconnect", headers=self.admin_headers)
        self.assertEqual(r_disc.status_code, 200)
        self.assertFalse(self.client.get(f"/api/channels/{ks['id']}/oauth/status").json()["oauth_configured"])

    def test_production_capacity_and_initial_manageable_queue(self) -> None:
        r = self.client.get("/api/production/capacity")
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertEqual(d["strict_budget_inr"], 0)
        self.assertEqual(d["youtube_api_limits_and_ypp_policy"]["videos_insert_daily_bucket_calls"], 100)
        self.assertTrue(d["youtube_api_limits_and_ypp_policy"]["synthetic_media_disclosure_required"])
        self.assertLessEqual(d["sustainable_weekly_initial_queue"]["total_weekly_kaggle_gpu_hours_estimated"], 30.0)

    def test_security_dpapi_vault_replay_protection_cross_process_lock_and_admin_auth(self) -> None:
        import sys
        from publishing.multi_channel_youtube import MultiChannelYouTubeService
        from scheduler.daemon import MultiChannelProductionScheduler

        chans = self.client.get("/api/channels").json()["channels"]
        ks = next(c for c in chans if c["slug"] == "knowledgestream_ai")

        # 1. Sensitive endpoints MUST reject unauthorized local callers (401) & cross-origin CSRF (403)
        self.assertEqual(self.client.post(f"/api/channels/{ks['id']}/oauth/start", json={}).status_code, 401)
        self.assertEqual(self.client.post(f"/api/channels/{ks['id']}/publish", json={"target_channel_slug": "knowledgestream_ai", "title": "Unauth"}).status_code, 401)
        self.assertEqual(self.client.post("/api/scheduler/multi-channel/execute").status_code, 401)
        self.assertEqual(self.client.post("/api/scheduler/multi-channel/periodic-toggle?enabled=false").status_code, 401)
        self.assertEqual(
            self.client.get("/api/security/session-token", headers={"Origin": "https://evil.example.com"}).status_code,
            403,
        )
        # DNS rebinding, forwarded proxy headers & cross-site requests MUST be blocked (403)
        self.assertEqual(
            self.client.get("/api/security/session-token", headers={"Host": "evil.attacker.com:8000"}).status_code,
            403,
        )
        self.assertEqual(
            self.client.get("/api/security/session-token", headers={"X-Forwarded-For": "203.0.113.5"}).status_code,
            403,
        )
        self.assertEqual(
            self.client.get("/api/security/session-token", headers={"Sec-Fetch-Site": "cross-site"}).status_code,
            403,
        )

        # Test upload cannot specify non-private visibility or bypass DB approval / identity check
        eps = self.client.get(f"/api/channels/{ks['id']}/series").json()["episodes"]
        ep1_id = eps[0]["id"]
        dummy_mp4 = self.storage_dir / "ep_unapp.mp4"
        dummy_mp4.write_bytes(b"mp4bytes")
        bad_vis = self.client.post(
            f"/api/channels/{ks['id']}/publish",
            headers=self.admin_headers,
            json={
                "target_channel_slug": "knowledgestream_ai",
                "episode_id": ep1_id,
                "title": "Bypass Test",
                "content_hash": "hash999",
                "video_path": str(dummy_mp4),
                "privacy_status": "unlisted",
                "execute_live_private_test": True,
                "licensing_cleared": True,
                "human_approved": True,
            },
        ).json()
        self.assertEqual(bad_vis["status"], "BLOCKED")
        self.assertIn("PRIVATE_VISIBILITY_REQUIRED", bad_vis["blocker_reason"])
        self.assertIn("APPROVAL_BYPASS_BLOCKED", bad_vis["blocker_reason"])

        # 2. Verify Windows DPAPI protection + single-use replay rejection
        st = self.client.post(
            f"/api/channels/{ks['id']}/oauth/start",
            headers=self.admin_headers,
            json={"client_id": "cid-1", "client_secret": "plain-client-secret-never-raw"},
        ).json()
        svc = MultiChannelYouTubeService(self.app.state.settings)
        with self.app.state.db_manager.SessionLocal() as db:
            svc.oauth_wizard.complete_callback(
                db=db,
                code="code-once",
                state=st["state"],
                token_post_fn=lambda _u, _d: {"access_token": "acc-val", "refresh_token": "plain-refresh-never-raw", "expires_in": 3600},
                channel_lookup_fn=lambda *_a: {"actual_channel_id": "UC_KS_DPAPI", "actual_channel_title": "KS Official"},
            )
            # Replay with exact same state MUST fail cleanly
            with self.assertRaises(ValueError):
                svc.oauth_wizard.complete_callback(
                    db=db,
                    code="code-once",
                    state=st["state"],
                    token_post_fn=lambda _u, _d: {"access_token": "acc-2", "refresh_token": "ref-2", "expires_in": 3600},
                    channel_lookup_fn=lambda *_a: {"actual_channel_id": "UC_KS_DPAPI", "actual_channel_title": "KS"},
                )

        vault_file = self.storage_dir / "oauth_tokens" / "knowledgestream_ai.json"
        raw_vault = vault_file.read_text(encoding="utf-8")
        if sys.platform == "win32":
            self.assertIn("dpapi:v1:", raw_vault)
            self.assertNotIn("plain-refresh-never-raw", raw_vault)
            self.assertNotIn("plain-client-secret-never-raw", raw_vault)

        # 3. Verify cross-process OS lock prevents concurrent scheduler execution
        sched = MultiChannelProductionScheduler(self.app.state.settings)
        held = sched._acquire_process_lock()
        self.assertIsNotNone(held)
        try:
            with self.app.state.db_manager.SessionLocal() as db:
                conc = sched.execute_cycle(db, force_channel_slug="knowledgestream_ai")
                self.assertEqual(conc["status"], "skipped_concurrent_execution")
        finally:
            sched._release_process_lock(held)

    def test_originality_repetition_visual_diversity_and_fallback_public_block(self) -> None:
        from PIL import Image
        from agents.quality_factual_gates import evaluate_channel_quality_gates

        # Create 2 identical static PNGs across 9 scenes to trigger visual diversity blocker
        static_clips = []
        p_same = self.storage_dir / "same.png"
        Image.new("RGB", (200, 200), (10, 20, 40)).save(p_same)
        for i in range(9):
            fp = self.storage_dir / f"dup_{i}.png"
            Image.new("RGB", (200, 200), (10, 20, 40)).save(fp)
            static_clips.append(str(fp))

        repeated_sp = {
            "target_duration_seconds": 45,
            "generation_mode": "deterministic_template_fallback",
            "is_generic_fallback": True,
            "disclosure": "Test fallback.",
            "dialogue_lines": [{"text": "Check what just shifted here."}] * 9,
            "scenes": [{"visual_action": "Identical static banner"}] * 9,
        }
        gate = evaluate_channel_quality_gates(
            channel_slug="knowledgestream_ai",
            made_for_kids=False,
            screenplay=repeated_sp,
            models_used=[],
            voice_ids_used=["narrator_warm"],
            actual_duration_seconds=45.5,
            execution_providers_used=["procedural_local_ffmpeg"],
            scene_clip_paths=static_clips,
        )
        self.assertFalse(gate["overall_passed"])
        self.assertFalse(gate["public_publish_cleared"])
        self.assertFalse(gate["checks"]["semantic_repetition"]["passed"])
        self.assertFalse(gate["checks"]["visual_diversity"]["passed"])
        self.assertFalse(gate["checks"]["originality"]["passed"])

    def test_adaptive_frequency_telugu_mla_and_content_brains(self) -> None:
        chans = self.client.get("/api/channels").json()["channels"]
        self.assertEqual(len(chans), 5)
        ks = next(c for c in chans if c["slug"] == "knowledgestream_ai")
        wh = next(c for c in chans if c["slug"] == "wildheart_stories")

        # Verify accurate per-channel audience settings (NOT global forced Made-for-Kids)
        self.assertFalse(ks["made_for_kids_default"])
        self.assertTrue(wh["made_for_kids_default"])

        # Configure adaptive weekly targets (3, 5, 7, 10, 14) & reject unsupported counts
        r_ok = self.client.post(f"/api/channels/{ks['id']}/frequency?weekly_target_videos=10&ready_buffer_target=6", headers=self.admin_headers)
        self.assertEqual(r_ok.status_code, 200)
        self.assertEqual(r_ok.json()["publishing_schedule"]["weekly_target_videos"], 10)
        self.assertEqual(r_ok.json()["publishing_schedule"]["ready_buffer_target"], 6)
        r_bad = self.client.post(f"/api/channels/{ks['id']}/frequency?weekly_target_videos=99", headers=self.admin_headers)
        self.assertEqual(r_bad.status_code, 400)

        # Frequency recommendation grounded cleanly in real analytics/unconnected state
        rec = self.client.get(f"/api/channels/{ks['id']}/frequency/recommendation").json()
        self.assertFalse(rec["analytics_connected"])
        self.assertEqual(rec["quota_safe_ceiling_per_week"], 14)

        # Persistent Series Bible includes mysteries, storylines, costumes & relationships
        sr = self.client.get(f"/api/channels/{ks['id']}/series").json()["series"][0]
        self.assertIn("unresolved_mysteries", sr["story_bible"])
        self.assertIn("future_story_arcs", sr["story_bible"])
        self.assertIn("costumes", sr["story_bible"])

        # Future Telugu channel blueprints remain preview-only (zero duplicate DB channels added)
        bp = self.client.get("/api/channels/language-profiles/preview").json()
        self.assertEqual(bp["active_channel_count"], 5)
        self.assertEqual(len(bp["future_telugu_blueprints"]), 5)

        # EN & Natural Telugu localization + MLA track export + manual Studio handoff
        ep1 = self.client.get(f"/api/channels/{ks['id']}/series").json()["episodes"][0]
        mla = self.client.post(f"/api/episodes/{ep1['id']}/localize-mla", headers=self.admin_headers)
        self.assertEqual(mla.status_code, 200)
        md = mla.json()
        self.assertIn("en", md["bundles"])
        self.assertIn("te", md["bundles"])
        self.assertTrue(Path(md["bundles"]["te"]["audio_track_m4a_path"]).exists())
        self.assertTrue(Path(md["bundles"]["en"]["audio_track_m4a_path"]).exists())
        self.assertGreaterEqual(md["bundles"]["te"]["duration_s"], 45.0)
        self.assertGreaterEqual(md["bundles"]["en"]["duration_s"], 45.0)
        self.assertFalse(md["youtube_mla_official_status"]["api_auto_upload_audio_track_supported"])

    def test_character_pack_cv_defect_audit_selective_repair_and_instagram(self) -> None:
        import subprocess
        from PIL import Image, ImageDraw
        from agents.music_director import MusicDirectorAgent
        from engines.character_consistency import CharacterConsistencyManager

        # 1. Commercial IP-Adapter-Plus Apache-2.0 allowed vs FaceID/InsightFace blocked
        lic_ok = MusicDirectorAgent.audit_project_licensing(
            models_used=["SG161222/RealVisXL_V4.0", "h94/IP-Adapter (ip-adapter-plus_sdxl_vit-h)"],
            voice_ids_used=["hero_male", "hero_female"],
            execution_providers_used=["kaggle_free_notebook"],
        )
        self.assertTrue(lic_ok["commercial_publish_cleared"])
        lic_bad = MusicDirectorAgent.audit_project_licensing(
            models_used=["h94/IP-Adapter-FaceID (InsightFace)"],
            voice_ids_used=["hero_male"],
        )
        self.assertFalse(lic_bad["commercial_publish_cleared"])

        # 2. Build 4-angle pack & verify CV evaluator catches floating glyph + wardrobe drift
        cm = CharacterConsistencyManager(self.storage_dir)
        ref_p = self.storage_dir / "ref.png"
        im_ref = Image.new("RGB", (240, 426), (30, 50, 90))
        dref = ImageDraw.Draw(im_ref)
        dref.rectangle([20, 220, 220, 400], fill=(20, 20, 22))
        im_ref.save(ref_p)

        good_p = self.storage_dir / "good.png"
        im_ref.save(good_p)
        bad_p = self.storage_dir / "bad.png"
        im_bad = im_ref.copy()
        dbad = ImageDraw.Draw(im_bad)
        dbad.rectangle([60, 25, 160, 90], fill=(250, 220, 10))
        dbad.rectangle([20, 220, 220, 400], fill=(10, 90, 210))
        im_bad.save(bad_p)

        pack = cm.build_character_reference_pack("nexus_cinema", {"id": "kabir", "name": "Kabir"}, ref_p)
        self.assertEqual(set(pack["views"].keys()), {"front", "three_quarter", "side_profile", "full_body"})
        audit = cm.evaluate_scene_sequence(ref_p, [good_p, bad_p])
        self.assertEqual(audit["defective_scene_indices"], [2])

        # Quality gate MUST block identity drift & broken lip-sync from approval
        from agents.quality_factual_gates import evaluate_channel_quality_gates

        blocked_id = evaluate_channel_quality_gates(
            channel_slug="nexus_cinema",
            made_for_kids=False,
            screenplay={"target_duration_seconds": 45, "disclosure": "AI cinema", "is_generic_fallback": False, "dialogue_lines": [{"text": "Hi"}]},
            models_used=["SG161222/RealVisXL_V4.0"],
            voice_ids_used=["hero_male"],
            actual_duration_seconds=45.4,
            execution_providers_used=["kaggle_free_notebook"],
            identity_audit=audit,
            lipsync_report={"is_neural_lipsync": True, "visibly_incorrect": True},
        )
        self.assertFalse(blocked_id["overall_passed"])
        self.assertFalse(blocked_id["public_publish_cleared"])
        self.assertFalse(blocked_id["checks"]["character_identity"]["passed"])
        self.assertFalse(blocked_id["checks"]["lipsync_quality"]["passed"])

        # 3. Selective repair & Instagram Reels clean prep (with Shorts-audio music-rights guard)
        c1 = self.storage_dir / "c1.mp4"
        c2 = self.storage_dir / "c2.mp4"
        rep_clip = self.storage_dir / "rep.mp4"
        for src, dst in [(ref_p, c1), (bad_p, c2), (good_p, rep_clip)]:
            subprocess.run(["ffmpeg", "-y", "-loop", "1", "-i", str(src), "-t", "1.0", "-c:v", "libx264", "-preset", "ultrafast", str(dst)], capture_output=True, check=True)
        rep_res = cm.selective_scene_repair([c1, c2], {2: rep_clip}, self.storage_dir / "repair_out", bad_p, good_p)
        self.assertEqual(rep_res["repaired_indices"], [2])
        self.assertTrue(Path(rep_res["repaired_video_path"]).exists())
        self.assertTrue(Path(rep_res["before_after_comparison_png"]).exists())

        chans = self.client.get("/api/channels").json()["channels"]
        ks = next(c for c in chans if c["slug"] == "knowledgestream_ai")
        ep1 = self.client.get(f"/api/channels/{ks['id']}/series").json()["episodes"][0]
        ig_bad = self.client.post(
            f"/api/episodes/{ep1['id']}/instagram-prepare?track_restriction=youtube_shorts_native_only",
            headers=self.admin_headers,
        ).json()
        self.assertEqual(ig_bad["status"], "blocked_music_rights")

    def test_checksum_bound_approval_invalidation_and_telugu_sync(self) -> None:
        import hashlib
        import json
        import subprocess
        from PIL import Image
        from engines.pro_video_editor import ProVideoEditor
        from publishing.localization_mla import sanitize_telugu_tts_text

        # 1. Telugu pronunciation sanitization converts Latin acronyms/names cleanly into Telugu script
        sanitized = sanitize_telugu_tts_text("NEXUS GPU Wonderwerk FTIR PNAS Dr. Kabir Meera")
        self.assertIn("నెక్సస్", sanitized)
        self.assertIn("జీపీయూ", sanitized)
        self.assertIn("వండర్\u200cవర్క్", sanitized)
        self.assertNotIn("Wonderwerk", sanitized)

        # 2. Speech-locked captions end cleanly near actual spoken speech duration rather than drifting over silent tail
        ed = ProVideoEditor()
        srt_p, _ = ed.build_speaker_aware_captions(
            dialogue_lines=[{"speaker_id": "narrator", "speaker_name": "Narrator", "text": "Short spoken test sentence."}],
            clip_durations=[5.0],
            width=1080,
            height=1920,
            output_dir=self.storage_dir / "cap_sync_test",
            speech_durations=[1.6],
        )
        srt_text = srt_p.read_text(encoding="utf-8")
        # 0.22s onset + 1.6s + 0.08s = 1.900s -> strictly before 2.1s, leaving ~3.0s intentional silence
        self.assertIn("00:00:00,220 --> 00:00:01,900", srt_text)

        # 3. Dashboard preview Cache-Control, defective blocking, checksum binding & auto-invalidation
        chans = self.client.get("/api/channels").json()["channels"]
        wh = next(c for c in chans if c["slug"] == "wildheart_stories")
        ep = self.client.get(f"/api/channels/{wh['id']}/series").json()["episodes"][0]

        ep_dir = self.storage_dir / "checksum_ep"
        ep_dir.mkdir(parents=True, exist_ok=True)
        vid = ep_dir / "pilot_master_1080x1920.mp4"
        png = ep_dir / "f.png"
        Image.new("RGB", (360, 640), (20, 80, 120)).save(png)
        subprocess.run(
            ["ffmpeg", "-y", "-loop", "1", "-i", str(png), "-t", "1.0", "-c:v", "libx264", "-preset", "ultrafast", str(vid)],
            capture_output=True, check=True,
        )
        v_sha = hashlib.sha256(vid.read_bytes()).hexdigest()
        te_dir = ep_dir / "localization" / "te"
        te_dir.mkdir(parents=True, exist_ok=True)
        te_m4a = te_dir / "audio_track_te_48k.m4a"
        te_m4a.write_bytes(b"initial-te-audio-bytes")

        with self.app.state.db_manager.SessionLocal() as db:
            from backend.db_models import SeriesEpisode
            row = db.get(SeriesEpisode, ep["id"])
            row.pilot_video_path = str(vid)
            row.pilot_video_sha256 = v_sha
            row.status = "NEEDS_REPAIR"
            row.quality_report_json = json.dumps({"overall_passed": False, "public_publish_cleared": False, "blockers": ["Face morph unresolved"]})
            db.commit()

        # Defective episode MUST be blocked from approval
        bad_app = self.client.post(
            f"/api/episodes/{ep['id']}/approve",
            json={"approved": True, "expected_video_sha256": v_sha},
        )
        self.assertEqual(bad_app.status_code, 400)
        self.assertIn("DEFECTIVE_EPISODE_BLOCKED", bad_app.json()["detail"])

        # Mark episode clean and test wrong checksum mismatch -> 409, then exact checksum -> 200
        with self.app.state.db_manager.SessionLocal() as db:
            from backend.db_models import SeriesEpisode
            row = db.get(SeriesEpisode, ep["id"])
            row.status = "PILOT_READY"
            row.quality_report_json = json.dumps({"overall_passed": True, "public_publish_cleared": True, "blockers": []})
            db.commit()

        stale_app = self.client.post(
            f"/api/episodes/{ep['id']}/approve",
            json={"approved": True, "expected_video_sha256": "0" * 64},
        )
        self.assertEqual(stale_app.status_code, 409)

        ok_app = self.client.post(
            f"/api/episodes/{ep['id']}/approve",
            json={"approved": True, "expected_video_sha256": v_sha},
        )
        self.assertEqual(ok_app.status_code, 200)
        self.assertEqual(ok_app.json()["approval_status"], "approved")
        self.assertTrue(ok_app.json()["media_checksums"]["approval_valid"])

        # Preview header prevents stale caching
        prev_res = self.client.get(f"/api/episodes/{ep['id']}/pilot/video")
        self.assertEqual(prev_res.status_code, 200)
        self.assertIn("no-store", prev_res.headers.get("cache-control", ""))

        # Mutate Telugu audio track -> approval MUST automatically invalidate on next read
        te_m4a.write_bytes(b"modified-te-audio-revision")
        eps_after_audio = self.client.get(f"/api/channels/{wh['id']}/series").json()["episodes"][0]
        self.assertEqual(eps_after_audio["approval_status"], "pending")
        self.assertIn("Audio or localized MLA tracks updated", eps_after_audio["approval_notes"] or "")

    def test_oauth_duplicate_binding_block_project_check_and_testing_expiry(self) -> None:
        import json
        from publishing.youtube_oauth_wizard import YouTubeOAuthWizard

        wiz = YouTubeOAuthWizard(self.app.state.settings)
        # 1. Project ID validation rejects wrong project and accepts nexus-ai-studio-516618
        bad_json = json.dumps({"installed": {"client_id": "cid", "client_secret": "csec", "project_id": "wrong-proj"}})
        with self.assertRaises(ValueError) as ctx_proj:
            wiz.validate_desktop_client_json(bad_json, expected_project_id="nexus-ai-studio-516618")
        self.assertIn("OAUTH_PROJECT_MISMATCH", str(ctx_proj.exception))

        ok_json = json.dumps({"installed": {"client_id": "cid", "client_secret": "csec", "project_id": "nexus-ai-studio-516618", "redirect_uris": ["http://localhost"]}})
        parsed = wiz.validate_desktop_client_json(ok_json, expected_project_id="nexus-ai-studio-516618")
        self.assertEqual(parsed["client_type"], "installed")

        # 2. Prevent duplicate channel binding and cross-channel name mixups across all 5 channels
        chans = self.client.get("/api/channels").json()["channels"]
        ks = next(c for c in chans if c["slug"] == "knowledgestream_ai")
        cine = next(c for c in chans if c["slug"] == "nexus_cinema")

        st_ks = wiz.start_authorization(
            channel=self._get_channel(ks["id"]),
            client_id="cid",
            client_secret="csec",
        )
        with self.app.state.db_manager.SessionLocal() as db:
            res_ks = wiz.complete_callback(
                db=db,
                code="code_ks",
                state=st_ks["state"],
                token_post_fn=lambda *_a, **_k: {"access_token": "acc_ks", "refresh_token": "ref_ks", "expires_in": 3600},
                channel_lookup_fn=lambda *_a, **_k: {"actual_channel_id": "UC_SHARED_DUP_TEST", "actual_channel_title": "KnowledgeStream AI"},
            )
            self.assertTrue(res_ks["connected"])

        st_cine = wiz.start_authorization(
            channel=self._get_channel(cine["id"]),
            client_id="cid",
            client_secret="csec",
        )
        with self.app.state.db_manager.SessionLocal() as db:
            with self.assertRaises(ValueError) as ctx_dup:
                wiz.complete_callback(
                    db=db,
                    code="code_cine",
                    state=st_cine["state"],
                    token_post_fn=lambda *_a, **_k: {"access_token": "acc_c", "refresh_token": "ref_c", "expires_in": 3600},
                    channel_lookup_fn=lambda *_a, **_k: {"actual_channel_id": "UC_SHARED_DUP_TEST", "actual_channel_title": "NEXUS Cinema"},
                )
            self.assertIn("DUPLICATE_CHANNEL_BINDING_BLOCKED", str(ctx_dup.exception))

        # 2b. Reject personal/unrelated channel title (e.g. 'Naveen Roman') before binding KnowledgeStream AI
        st_bad_name = wiz.start_authorization(
            channel=self._get_channel(cine["id"]),
            client_id="cid",
            client_secret="csec",
        )
        with self.app.state.db_manager.SessionLocal() as db:
            with self.assertRaises(ValueError) as ctx_name:
                wiz.complete_callback(
                    db=db,
                    code="code_bad_name",
                    state=st_bad_name["state"],
                    token_post_fn=lambda *_a, **_k: {"access_token": "acc_x", "refresh_token": "ref_x", "expires_in": 3600},
                    channel_lookup_fn=lambda *_a, **_k: {"actual_channel_id": "UC_PERSONAL_999", "actual_channel_title": "Naveen Roman"},
                )
            self.assertIn("PERSONAL_CHANNEL_BLOCKED", str(ctx_name.exception))
            self.assertIsNone(wiz.load_channel_credentials(self._get_channel(cine["id"])))

        # 2c. Reject handle mismatch for WildHeart Tales while accepting @WildHeartTales-f2j
        wh = next(c for c in chans if c["slug"] == "wildheart_stories")
        self.assertEqual(wh["name"], "WildHeart Tales")
        st_wh_bad = wiz.start_authorization(
            channel=self._get_channel(wh["id"]),
            client_id="cid",
            client_secret="csec",
        )
        with self.app.state.db_manager.SessionLocal() as db:
            with self.assertRaises(ValueError) as ctx_wh:
                wiz.complete_callback(
                    db=db,
                    code="code_wh_bad",
                    state=st_wh_bad["state"],
                    token_post_fn=lambda *_a, **_k: {"access_token": "acc_w", "refresh_token": "ref_w", "expires_in": 3600},
                    channel_lookup_fn=lambda *_a, **_k: {"actual_channel_id": "UC_WRONG_H", "actual_channel_title": "WildHeart Tales", "actual_channel_handle": "@WrongHandle"},
                )
            self.assertIn("CHANNEL_HANDLE_MISMATCH", str(ctx_wh.exception))

        # Verify NEXUS Cinema is paused cleanly by default while Beyond Reality is active without deleting any episodes
        nc = next(c for c in chans if c["slug"] == "nexus_cinema")
        br = next(c for c in chans if c["slug"] == "beyond_reality")
        self.assertFalse(nc["is_active"])
        self.assertTrue(nc["emergency_stopped"])
        self.assertFalse(nc["publishing_schedule"].get("scheduling_enabled", True))
        self.assertTrue(br["is_active"])
        self.assertTrue(br["publishing_schedule"].get("scheduling_enabled", False))
        plan_res = self.client.get("/api/scheduler/multi-channel/plan").json()
        self.assertTrue(any(d["channel_slug"] == "nexus_cinema" for d in plan_res["deferred_or_skipped"]))

        # 3. Testing-mode invalid_grant marks channel clearly without wiping client config
        def _expired_post(*_a, **_k):
            raise RuntimeError("invalid_grant: Token has been expired or revoked.")

        exp_res = wiz.refresh_channel_token(self._get_channel(ks["id"]), token_post_fn=_expired_post)
        self.assertFalse(exp_res["refreshed"])
        self.assertTrue(exp_res["testing_mode_expired"])
        self.assertEqual(exp_res["status"], "REAUTH_REQUIRED_TESTING_MODE_EXPIRED")

    def test_handle_fallback_cross_channel_episode_block_and_full_scheduler_prep(self) -> None:
        import json
        import subprocess
        from PIL import Image
        from backend.db_models import ChannelAnalyticsSnapshot, ChannelPublishJob, TrendSignal
        from publishing.multi_channel_youtube import MultiChannelYouTubeService
        from publishing.youtube_oauth_wizard import YouTubeOAuthWizard
        from scheduler.daemon import MultiChannelProductionScheduler

        # 1. Verify lookup_channel_identity resolves customUrl via id=... when mine=true omits handle
        class _FakeChannelsSvc:
            def list(self, **kwargs):
                class _Exec:
                    def __init__(self, kw):
                        self.kw = kw

                    def execute(self):
                        if self.kw.get("mine"):
                            return {"items": [{"id": "UC_ORIG_TEST", "snippet": {"title": "Origins Uncovered"}, "status": {"privacyStatus": "public"}}]}
                        if self.kw.get("id") == "UC_ORIG_TEST":
                            return {"items": [{"id": "UC_ORIG_TEST", "snippet": {"title": "Origins Uncovered", "customUrl": "@originsuncovered-v9l"}}]}
                        return {"items": []}

                return _Exec(kwargs)

        class _FakeYT:
            def channels(self):
                return _FakeChannelsSvc()

        ident = YouTubeOAuthWizard.lookup_channel_identity(_FakeYT(), expected_handle="@OriginsUncovered-v9l")
        self.assertEqual(ident["actual_channel_id"], "UC_ORIG_TEST")
        self.assertEqual(ident["actual_channel_handle"], "@originsuncovered-v9l")

        # 2. Verify cross-channel episode ownership, duplicate episode, and cross-channel hash guards
        chans = self.client.get("/api/channels").json()["channels"]
        wh = next(c for c in chans if c["slug"] == "wildheart_stories")
        cine = next(c for c in chans if c["slug"] == "nexus_cinema")
        ks = next(c for c in chans if c["slug"] == "knowledgestream_ai")
        wh_ep1 = self.client.get(f"/api/channels/{wh['id']}/series").json()["episodes"][0]

        dummy_vid = self.storage_dir / "ep_shared_test.mp4"
        dummy_vid.write_bytes(b"unique-test-video-bytes")
        svc = MultiChannelYouTubeService(self.app.state.settings)
        with self.app.state.db_manager.SessionLocal() as db:
            # 2a. Seed an already-uploaded private job for wh ep1
            db.add(
                ChannelPublishJob(
                    id="job-dup-wh",
                    channel_id=wh["id"],
                    episode_id=wh_ep1["id"],
                    target_channel_slug="wildheart_stories",
                    verified_channel_match=True,
                    privacy_status="private",
                    title="Existing Ep 1",
                    description="desc",
                    content_hash="hash-dup-001",
                    status="UPLOADED_PRIVATE",
                    external_video_id="yt_priv_001",
                )
            )
            db.commit()

            # Cross-channel attempt using WildHeart episode ID + hash on NEXUS Cinema MUST block all vectors
            ch_cine = db.get(self._channel_model(), cine["id"])
            bad_cross = svc.enqueue_channel_upload(
                db=db,
                channel=ch_cine,
                target_channel_slug="nexus_cinema",
                title="Cross channel test",
                description="desc",
                content_hash="hash-dup-001",
                video_path=str(dummy_vid),
                episode_id=wh_ep1["id"],
                licensing_cleared=True,
                human_approved=True,
            )
            self.assertEqual(bad_cross.status, "BLOCKED")
            self.assertIn("CROSS_CHANNEL_EPISODE_BLOCKED", bad_cross.blocker_reason or "")
            self.assertIn("CROSS_CHANNEL_DUPLICATE_CONTENT_HASH", bad_cross.blocker_reason or "")
            self.assertIn("DUPLICATE_EPISODE_UPLOAD_BLOCKED", bad_cross.blocker_reason or "")

            # 3. Verify 6-stage scheduler includes trend research, analytics feedback, MLA prep & publish_preparation.json
            db.add(
                TrendSignal(
                    id="trend-ks-1",
                    channel_id=ks["id"],
                    source_name="Hacker News Official Firebase API",
                    source_url="https://news.ycombinator.com/item?id=1",
                    category="topic",
                    topic="Local ONNX Inference on CPU",
                    suggested_idea="Benchmark local ONNX throughput safely.",
                    confidence_score=0.9,
                    priority_score=0.89,
                    feasibility_score=0.9,
                    is_live_verified=True,
                )
            )
            db.add(
                ChannelAnalyticsSnapshot(
                    id="snap-ks-1",
                    channel_id=ks["id"],
                    source="youtube_analytics_api",
                    views=120,
                    retention_pct=48.0,
                    is_verified_live=True,
                )
            )
            db.commit()

        ks_ep1 = self.client.get(f"/api/channels/{ks['id']}/series").json()["episodes"][0]
        ep_dir = self.storage_dir / "multi_channel" / "knowledgestream_ai" / f"ep_{ks_ep1['episode_number']:02d}"
        clips_dir = ep_dir / "clips"
        clips_dir.mkdir(parents=True, exist_ok=True)

        def _fast_clips(_ch, _ep, _sp, scene_jobs, _ep_dir):
            out = []
            for sj in scene_jobs:
                mp4 = clips_dir / f"prep_clip_{sj['scene_index']:02d}.mp4"
                png = clips_dir / f"prep_clip_{sj['scene_index']:02d}.png"
                sidx = int(sj["scene_index"])
                Image.new("RGB", (1080, 1920), (30 + sidx * 15, 60, 110)).save(png)
                subprocess.run(
                    ["ffmpeg", "-y", "-loop", "1", "-i", str(png), "-t", "5.04", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(mp4)],
                    capture_output=True, check=True, timeout=60,
                )
                out.append(mp4)
            return out

        sched = MultiChannelProductionScheduler(self.app.state.settings)
        with self.app.state.db_manager.SessionLocal() as db:
            res = sched.execute_cycle(db, force_channel_slug="knowledgestream_ai", clip_provider_fn=_fast_clips, refresh_live_signals=False)
        self.assertEqual(res["status"], "completed_for_human_review")
        self.assertEqual(
            res["pipeline_stages"],
            ["trend_research", "analytics_feedback", "episode_generation", "editing", "quality_checks", "publishing_preparation"],
        )
        self.assertEqual(res["trend_context"]["top_trend"]["topic"], "Local ONNX Inference on CPU")
        self.assertTrue(res["trend_context"]["analytics_connected"])
        self.assertIn("48.0%", res["trend_context"]["hook_directive"])
        prep = json.loads(Path(res["publishing_preparation"]["publish_preparation_path"]).read_text(encoding="utf-8"))
        self.assertFalse(prep["auto_publish_enabled"])
        self.assertTrue(prep["requires_human_approval"])
        self.assertEqual(prep["privacy_status"], "private")

    def _channel_model(self):
        from backend.db_models import ChannelProfile
        return ChannelProfile

    def _get_channel(self, channel_id: str):
        from backend.db_models import ChannelProfile
        with self.app.state.db_manager.SessionLocal() as db:
            ch = db.get(ChannelProfile, channel_id)
            db.expunge(ch)
            return ch

    def test_episodes_2_to_50_diversity_realism_statuses_and_wildheart_bible(self) -> None:
        import json
        from agents.channel_series_engine import MultiChannelSeriesManager
        from agents.dialogue_screenplay_engine import build_dialogue_screenplay
        from agents.intelligent_film_director import (
            check_template_repetition,
            evaluate_script_audience_readiness,
        )
        from agents.realism_inspector import RealismInspector
        from backend.db_models import ChannelProfile, SeriesBible, SeriesEpisode

        self.assertEqual(self.client.get("/api/channels").status_code, 200)
        mgr = MultiChannelSeriesManager()
        with self.app.state.db_manager.SessionLocal() as db:
            sync_res = mgr.sync_canonical_character_bibles_and_outlines(db)
            self.assertIn("updated_series", sync_res)
            self.assertGreaterEqual(sync_res["updated_series"], 0)

            # Verify canonical WildHeart character bible: Tiki (red squirrel + emerald neckerchief) & Leo (unspotted lion cub)
            wh_ch = db.query(ChannelProfile).filter_by(slug="wildheart_stories").first()
            wh_sr = db.query(SeriesBible).filter_by(channel_id=wh_ch.id).first()
            wh_chars = {c["id"]: c for c in json.loads(wh_sr.character_registry_json or "[]")}
            self.assertIn("tiki", wh_chars)
            self.assertIn("squirrel", wh_chars["tiki"]["species"].lower())
            self.assertIn("emerald", (wh_chars["tiki"].get("clothing", "") + " " + wh_chars["tiki"].get("accessories", "")).lower())
            self.assertIn("leo", wh_chars)
            self.assertIn("unspotted", (wh_chars["leo"].get("clothing", "") + " " + wh_chars["leo"].get("anatomy_invariants", "") + " " + wh_chars["leo"].get("appearance", "")).lower())

            # Verify Episodes 2-50 across all 4 active channels in EN + TE pass anti-repetition & readiness gates
            for slug in ("knowledgestream_ai", "nexus_cinema", "origins_uncovered", "wildheart_stories"):
                ch = db.query(ChannelProfile).filter_by(slug=slug).first()
                sr = db.query(SeriesBible).filter_by(channel_id=ch.id).first()
                chars = json.loads(sr.character_registry_json or "[]")
                locs = json.loads(sr.locations_json or "[]")
                eps = (
                    db.query(SeriesEpisode)
                    .filter(SeriesEpisode.channel_id == ch.id, SeriesEpisode.episode_number >= 2, SeriesEpisode.episode_number <= 50)
                    .order_by(SeriesEpisode.episode_number.asc())
                    .all()
                )
                self.assertEqual(len(eps), 49, f"Expected Ep 2-50 outlines for {slug}")
                for lang in ("en", "te"):
                    screenplays = [
                        build_dialogue_screenplay(
                            channel_slug=ch.slug,
                            channel_name=ch.name,
                            visual_style=ch.visual_style_default,
                            episode_title=ep.title,
                            premise=ep.summary,
                            characters=chars,
                            locations=locs,
                            target_duration_seconds=50,
                            language=lang,
                            use_live_llm=False,
                            seed_root=8100 + ep.episode_number,
                            episode_number=ep.episode_number,
                        )
                        for ep in eps
                    ]
                    rep = check_template_repetition(screenplays)
                    self.assertTrue(rep["anti_repetition_passed"], f"{slug} ({lang}) failed anti-repetition: {rep}")
                    if lang == "en":
                        for idx, sp_item in enumerate(screenplays):
                            prev = screenplays[:idx]
                            gate = evaluate_script_audience_readiness(sp_item, prev[-5:])
                            self.assertTrue(gate["ready_for_gpu"], f"{slug} Ep {idx + 2} readiness blockers: {gate['blockers']}")

        # Verify RealismInspector honest check_statuses (no false is_neural_lipsync, no fake 7.5 character score)
        dummy_dir = self.storage_dir / "inspector_honest_check"
        dummy_dir.mkdir(parents=True, exist_ok=True)
        dummy_mp4 = dummy_dir / "sample_master.mp4"
        import subprocess
        from PIL import Image
        png = dummy_dir / "frame.png"
        Image.new("RGB", (540, 960), (45, 75, 110)).save(png)
        subprocess.run(
            ["ffmpeg", "-y", "-loop", "1", "-i", str(png), "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "3.0", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-pix_fmt", "yuv420p", str(dummy_mp4)],
            capture_output=True, check=True, timeout=60,
        )
        fake_sp = {
            "dialogue_lines": [
                {"speaker": "Kabir", "voice_id": "kabir", "emotion": "tense", "text": "Look at this.", "speech_duration_seconds": 1.2, "slot_duration_seconds": 2.5},
            ],
            "scenes": [{"scene_number": 1}],
        }
        ins_cine = RealismInspector.inspect_episode_realism(
            channel_slug="nexus_cinema",
            episode_dir=dummy_dir,
            master_video_path=dummy_mp4,
            screenplay=fake_sp,
            models_used=["hexgrad/Kokoro-82M"],
            voice_ids_used=["kabir"],
            lipsync_report={"engine_used": "audio_timed_cutaway_no_neural_lipsync", "is_neural_lipsync": False},
        )
        self.assertEqual(ins_cine["check_statuses"]["lipsync_accuracy"], "failed")
        self.assertEqual(ins_cine["check_statuses"]["character_consistency"], "not_checked")
        self.assertLessEqual(ins_cine["dimension_scores"]["character_consistency"], 5.0)
        self.assertFalse(ins_cine["lipsync_status"]["is_neural_lipsync"])

        ins_ks = RealismInspector.inspect_episode_realism(
            channel_slug="knowledgestream_ai",
            episode_dir=dummy_dir,
            master_video_path=dummy_mp4,
            screenplay=fake_sp,
            models_used=["hexgrad/Kokoro-82M"],
            voice_ids_used=["host_male"],
            native_generation_resolution="1080x1920",
        )
        self.assertEqual(ins_ks["check_statuses"]["lipsync_accuracy"], "not_applicable")
        self.assertEqual(ins_ks["check_statuses"]["character_consistency"], "not_applicable")
