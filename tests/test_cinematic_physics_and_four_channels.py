"""Comprehensive regression tests for the 26-technique Cinematic Physics Engine and 4-channel operations."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.config import load_settings
from backend.database import DatabaseManager
from backend.db_models import ChannelProfile
from backend.main import create_app
from engines.blender_3d_engine import Blender3DProvider
from engines.cinematic_physics_director import (
    PhysicalSimulationSolvers,
    TECHNIQUE_CATALOG,
    classify_techniques_by_execution_layer,
    select_rendering_backend,
    select_shot_cinematic_techniques,
)
from engines.software_3d_renderer import Software3DRasterizerEngine
from scheduler.daemon import MultiChannelProductionScheduler
from workflows.founder_review_and_repairs import build_single_founder_review_dashboard


REQUIRED_26_TECHNIQUES = {
    "suspension_physics",
    "texture_mapping",
    "traffic_simulation",
    "emissive_lighting",
    "particle_systems",
    "volumetric_lighting",
    "fluid_simulation",
    "motion_blur",
    "subsurface_scattering",
    "inverse_kinematics",
    "cloth_simulation",
    "hair_and_fur_dynamics",
    "facial_micro_expressions",
    "secondary_motion",
    "muscle_deformation",
    "ray_tracing",
    "ambient_occlusion",
    "global_illumination",
    "depth_of_field_bokeh",
    "anamorphic_lens_flare",
    "chromatic_aberration",
    "film_grain",
    "rigid_body_dynamics",
    "soft_body_physics",
    "natural_handheld_camera_shake",
    "high_frame_rate_slow_motion",
}


class CinematicPhysicsAndFourChannelTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.storage_dir = Path(self.tmp_dir.name) / "storage"
        self.db_path = Path(self.tmp_dir.name) / "test_physics_4ch.db"
        self._old_storage = os.environ.get("NEXUS_STORAGE_DIR")
        self._old_db = os.environ.get("NEXUS_DATABASE_URL")
        os.environ["NEXUS_STORAGE_DIR"] = str(self.storage_dir)
        os.environ["NEXUS_DATABASE_URL"] = f"sqlite:///{self.db_path.as_posix()}"

        self.settings = load_settings()
        self.app = create_app(self.settings)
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

    def test_26_techniques_registered_and_3_to_5_shot_selection(self) -> None:
        self.assertEqual(set(TECHNIQUE_CATALOG.keys()), REQUIRED_26_TECHNIQUES)

        ks = select_shot_cinematic_techniques(
            channel_slug="knowledgestream_ai",
            scene_context="vehicle spring damper suspension rig over steel test bump",
            subject_movement="vertical suspension oscillation and rigid ball impact",
            environment="clean engineering physics studio",
            camera_distance="medium",
            narrative_requirements="explain Hooke law clearly without decorative clutter",
        )
        self.assertGreaterEqual(len(ks["selected_techniques"]), 3)
        self.assertLessEqual(len(ks["selected_techniques"]), 5)
        self.assertNotIn("anamorphic_lens_flare", ks["selected_techniques"])
        self.assertNotIn("film_grain", ks["selected_techniques"])
        self.assertIn("suspension_physics", ks["selected_techniques"])

        wh = select_shot_cinematic_techniques(
            channel_slug="wildheart_stories",
            scene_context="golden lion cub walking on four paws through cedar stream",
            subject_movement="quadruped stride with damp fur and tail sway",
            environment="sunlit cedar woodland brook",
            camera_distance="medium",
            narrative_requirements="natural wildlife storytelling",
        )
        self.assertGreaterEqual(len(wh["selected_techniques"]), 3)
        self.assertLessEqual(len(wh["selected_techniques"]), 5)
        self.assertTrue(
            {"hair_and_fur_dynamics", "muscle_deformation", "fluid_simulation", "volumetric_lighting"}
            & set(wh["selected_techniques"])
        )

        br = select_shot_cinematic_techniques(
            channel_slug="beyond_reality",
            scene_context="orbital ring habitat traffic convoy glowing plasma engines",
            subject_movement="spacecraft braking burn over glowing atmospheric storm",
            environment="low orbit sci-fi megastructure",
            camera_distance="wide",
            narrative_requirements="physically plausible futuristic physics",
        )
        self.assertGreaterEqual(len(br["selected_techniques"]), 3)
        self.assertLessEqual(len(br["selected_techniques"]), 5)

    def test_honest_execution_layer_classification_and_backend_selection(self) -> None:
        layers = classify_techniques_by_execution_layer(
            ["suspension_physics", "ray_tracing", "depth_of_field_bokeh", "hair_and_fur_dynamics"],
            rendering_backend="hybrid_software_3d_plus_opencv_ffmpeg",
        )["layers"]
        # Locally without GPU/Blender, DOF/grain are post-production, not fake neural prompt claims
        self.assertIn("suspension_physics", layers["physically_simulated"])
        self.assertIn("depth_of_field_bokeh", layers["post_production"])

        local_hw = {"cuda_available": False, "ram_gb": 13.8}
        b_local = select_rendering_backend(
            "knowledgestream_ai",
            {"needs_3d_physics": True, "is_educational_diagram": True},
            local_hw,
            blender_available=False,
            kaggle_gpu_available=False,
        )
        self.assertEqual(b_local["rendering_backend"], "hybrid_software_3d_plus_opencv_ffmpeg")

        b_blender = select_rendering_backend(
            "knowledgestream_ai",
            {"needs_3d_physics": True},
            local_hw,
            blender_available=True,
            kaggle_gpu_available=False,
        )
        self.assertEqual(b_blender["rendering_backend"], "blender_cycles_cpu")

    def test_real_cpu_physics_solvers_and_3d_rasterizer_and_blender_export(self) -> None:
        # 1. Verify mathematical physics solvers yield non-trivial physically valid outputs
        susp = PhysicalSimulationSolvers.solve_suspension_oscillation(num_frames=24, fps=24)
        self.assertEqual(len(susp), 24)
        self.assertNotEqual(susp[0]["displacement_m"], susp[19]["displacement_m"])

        bounce = PhysicalSimulationSolvers.solve_rigid_body_bounce(num_frames=24, fps=24)
        self.assertEqual(len(bounce), 24)
        self.assertTrue(all(step["y"] >= 0.0 for step in bounce))
        self.assertGreater(max(s["y"] for s in bounce) - min(s["y"] for s in bounce), 0.2)

        ik = PhysicalSimulationSolvers.solve_two_bone_ik((0.6, 0.4), l1=0.5, l2=0.5)
        self.assertEqual(set(ik.keys()), {"hip", "knee", "foot"})

        waves = [PhysicalSimulationSolvers.solve_fluid_wave_height(0.2, 0.1, t) for t in (0.0, 0.5)]
        self.assertNotEqual(waves[0], waves[1])

        p_frames = PhysicalSimulationSolvers.solve_particle_field(num_frames=12, num_particles=8)
        self.assertEqual(len(p_frames), 12)
        self.assertNotEqual(p_frames[0], p_frames[-1])

        traffic = PhysicalSimulationSolvers.solve_traffic_flow(num_frames=12, num_vehicles=3, fps=24)
        self.assertEqual(len(traffic), 12)
        self.assertEqual(len(traffic[0]), 3)

        # 2. Render fast CPU 3D MP4 & validate motion + evidence
        clip_out = self.storage_dir / "test_mech.mp4"
        res = Software3DRasterizerEngine().render_physics_channel_scene(
            output_mp4=clip_out,
            channel_slug="knowledgestream_ai",
            scene_mode="mechanical_rig",
            selected_techniques=["suspension_physics", "rigid_body_dynamics", "inverse_kinematics", "ambient_occlusion"],
            title_label="Test Rig",
            subtitle_label="IK + Rigid Body",
            duration_s=0.4,
            width=180,
            height=320,
            fps=8,
            seed=99,
        )
        self.assertTrue(clip_out.exists())
        self.assertGreater(clip_out.stat().st_size, 1000)
        self.assertGreater(res["technique_evidence"]["measured_motion_delta"], 0.1)
        self.assertTrue(res["technique_evidence"]["all_verified"])

        # 3. Verify Blender bpy script compiles cleanly with Geometry Nodes, Bullet, Cloth & Fluid
        script_p = self.storage_dir / "test_scene.py"
        Blender3DProvider().write_physics_scene_script(
            script_path=script_p,
            scene_spec={"scene_index": 1, "title": "Physics Rig", "total_frames": 24},
            output_mp4=self.storage_dir / "blender_out.mp4",
            selected_techniques=["suspension_physics", "rigid_body_dynamics", "cloth_simulation", "fluid_simulation", "volumetric_lighting"],
        )
        src = script_p.read_text(encoding="utf-8")
        compile(src, str(script_p), "exec")
        self.assertIn("GeometryNodeTree", src)
        self.assertIn("rigidbody", src)
        self.assertIn("CLOTH", src)
        self.assertIn("FLUID", src)

    def test_nexus_cinema_paused_and_isolated_from_four_active_channels(self) -> None:
        # Trigger channel seeding via API first cleanly
        resp = self.client.get("/api/channels")
        self.assertEqual(resp.status_code, 200)

        db_mgr = DatabaseManager.from_settings(self.settings)
        sched = MultiChannelProductionScheduler(self.settings)
        try:
            with db_mgr.session() as db:
                nexus = db.query(ChannelProfile).filter(ChannelProfile.slug == "nexus_cinema").first()
                self.assertIsNotNone(nexus)
                self.assertFalse(nexus.is_active)
                self.assertTrue(nexus.emergency_stopped)

                # Even if paused NEXUS Cinema had an old error or failure, the 4 active channels still plan cleanly
                nexus.episode_script_notes = "Simulated paused error benchmark"
                db.commit()

                plan = sched.plan_next_batch(db)
                planned_slugs = [p["channel_slug"] for p in plan["planned_next"]]
                skipped_reasons = {d["channel_slug"]: d["reason"] for d in plan["deferred_or_skipped"]}
                self.assertNotIn("nexus_cinema", planned_slugs)
                self.assertIn("nexus_cinema", skipped_reasons)
                self.assertIn("paused", skipped_reasons["nexus_cinema"].lower())
                for active_slug in ("knowledgestream_ai", "origins_uncovered", "wildheart_stories", "beyond_reality"):
                    ch_row = db.query(ChannelProfile).filter(ChannelProfile.slug == active_slug).first()
                    self.assertTrue(ch_row.is_active)
                    self.assertFalse(ch_row.emergency_stopped)

                forced = sched.execute_cycle(db, force_channel_slug="nexus_cinema")
                self.assertEqual(forced["status"], "skipped_channel_paused")
        finally:
            db_mgr.dispose()

    def test_founder_dashboard_generation_shows_four_active_and_nexus_paused(self) -> None:
        resp = self.client.get("/api/channels")
        self.assertEqual(resp.status_code, 200)
        res = build_single_founder_review_dashboard()
        dash_p = Path(res["dashboard_path"])
        self.assertTrue(dash_p.exists())
        text = dash_p.read_text(encoding="utf-8")
        self.assertIn("4 Active Channels", text)
        self.assertIn("TEMPORARILY PAUSED", text)
        self.assertIn("NEXUS_AUTO_PUBLISH_ENABLED=false", text)
        self.assertIn("KnowledgeStream AI", text)
        self.assertIn("WildHeart Tales", text)
        self.assertIn("Origins Uncovered", text)
        self.assertIn("Beyond Reality Studio", text)


if __name__ == "__main__":
    unittest.main()
