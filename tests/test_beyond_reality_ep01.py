"""Zero-GPU verification tests for Beyond Reality Studio Episode 001 deliverables and producer spec."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path
from PIL import Image

from workflows.beyond_reality_ep01_producer import OUT_DIR, SCENES


def _parse_srt_time(ts: str) -> float:
    hh, mm, rest = ts.strip().split(":")
    ss, ms = rest.split(",")
    return int(hh) * 3600 + int(mm) * 60 + int(ss) + int(ms) / 1000.0


class TestBeyondRealityEp01(unittest.TestCase):
    def test_six_scene_spec_and_hypothetical_science_framing(self) -> None:
        self.assertEqual(len(SCENES), 6)
        combined = " ".join(s.narration.lower() for s in SCENES)
        self.assertIn("hypothetical", combined)
        self.assertIn("1,670", combined)
        self.assertIn("465", combined)
        self.assertIn("speed of sound", combined)
        self.assertIn("five seconds", combined)

    def test_rendered_deliverables_and_subtitle_timing(self) -> None:
        manifest_path = OUT_DIR / "production_manifest.json"
        self.assertTrue(manifest_path.exists(), f"Missing manifest: {manifest_path}")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        self.assertEqual(manifest["cost_inr"], 0)
        self.assertFalse(manifest["auto_publish_enabled"])
        self.assertEqual(len(manifest["scenes"]), 6)

        final_info = manifest["deliverables"]["final_mp4"]
        self.assertTrue(Path(final_info["path"]).exists())
        self.assertEqual(final_info["video"]["width"], 1080)
        self.assertEqual(final_info["video"]["height"], 1920)
        self.assertGreaterEqual(final_info["duration_s"], 55.0)
        self.assertLessEqual(final_info["duration_s"], 60.0)

        thumb_path = Path(manifest["deliverables"]["thumbnail_1280x720"]["path"])
        self.assertTrue(thumb_path.exists())
        with Image.open(thumb_path) as im:
            self.assertEqual(im.size, (1280, 720))

        yt_meta = json.loads((OUT_DIR / "youtube_metadata.json").read_text(encoding="utf-8"))
        self.assertFalse(yt_meta["auto_publish_enabled"])
        self.assertIn("hypothetical", yt_meta["hypothetical_disclaimer"].lower())
        self.assertTrue(yt_meta["contains_synthetic_media"])

        srt_text = (OUT_DIR / "subtitles.srt").read_text(encoding="utf-8")
        cues = re.findall(r"(\d{2}:\d{2}:\d{2},\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2},\d{3})", srt_text)
        self.assertGreaterEqual(len(cues), 12)
        prev_end = 0.0
        for s_ts, e_ts in cues:
            start_s = _parse_srt_time(s_ts)
            end_s = _parse_srt_time(e_ts)
            self.assertGreater(end_s, start_s)
            self.assertGreaterEqual(start_s + 1e-3, prev_end)
            self.assertLessEqual(end_s, final_info["duration_s"] + 0.1)
            prev_end = end_s


if __name__ == "__main__":
    unittest.main()
