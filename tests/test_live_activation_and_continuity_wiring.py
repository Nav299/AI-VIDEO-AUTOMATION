"""Tests for live activation wiring, OAuth scope hygiene, and Beyond Reality V3 continuity preparation."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from publishing.youtube_oauth_wizard import YOUTUBE_OAUTH_SCOPES
from workflows.beyond_reality_v3_rebuild import build_beyond_reality_scene_specs
from workflows.free_notebooks import build_kaggle_480p_notebook


class TestLiveActivationAndContinuityWiring(unittest.TestCase):
    def test_youtube_oauth_scopes_standardized_without_redundancy(self) -> None:
        self.assertIn("https://www.googleapis.com/auth/youtube.force-ssl", YOUTUBE_OAUTH_SCOPES)
        self.assertIn("https://www.googleapis.com/auth/yt-analytics.readonly", YOUTUBE_OAUTH_SCOPES)
        # Google OAuth Verification flags requesting both youtube.upload and youtube.force-ssl together
        self.assertNotIn("https://www.googleapis.com/auth/youtube.upload", YOUTUBE_OAUTH_SCOPES)
        self.assertNotIn("https://www.googleapis.com/auth/youtube.readonly", YOUTUBE_OAUTH_SCOPES)

    def test_beyond_reality_v3_specs_target_scenes_3_4_6_with_science_and_motion(self) -> None:
        specs = build_beyond_reality_scene_specs()
        self.assertEqual([s["scene_index"] for s in specs], [3, 4, 6])
        for s in specs:
            self.assertTrue(s["continue_from_prev"])
            self.assertNotIn("gentle golden sunlight", s["prompt"].lower())
            self.assertIn("subject and environmental motion", s["motion_prompt"].lower())

        pkg_spec = Path("storage/multi_channel/beyond_reality/ep_01/continuity_repair_kaggle/ip_adapter_spec.json")
        if pkg_spec.exists():
            data = json.loads(pkg_spec.read_text(encoding="utf-8"))
            self.assertEqual([s["scene_index"] for s in data["scenes"]], [3, 4, 6])
            self.assertIn("3", data.get("prev_end_anchors_b64", {}))
            self.assertIn("6", data.get("prev_end_anchors_b64", {}))

    def test_free_notebook_includes_continuity_img2img_chaining(self) -> None:
        nb = build_kaggle_480p_notebook({
            "project_id": "test",
            "title": "Test",
            "model_id": "Lightricks/LTX-Video-0.9.5",
            "shots": [
                {"scene_number": 1, "t2i_reference_prompt": "a", "i2v_motion_prompt": "b"},
                {"scene_number": 2, "t2i_reference_prompt": "c", "i2v_motion_prompt": "d"},
            ],
        })
        src = "\n".join("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code")
        self.assertIn("StableDiffusionXLImg2ImgPipeline", src)
        self.assertIn("continue_from_prev", src)

    def test_ip_adapter_kaggle_notebook_has_no_undefined_names_or_syntax_errors(self) -> None:
        import ast
        import builtins

        nb_path = Path("storage/multi_channel/beyond_reality/ep_01/continuity_repair_kaggle/nexus_ip_adapter_consistent_v1.ipynb")
        if not nb_path.exists():
            return
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        code_src = "".join(nb["cells"][1]["source"])
        tree = ast.parse(code_src)
        defined = set(dir(builtins)) | {
            node.id for node in ast.walk(tree) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
        }
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                for alias in node.names:
                    defined.add((alias.asname or alias.name).split(".")[0])
            elif isinstance(node, ast.comprehension):
                for tgt in ast.walk(node.target):
                    if isinstance(tgt, ast.Name):
                        defined.add(tgt.id)
        used = {
            node.id for node in ast.walk(tree) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
        }
        self.assertEqual(sorted(used - defined), [])


if __name__ == "__main__":
    unittest.main()
