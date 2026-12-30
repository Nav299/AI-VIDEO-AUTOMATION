"""Verification tests for scene continuity, channel visual bibles, quality gates, and listening status."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from agents.dialogue_screenplay_engine import build_dialogue_screenplay
from agents.quality_factual_gates import evaluate_channel_quality_gates
from agents.realism_inspector import RealismInspector
from engines.character_consistency import CHANNEL_VISUAL_BIBLES, CharacterConsistencyManager, get_channel_visual_bible


class TestContinuityAndQualityUpgrade(unittest.TestCase):
    def test_five_channel_distinct_visual_bibles_and_no_sunlit_canopy_leak(self) -> None:
        slugs = ["knowledgestream_ai", "nexus_cinema", "origins_uncovered", "wildheart_stories", "beyond_reality"]
        directives = [CHANNEL_VISUAL_BIBLES[s]["style_directive"] for s in slugs]
        self.assertEqual(len(set(directives)), 5)

        sp_br = build_dialogue_screenplay(
            channel_slug="beyond_reality",
            channel_name="Beyond Reality Studio",
            visual_style="sci_fi",
            episode_title="What If Earth's Rotation Halved Gradually",
            premise="Orbital physics simulation",
            characters=[],
            locations=["Orbital Observatory Viewport"],
            target_duration_seconds=45,
            use_live_llm=False,
        )
        all_t2i = " ".join(sc["t2i_prompt"].lower() for sc in sp_br["scenes"])
        self.assertNotIn("dappled sunlit canopy", all_t2i)
        self.assertTrue(all(sc.get("continue_from_prev") for sc in sp_br["scenes"][1:]))

    def test_visual_reference_registry_persists_characters_environments_objects(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            mgr = CharacterConsistencyManager(Path(td))
            reg = mgr.register_visual_references(
                "beyond_reality",
                characters=[{"id": "nova", "name": "Commander Nova Lin", "clothing": "dark slate EVA suit"}],
                environments=["Orbital Observatory Viewport"],
                key_objects=["Earth Hologram Console"],
            )
            self.assertTrue(Path(reg["registry_path"]).exists())
            self.assertIn("nova", reg["characters"])
            self.assertIn("Orbital Observatory Viewport", reg["environments"])
            self.assertIn("Earth Hologram Console", reg["key_objects"])

    def test_continuity_audit_detects_abrupt_jump_and_passes_continuous_sequence(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            c1 = td_p / "c1.mp4"
            c2_bad = td_p / "c2_bad.mp4"
            c2_good = td_p / "c2_good.mp4"
            # Generate clips with genuine optical horizontal pan motion (`crop` over smooth gradient) + matching vs contrasting palettes
            subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "gradients=s=480x426:d=2.0:r=24:c0=#061024:c1=#164E63:seed=42:speed=0.08", "-vf", "crop=240:426:x='round(t*60)':y=0", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(c1)], check=True, capture_output=True)
            subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "gradients=s=480x426:d=2.0:r=24:c0=#FF4500:c1=#FFD700:seed=99:speed=0.08", "-vf", "crop=240:426:x='round(t*60)':y=0", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(c2_bad)], check=True, capture_output=True)
            subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "gradients=s=480x426:d=2.0:r=24:c0=#08142E:c1=#1E5F74:seed=42:speed=0.08", "-vf", "crop=240:426:x='round(t*60)':y=0", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(c2_good)], check=True, capture_output=True)

            bad_rep = CharacterConsistencyManager.audit_scene_continuity_sequence([c1, c2_bad], channel_slug="beyond_reality")
            self.assertFalse(bad_rep["passed"])
            self.assertIn(2, bad_rep["defective_scene_indices"])

            good_rep = CharacterConsistencyManager.audit_scene_continuity_sequence([c1, c2_good], channel_slug="beyond_reality")
            self.assertTrue(good_rep["passed"], f"Expected pass, got: {good_rep}")

            gate_fail = evaluate_channel_quality_gates(
                channel_slug="beyond_reality",
                made_for_kids=False,
                screenplay={"target_duration_seconds": 45, "disclosure": "Speculative", "dialogue_lines": [{"text": "Line 1"}, {"text": "Line 2"}, {"text": "Line 3"}, {"text": "Line 4"}], "scenes": []},
                models_used=["Lightricks/LTX-Video-0.9.5"],
                voice_ids_used=["scientist_female"],
                actual_duration_seconds=45.5,
                sources_provided=["NASA Reference"],
                continuity_audit=bad_rep,
            )
            self.assertFalse(gate_fail["overall_passed"])
            self.assertTrue(any("SCENE_CONTINUITY_DEFECT_BLOCKED" in b for b in gate_fail["blockers"]))

    def test_kaggle_ip_adapter_export_includes_prev_end_frame_chaining(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            res = CharacterConsistencyManager.export_ip_adapter_multi_angle_kaggle_package(
                package_dir=Path(td),
                channel_slug="beyond_reality",
                character_pack={"name": "Commander Nova Lin"},
                scenes=[{"scene_index": 1, "prompt": "orbital shot"}, {"scene_index": 2, "prompt": "bridge shot", "continue_from_prev": True}],
            )
            nb_txt = res["notebook"].read_text(encoding="utf-8")
            self.assertIn("StableDiffusionXLImg2ImgPipeline", nb_txt)
            self.assertIn("prev_end_img", nb_txt)


if __name__ == "__main__":
    unittest.main()
