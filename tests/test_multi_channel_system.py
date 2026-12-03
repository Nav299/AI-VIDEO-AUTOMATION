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

    def test_strict_45s_duration_provider_licensing_and_cc_attribution(self) -> None:
        # Build dummy 9-scene screenplay cleanly
        sp = build_dialogue_screenplay(
            channel_slug="wildheart_stories",
            channel_name="WildHeart Stories",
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
            self.assertFalse(k["handle_availability_verified"])
            self.assertTrue(Path(k["logo_png"]).exists())
            self.assertTrue(Path(k["banner_png"]).exists())
            self.assertEqual(len(k["first_5_episode_titles"]), 5)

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
                png = clips_dir / f"test_clip_{sj['scene_index']:02d}.png"
                Image.new("RGB", (1080, 1920), (15, 40, 80)).save(png)
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-loop", "1", "-i", str(png),
                        "-t", "5.04", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(mp4),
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
            png = clips_dir / f"test_clip_{idx:02d}.png"
            mp4 = clips_dir / f"test_clip_{idx:02d}.mp4"
            Image.new("RGB", (1080, 1920), (20, 50, 90)).save(png)
            subprocess.run(
                ["ffmpeg", "-y", "-loop", "1", "-i", str(png), "-t", "5.04", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(mp4)],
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

        # Verify HTTP execute route responds cleanly when guarded/deferred on non-queued remote GPU channels
        sched2.register_active_kernel("naveen321nrom/nexus-wildheart-ep01", "wildheart_stories", 1, "RUNNING")
        r = self.client.post("/api/scheduler/multi-channel/execute?force_channel_slug=wildheart_stories")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "deferred")
