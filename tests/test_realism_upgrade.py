"""Tests for NEXUS AI Studio Human Realism & Cinematic Quality Upgrades."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from agents.intelligent_film_director import (
    CHANNEL_DIRECTOR_POLICIES,
    check_template_repetition,
    enrich_screenplay_with_director_intelligence,
)
from agents.music_director import MusicDirectorAgent
from agents.realism_inspector import REALISM_DIMENSIONS, RealismInspector
from backend.config import load_settings
from backend.main import create_app
from engines.audio_engines import ProceduralMusicEngine, ProceduralSFXEngine, read_wav_duration
from engines.human_voice_engine import (
    VOICE_ENGINE_EVALUATION_CATALOG,
    analyze_audio_realism_metrics,
    normalize_pronunciation,
    split_acting_clauses,
)
from engines.realism_composer import generate_knowledgestream_ui_card_plate, preserve_original_pilot_baseline


class RealismUpgradeTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp_dir.name)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_pronunciation_acting_clauses_and_commercial_voice_catalog(self) -> None:
        spoken = normalize_pronunciation("NEXUS AI UI and ONNX APIs at Wonderwerk Qesem.")
        self.assertIn("Necks-us", spoken)
        self.assertIn("on-icks", spoken)
        self.assertIn("Von-der-verk", spoken)

        clauses = split_acting_clauses("[sigh] Wait... why is your coffee still warm? [pause] Tell me.")
        self.assertGreaterEqual(len(clauses), 2)
        self.assertTrue(clauses[0]["pre_breath"])

        # F5-TTS (CC-BY-NC-4.0) MUST be marked non-commercial and excluded; Chatterbox/Kokoro MUST be cleared
        by_id = {x["engine_id"]: x for x in VOICE_ENGINE_EVALUATION_CATALOG}
        self.assertFalse(by_id["f5_tts_excluded"]["commercial_ok"])
        self.assertTrue(by_id["chatterbox_mit"]["commercial_ok"])
        self.assertTrue(by_id["chatterbox_turbo_mit"]["commercial_ok"])
        self.assertTrue(by_id["kokoro_82m_expressive"]["commercial_ok"])

    def test_license_matrix_allows_musetalk_chatterbox_and_blocks_f5(self) -> None:
        ok = MusicDirectorAgent.audit_project_licensing(
            models_used=["ResembleAI/chatterbox-turbo", "TMElyralab/MuseTalk", "Wan-AI/Wan2.2-TI2V-5B-Diffusers"],
            voice_ids_used=["host_male"],
        )
        self.assertTrue(ok["commercial_publish_cleared"], msg=str(ok))

        blocked = MusicDirectorAgent.audit_project_licensing(
            models_used=["SWivid/F5-TTS", "Wan-AI/Wan2.2-TI2V-5B-Diffusers"],
            voice_ids_used=["host_male"],
        )
        self.assertFalse(blocked["commercial_publish_cleared"])

    def test_emotion_aware_music_and_foley_sfx_synthesis(self) -> None:
        music_p = self.root / "emo.wav"
        m_art = ProceduralMusicEngine().generate_background_music("emotional_strings_piano", 4.0, music_p)
        self.assertTrue(music_p.exists())
        self.assertGreaterEqual(read_wav_duration(music_p), 3.9)
        self.assertTrue(m_art.commercial_use_allowed)

        for cue in ("rain_window", "footsteps", "door_latch", "cup_clink", "forest_birds", "keyboard_ui_click"):
            sp = self.root / f"{cue}.wav"
            s_art = ProceduralSFXEngine().generate_sfx(cue, 0.8, sp)
            self.assertTrue(sp.exists())
            self.assertGreater(sp.stat().st_size, 5000)
            metrics = analyze_audio_realism_metrics(sp)
            self.assertEqual(metrics["clipping_ratio"], 0.0)
            self.assertTrue(s_art.commercial_use_allowed)

    def test_intelligent_director_and_anti_repetition(self) -> None:
        sp = {"episode_title": "Ep 1", "cliffhanger": "Who left the key?", "scenes": [{} for _ in range(9)], "dialogue_lines": [{} for _ in range(9)]}
        out = enrich_screenplay_with_director_intelligence(
            sp,
            "origins_uncovered",
            [{"name": "Dr. Arjun", "voice_id": "host_male"}, {"name": "Nandini", "voice_id": "scientist_female"}],
        )
        self.assertTrue(out["director_upgraded"])
        self.assertIn("HISTORICAL RECONSTRUCTION", str(out["scenes"][0].get("reconstruction_label") or ""))
        rep = check_template_repetition([out])
        self.assertTrue(rep["anti_repetition_passed"])
        self.assertEqual(len(CHANNEL_DIRECTOR_POLICIES), 4)

    def test_realism_inspector_never_auto_approves_and_scores_12_dims(self) -> None:
        ep_dir = self.root / "ep_01"
        ep_dir.mkdir(parents=True, exist_ok=True)
        # Create dummy valid wav
        ProceduralMusicEngine().generate_background_music("warm", 3.0, ep_dir / "dialogue_full.wav")
        master = ep_dir / "pilot_master_1080x1920.mp4"
        master.write_bytes(b"0" * 1024)  # Missing real mp4 stream triggers honest defect without crash

        report = RealismInspector.inspect_episode_realism(
            channel_slug="nexus_cinema",
            episode_dir=ep_dir,
            master_video_path=master,
            screenplay={"dialogue_lines": [{"text": "[sigh] Hello...", "emotion": "vulnerable_tense"}]},
            models_used=["Wan-AI/Wan2.2-TI2V-5B-Diffusers"],
            voice_ids_used=["host_male"],
            lipsync_report={"is_neural_lipsync": False},
        )
        self.assertFalse(report["auto_approve_allowed"])
        self.assertTrue(report["human_approval_required"])
        self.assertEqual(set(report["dimension_scores"].keys()), set(REALISM_DIMENSIONS))
        self.assertTrue(report["resolution_disclosure"]["is_upscaled_from_lower_native"])
        self.assertTrue(any("lip-sync" in d.lower() for d in report["defects"]))

    def test_realism_router_overview_and_retry_budget(self) -> None:
        cfg = load_settings()
        from dataclasses import replace

        test_storage = self.root / "storage"
        test_storage.mkdir(parents=True, exist_ok=True)
        test_settings = replace(cfg, storage_dir=test_storage, database_url=f"sqlite:///{(self.root / 'test.db').as_posix()}")
        app = create_app(test_settings)
        with TestClient(app) as client:
            ov = client.get("/api/realism/overview")
            self.assertEqual(ov.status_code, 200)
            body = ov.json()
            self.assertEqual(body["expenditure_inr"], 0)
            self.assertFalse(body["beyond_reality_paused"])
            self.assertTrue(body["nexus_cinema_paused"])
            self.assertFalse(body["auto_publish_enabled"])
            self.assertGreaterEqual(len(body["voice_engines"]), 5)
        app.state.db_manager.engine.dispose()

    def test_baseline_preservation_and_ui_card_plate(self) -> None:
        ep_dir = self.root / "ep_01"
        ep_dir.mkdir(parents=True, exist_ok=True)
        orig_mp4 = ep_dir / "pilot_master_1080x1920.mp4"
        orig_wav = ep_dir / "mixed_master.wav"
        orig_mp4.write_bytes(b"BASELINE_MP4_BYTES")
        orig_wav.write_bytes(b"BASELINE_WAV_BYTES")

        pres = preserve_original_pilot_baseline(ep_dir)
        self.assertTrue(Path(pres["baseline_video_path"]).exists())
        self.assertEqual(Path(pres["baseline_video_path"]).read_bytes(), b"BASELINE_MP4_BYTES")
        self.assertTrue(Path(pres["baseline_mixed_wav_path"]).exists())

        card_png = self.root / "card.png"
        out_p = generate_knowledgestream_ui_card_plate(
            "voice_lab",
            "Why Robotic TTS Fails Viewer Retention",
            ["Line one benchmark", "Line two benchmark"],
            card_png,
        )
        self.assertTrue(out_p.exists())
        self.assertGreater(out_p.stat().st_size, 5000)
