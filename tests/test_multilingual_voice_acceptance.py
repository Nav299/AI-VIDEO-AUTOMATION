"""Verification tests for multilingual voice quality, character identity, extensible languages & YouTube/Meta MLA APIs."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from backend.config import load_settings
from backend.database import DatabaseManager
from backend.db_models import ChannelProfile, ChannelPublishJob, SeriesBible, SeriesEpisode
from engines.human_voice_engine import analyze_audio_realism_metrics
from engines.multi_voice_audio import MultiSpeakerAudioEngine, resolve_character_voice_for_language, voice_inventory_status
from publishing.localization_mla import export_episode_localization_and_mla, sanitize_hindi_tts_text, sanitize_telugu_tts_text
from publishing.multi_channel_meta import MultiChannelMetaService
from publishing.multi_channel_youtube import MultiChannelYouTubeService


class TestMultilingualVoiceAcceptance(unittest.TestCase):
    def test_extensible_language_inventory_and_character_gender_routing(self) -> None:
        inv = voice_inventory_status()
        for req in ("en", "te", "hi", "es", "fr"):
            self.assertIn(req, inv["supported_languages"])
        for ext in ("ta", "kn", "ml", "ar"):
            self.assertIn(ext, inv["extensible_languages"])
            self.assertFalse(inv["extensible_languages"][ext]["installed"])

        # Hindi must preserve male vs female character identity across named characters
        k_hi, _, _ = resolve_character_voice_for_language("kabir", "hi")
        m_hi, _, _ = resolve_character_voice_for_language("meera", "hi")
        self.assertEqual(k_hi, "hindi_male")
        self.assertEqual(m_hi, "hindi_female")

        # Telugu must differentiate male/female/elder/youth instead of collapsing to 1 flat voice
        k_te, _, p_k = resolve_character_voice_for_language("kabir", "te")
        m_te, _, p_m = resolve_character_voice_for_language("meera", "te")
        r_te, _, p_r = resolve_character_voice_for_language("rajan", "te")
        self.assertNotEqual(k_te, m_te)
        self.assertNotEqual(m_te, r_te)
        self.assertGreater(p_m, p_k)
        self.assertLess(p_r, p_k)

    def test_hindi_and_telugu_sanitization_and_real_synthesis(self) -> None:
        hi_clean = sanitize_hindi_tts_text("[sigh] NEXUS AI & ONNX on GPU", preserve_stage_tags=False)
        self.assertNotIn("[", hi_clean)
        self.assertIn("नेक्सस", hi_clean)
        self.assertIn("ऑनिक्स", hi_clean)

        te_clean = sanitize_telugu_tts_text("[pause] Virtual Teacher & Codexa", preserve_stage_tags=False)
        self.assertNotIn("[", te_clean)
        self.assertIn("వర్చువల్ టీచర్", te_clean)
        self.assertIn("మరియు", te_clean)

        with tempfile.TemporaryDirectory() as td:
            eng = MultiSpeakerAudioEngine()
            for lg, vid, txt in [
                ("en", "hero_male", "Wait—why is your coffee still warm?"),
                ("hi", "kabir", "[sigh] रुकिए... आपकी कॉफ़ी अभी भी गर्म क्यों है?"),
                ("te", "meera", "పది నిమిషాల క్రితమే నేను వెనక్కి వచ్చాను."),
            ]:
                out = Path(td) / f"sample_{lg}.wav"
                res = eng.synthesize_line(txt, vid, "tense", 4.0, out, language=lg)
                self.assertTrue(out.exists())
                self.assertEqual(res["commercial_ok"], True)
                metrics = analyze_audio_realism_metrics(out)
                self.assertEqual(metrics["listening_clarity_grade"], "clear_human_grade")
                self.assertLessEqual(metrics["dead_digital_silence_ratio"], 0.12)

    def test_youtube_and_meta_multilingual_capability_reporting_and_captions(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            old_st = os.environ.get("NEXUS_STORAGE_DIR")
            old_db = os.environ.get("NEXUS_DATABASE_URL")
            os.environ["NEXUS_STORAGE_DIR"] = str(td_p / "storage")
            os.environ["NEXUS_DATABASE_URL"] = f"sqlite:///{(td_p / 't.db').as_posix()}"
            s = load_settings()
            dbm = DatabaseManager.from_settings(s)
            dbm.create_tables()
            try:
                with dbm.session() as db:
                    ch = ChannelProfile(
                        slug="nexus_cinema",
                        name="NEXUS Cinema",
                        niche="Short films",
                        tagline="Cinema",
                        credential_env_prefix="YT_NEXUS_CINEMA",
                        youtube_channel_ref="UCtmzkJd3iYgi3gQ6cPMeZ7g",
                    )
                    db.add(ch)
                    db.commit()
                    db.refresh(ch)

                    svc = MultiChannelYouTubeService(s)
                    cap = svc.inspect_multilingual_capabilities(ch)
                    self.assertTrue(cap["api_supported_multilingual_delivery"]["videos_localizations"])
                    self.assertTrue(cap["api_supported_multilingual_delivery"]["captions_insert_srt"])
                    self.assertFalse(cap["api_supported_multilingual_delivery"]["audio_tracks_insert"])

                    job = ChannelPublishJob(
                        channel_id=ch.id,
                        target_channel_slug="nexus_cinema",
                        title="Test Ep",
                        content_hash="abc123",
                        status="UPLOADED_PRIVATE",
                        external_video_id="vid_test_123",
                    )
                    db.add(job)
                    db.commit()
                    db.refresh(job)

                    srt_p = td_p / "hi.srt"
                    srt_p.write_text("1\n00:00:00,200 --> 00:00:02,000\nनमस्ते\n", encoding="utf-8")
                    called = {}

                    def _mock_post(url, **kw):
                        called["url"] = url
                        called.update(kw)
                        return {"id": "cap_1"}

                    res = svc.upload_video_captions(db, ch, job, "hi", srt_p, post_fn=_mock_post)
                    self.assertTrue(res["ok"])
                    self.assertEqual(called["language"], "hi")
                    self.assertEqual(called["video_id"], "vid_test_123")

                meta_cap = MultiChannelMetaService.inspect_meta_multilingual_capabilities()
                self.assertFalse(meta_cap["meta_graph_api_multilingual_audio_tracks"])
                self.assertFalse(meta_cap["meta_graph_api_ig_reels_srt_upload"])
                self.assertTrue(meta_cap["in_app_meta_ai_voice_translation_available"])
            finally:
                dbm.dispose()
                if old_st is None:
                    os.environ.pop("NEXUS_STORAGE_DIR", None)
                else:
                    os.environ["NEXUS_STORAGE_DIR"] = old_st
                if old_db is None:
                    os.environ.pop("NEXUS_DATABASE_URL", None)
                else:
                    os.environ["NEXUS_DATABASE_URL"] = old_db


if __name__ == "__main__":
    unittest.main()
