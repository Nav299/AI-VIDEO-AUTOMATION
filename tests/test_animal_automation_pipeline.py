"""Zero-GPU tests for automated NEXUS Animal Channel production orchestrator."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from typing import Any, Dict

import numpy as np
from PIL import Image

from NEXUS_ANIMAL_CHANNEL.build_charref_comparison import (
    build_facial_contact_sheet,
    build_side_by_side_comparison,
    measure_character_pack,
)
from workflows.animal_production_orchestrator import (
    CHANNEL_PATHS,
    REQUIRED_CHARACTERS,
    REQUIRED_CHAR_VIEWS,
    CheckpointStore,
    assemble_clean_episode,
    build_zero_gpu_audio_bed,
    check_gpu_quota_preflight,
    compose_cinematic_shot_prompt,
    create_clean_thumbnail,
    generate_soft_srt,
    load_episode_shot_plan,
    parse_kaggle_quota,
    poll_and_handle_job,
    run_audio_quality_gate,
    run_visual_quality_gate,
    select_shot_techniques,
    sha256_file,
    submit_or_recover_kaggle_job,
    verify_charrefs_ready,
    write_episode_production_manifest,
)


class _FakeKaggleClient:
    def __init__(self, used_s: str = "0s", total_s: str = "21600s", status_map: Dict[str, Any] | None = None):
        self.used_s = used_s
        self.total_s = total_s
        self.status_map = status_map or {}
        self.pushes: list[str] = []
        self.downloads: list[tuple[str, str]] = []
        self.output_files: Dict[str, bytes] = {}

    def quota_view(self) -> str:
        return json.dumps({
            "quotaRefreshTime": "2027-01-02T00:00:00.000Z",
            "gpuQuota": {
                "timeUsed": self.used_s,
                "timeReserved": "0s",
                "totalTimeAllowed": self.total_s,
            },
        })

    def kernels_status(self, kernel_slug: str) -> Dict[str, Any]:
        return self.status_map.get(kernel_slug, {"status": "COMPLETE", "failureMessage": None})

    def kernels_push(self, folder: str) -> Dict[str, Any]:
        self.pushes.append(folder)
        return {"ref": folder, "versionNumber": 1}

    def kernels_output(self, kernel_slug: str, path: str) -> Any:
        self.downloads.append((kernel_slug, path))
        dest = Path(path)
        for rel, content in self.output_files.items():
            out = dest / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(content)
        return ([], "")


def _populate_char_packs(root: Path, approved: bool = True) -> Path:
    packs = root / "character_packs"
    for idx, cid in enumerate(REQUIRED_CHARACTERS):
        cdir = packs / cid
        cdir.mkdir(parents=True, exist_ok=True)
        hashes: Dict[str, str] = {}
        files = [f"{v}.png" for v in REQUIRED_CHAR_VIEWS] + ["turnaround_4angle_sheet.png"]
        for fidx, fname in enumerate(files):
            im = Image.new("RGB", (320, 480), ((40 * idx + 30) % 255, (60 * fidx + 50) % 255, 110))
            p = cdir / fname
            im.save(p)
            hashes[fname] = sha256_file(p)
        (cdir / "character_pack_manifest.json").write_text(
            json.dumps({
                "character_id": cid,
                "founder_approved": approved,
                "file_sha256": hashes,
            }),
            encoding="utf-8",
        )
    return packs


class TestAnimalAutomationPipeline(unittest.TestCase):
    def test_parse_real_and_malformed_kaggle_quota(self) -> None:
        q1 = parse_kaggle_quota('{"gpuQuota": {"timeUsed": "19375.105.0s", "timeReserved": "0s", "totalTimeAllowed": "21600s"}}')
        self.assertAlmostEqual(q1["used_seconds"], 19375.105, places=3)
        self.assertAlmostEqual(q1["remaining_seconds"], 2224.895, places=3)

        client = _FakeKaggleClient(used_s="21000s", total_s="21600s")
        pf = check_gpu_quota_preflight(client, required_gpu_seconds=700.0)
        self.assertFalse(pf["preflight_ok"])
        self.assertIn("Insufficient GPU quota", pf["blocker"])

        # Live Kaggle has 6h, but founder 3.00h cap already has 10,500s used -> only 300s left.
        rich_client = _FakeKaggleClient(used_s="0s", total_s="21600s")
        pf_founder = check_gpu_quota_preflight(
            rich_client, required_gpu_seconds=600.0, founder_budget_seconds=10800.0, founder_used_seconds=10500.0
        )
        self.assertFalse(pf_founder["preflight_ok"])
        self.assertEqual(pf_founder["effective_remaining_seconds"], 300.0)

    def test_charref_dependency_duplicate_guard_and_retry_limits(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ckpt = CheckpointStore(root / "checkpoint.json")
            pkg = root / "pkg"
            pkg.mkdir()
            client = _FakeKaggleClient(status_map={"u/shot1": {"status": "COMPLETE", "failureMessage": None}})

            # 1. Missing charrefs blocks submission
            res_missing = submit_or_recover_kaggle_job(
                client, pkg, "u/shot1", ckpt, required_gpu_seconds=600.0, char_packs_root=root / "empty_packs"
            )
            self.assertFalse(res_missing["submitted"])
            self.assertEqual(res_missing["status"], "BLOCKED_CHARREFS")

            # 2. Unapproved charrefs blocks submission
            packs = _populate_char_packs(root, approved=False)
            res_unapp = submit_or_recover_kaggle_job(
                client, pkg, "u/shot1", ckpt, required_gpu_seconds=600.0, char_packs_root=packs
            )
            self.assertFalse(res_unapp["submitted"])
            self.assertEqual(res_unapp["status"], "BLOCKED_CHARREFS")

            # 3. Approved charrefs passes and submits once
            packs = _populate_char_packs(root, approved=True)
            self.assertTrue(verify_charrefs_ready(packs, require_founder_approval=True)["ready"])
            res_ok = submit_or_recover_kaggle_job(
                client, pkg, "u/shot1", ckpt, required_gpu_seconds=600.0, char_packs_root=packs
            )
            self.assertTrue(res_ok["submitted"])
            self.assertEqual(len(client.pushes), 1)

            # 4. Duplicate submission is blocked while active
            res_dup = submit_or_recover_kaggle_job(
                client, pkg, "u/shot1", ckpt, required_gpu_seconds=600.0, char_packs_root=packs
            )
            self.assertFalse(res_dup["submitted"])
            self.assertEqual(res_dup["status"], "BLOCKED_DUPLICATE")

            # 5. Live QUEUED status blocks even if checkpoint was cleared
            ckpt.data["active_jobs"].clear()
            ckpt.save()
            client.status_map["u/shot1"] = {"status": "QUEUED", "failureMessage": None}
            res_live_dup = submit_or_recover_kaggle_job(
                client, pkg, "u/shot1", ckpt, required_gpu_seconds=600.0, char_packs_root=packs
            )
            self.assertFalse(res_live_dup["submitted"])
            self.assertEqual(res_live_dup["status"], "BLOCKED_DUPLICATE")

            # 6. Error retry tracking & limit enforcement
            client.status_map["u/shot1"] = {"status": "ERROR", "failureMessage": "OOM"}
            poll1 = poll_and_handle_job(client, "u/shot1", root / "out", ckpt, ["clip.mp4"], max_retries=2)
            self.assertEqual(poll1["status"], "ERROR")
            self.assertFalse(poll1["exhausted"])
            poll2 = poll_and_handle_job(client, "u/shot1", root / "out", ckpt, ["clip.mp4"], max_retries=2)
            self.assertTrue(poll2["exhausted"])
            res_retry_blk = submit_or_recover_kaggle_job(
                client, pkg, "u/shot1", ckpt, required_gpu_seconds=600.0, char_packs_root=packs, max_retries=2
            )
            self.assertFalse(res_retry_blk["submitted"])
            self.assertEqual(res_retry_blk["status"], "BLOCKED_RETRY_LIMIT")

    def test_cinematic_prompt_3_to_5_rule_and_continuity(self) -> None:
        studio_root = Path(r"C:\Users\navee\Desktop\NEXUS-AI-STUDIO")
        plan = load_episode_shot_plan(
            studio_root / "NEXUS_ANIMAL_CHANNEL" / "EDITING_MANIFEST.md",
            studio_root / "NEXUS_ANIMAL_CHANNEL" / "EPISODE_DIALOGUE_NARRATION.md",
            studio_root / "NEXUS_ANIMAL_CHANNEL" / "EPISODE_01_SCREENPLAY.md",
        )
        for shot in plan["shots"]:
            techs = shot["techniques_applied"]
            self.assertGreaterEqual(len(techs), 3, shot["shot_id"])
            self.assertLessEqual(len(techs), 5, shot["shot_id"])
            if shot["tear_active"]:
                self.assertIn("torn", shot["cinematic_prompt"].lower(), shot["shot_id"])
            if shot["shot_id"] == "S2-01":
                self.assertNotIn("slow_motion_emphasis", techs)
                self.assertNotIn("volumetric_light", techs)

        with self.assertRaises(ValueError):
            select_shot_techniques("S2-01", custom_techniques=["fur_anatomy", "cloth_dynamics"])
        with self.assertRaises(ValueError):
            select_shot_techniques(
                "S2-01",
                custom_techniques=[
                    "fur_anatomy", "cloth_dynamics", "object_physics",
                    "dof_bokeh", "volumetric_light", "slow_motion_emphasis",
                ],
            )
        spec = compose_cinematic_shot_prompt("S6-01", "Over-shoulder courtyard conversation", tear_active=True)
        self.assertIn("torn", spec["prompt"].lower())
        self.assertIn("humanoid human face", spec["negative_prompt"])

    def test_download_integrity_and_zero_gpu_assembly_and_qa_gates(self) -> None:
        studio_root = Path(r"C:\Users\navee\Desktop\NEXUS-AI-STUDIO")
        plan = load_episode_shot_plan(
            studio_root / "NEXUS_ANIMAL_CHANNEL" / "EDITING_MANIFEST.md",
            studio_root / "NEXUS_ANIMAL_CHANNEL" / "EPISODE_DIALOGUE_NARRATION.md",
            studio_root / "NEXUS_ANIMAL_CHANNEL" / "EPISODE_01_SCREENPLAY.md",
        )
        self.assertEqual(len(plan["shots"]), 11)
        self.assertEqual(plan["total_duration_s"], 57.0)
        self.assertEqual(len(plan["dialogue_cues"]), 7)
        self.assertFalse(plan["shots"][2]["tear_active"])  # S2-01
        self.assertTrue(plan["shots"][5]["tear_active"])   # S3-02

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            packs = _populate_char_packs(root, approved=True)
            cr = verify_charrefs_ready(packs, require_founder_approval=True)
            self.assertTrue(cr["ready"])

            # Create two real animated clips with moving shapes/noise (480x832 @ 16fps)
            clip_a = root / "clip_a.mp4"
            clip_b = root / "clip_b.mp4"
            for clip_p, color in [(clip_a, "testsrc2=size=480x832:rate=16"), (clip_b, "mandelbrot=size=480x832:rate=16")]:
                proc = subprocess.run(
                    ["ffmpeg", "-y", "-f", "lavfi", "-i", color, "-t", "3.2", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(clip_p)],
                    capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)

            # Frozen clip should FAIL visual quality gate
            frozen = root / "frozen.mp4"
            subprocess.run(
                ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=black:s=480x832:r=16", "-t", "3.0", "-c:v", "libx264", str(frozen)],
                capture_output=True, text=True, timeout=30, check=True,
            )
            self.assertFalse(run_visual_quality_gate(frozen)["passed"])

            # Silent audio should FAIL audio quality gate
            silent_wav = root / "silent.wav"
            with wave.open(str(silent_wav), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(22050)
                wf.writeframes(np.zeros(22050 * 3, dtype=np.int16).tobytes())
            self.assertFalse(run_audio_quality_gate(silent_wav)["passed"])

            # Build audio mix, assemble clean episode without burned subs, generate soft SRT + thumbnails
            audio_mix = build_zero_gpu_audio_bed(plan["dialogue_cues"], total_duration_s=6.0, output_dir=root / "audio")
            self.assertTrue(run_audio_quality_gate(audio_mix)["passed"])

            master_mp4 = root / "THE_LITTLE_HERO_TEST_MASTER.mp4"
            assemble_clean_episode(
                [(clip_a, 3.0), (clip_b, 3.0)],
                audio_mix,
                master_mp4,
                cinematic_grade=True,
                shot_grades=["warm_daylight", "dusk_cool"],
            )
            vis_qa = run_visual_quality_gate(master_mp4, min_width=1080, min_height=1920, min_duration_s=5.5)
            aud_qa = run_audio_quality_gate(master_mp4, min_duration_s=5.5)
            self.assertTrue(vis_qa["passed"], vis_qa)
            self.assertTrue(aud_qa["passed"], aud_qa)

            srt_path = generate_soft_srt(plan["dialogue_cues"][:2], root / "ep01.srt", max_end_s=6.0)
            self.assertIn("Amma:", srt_path.read_text(encoding="utf-8"))

            thumbs = create_clean_thumbnail(
                packs / "chintu" / "front.png",
                "A SON'S PROMISE",
                root / "thumb_1280x720.jpg",
                root / "thumb_1080x1920.jpg",
            )
            self.assertTrue(Path(thumbs["landscape_1280x720"]["path"]).exists())
            self.assertTrue(Path(thumbs["vertical_1080x1920"]["path"]).exists())

            manifest = write_episode_production_manifest(
                root / "production_manifest.json",
                episode_id="ep_01_test",
                channel_slug="nexus_cinema_little_hero",
                charrefs_verification=cr,
                shots=plan["shots"][:2],
                master_path=master_mp4,
                srt_path=srt_path,
                thumbnails=thumbs,
                visual_qa=vis_qa,
                audio_qa=aud_qa,
                gpu_seconds_used=0.0,
            )
            self.assertFalse(manifest["auto_publish_enabled"])
            self.assertTrue(manifest["founder_approval_required"])
            self.assertEqual(manifest["channel_root"], CHANNEL_PATHS["nexus_cinema_little_hero"])

            # Verify automatic download + SHA-256 check via fake Kaggle client
            ckpt = CheckpointStore(root / "ckpt.json")
            dl_client = _FakeKaggleClient(status_map={"u/ok": {"status": "COMPLETE", "failureMessage": None}})
            dl_client.output_files["manifest.json"] = b'{"ok": true}'
            dl_res = poll_and_handle_job(dl_client, "u/ok", root / "dl_out", ckpt, ["manifest.json"])
            self.assertTrue(dl_res["completed"])
            self.assertIn("manifest.json", dl_res["integrity"]["files"])

    def test_charref_comparison_and_v3_metrics(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            v3 = root / "v3"
            v4 = root / "v4"
            _populate_char_packs(v3, approved=False)
            _populate_char_packs(v4, approved=False)
            # Make v3 pack dir match expected direct layout (character_packs/<cid>)
            v3_packs = v3 / "character_packs"
            v4_packs = v4 / "character_packs"
            out_cmp = root / "cmp"
            res = build_side_by_side_comparison(v3_packs, v4_packs, out_cmp)
            self.assertTrue(Path(res["report_path"]).exists())
            for cid in REQUIRED_CHARACTERS:
                self.assertTrue(Path(res["sheets"][cid]).exists())
            f_sheet = build_facial_contact_sheet(v3_packs, out_cmp / "facial.png")
            self.assertTrue(f_sheet.exists())
            m = measure_character_pack(v3_packs)
            self.assertTrue(all(m[cid]["present"] for cid in REQUIRED_CHARACTERS))


if __name__ == "__main__":
    unittest.main()
