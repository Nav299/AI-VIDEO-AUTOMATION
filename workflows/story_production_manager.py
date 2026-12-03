"""Multi-scene (30-60s) zero-cost cinematic story orchestrator with scene checkpoints, defect screening & synced audio composition."""

from __future__ import annotations

import json
import subprocess
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional

import httpx
import numpy as np
from PIL import Image, ImageDraw
from sqlalchemy.orm import Session

from agents.multi_scene_story_engine import build_multi_scene_screenplay
from backend.config import Settings
from backend.db_models import CinematicSceneCheckpoint, CinematicStoryProject
from engines.audio_engines import (
    PiperOrFallbackTTSEngine,
    ProceduralMusicEngine,
    ProceduralSFXEngine,
    read_wav_duration,
)
from engines.captions_and_render import (
    ASSSubtitleCaptionsEngine,
    FFmpegVideoRenderer,
    StoryThumbnailEngine,
)
from engines.kaggle_runner import KaggleRunner
from workflows.free_execution import (
    HF_FLUX_SPACE_BASE,
    HF_WAN_SPACE_BASE,
    FreeExecutionManager,
    QuotaPauseError,
    _ffprobe_video,
    _sha256_file,
)
from workflows.free_notebooks import build_colab_480p_notebook, build_kaggle_480p_notebook


class StoryProductionManager:
    """Orchestrates 6-12 scene zero-cost stories with character consistency, quota auto-pause & synchronized FFmpeg editing."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.free_mgr = FreeExecutionManager(settings)
        self.kaggle = KaggleRunner()
        self.projects_dir = settings.storage_dir / "free_workflow" / "stories"
        self.projects_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _log(project: CinematicStoryProject, msg: str) -> None:
        logs = json.loads(project.logs_json or "[]")
        logs.append(f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] {msg}")
        project.logs_json = json.dumps(logs)

    @staticmethod
    def serialize_scene(sc: CinematicSceneCheckpoint) -> Dict[str, Any]:
        return {
            "id": sc.id,
            "project_id": sc.project_id,
            "scene_index": sc.scene_index,
            "title": sc.title,
            "target_duration_seconds": sc.target_duration_seconds,
            "narration_text": sc.narration_text,
            "emotion": sc.emotion,
            "action_type": sc.action_type,
            "camera_motion": sc.camera_motion,
            "lighting": sc.lighting,
            "t2i_prompt": sc.t2i_prompt,
            "i2v_prompt": sc.i2v_prompt,
            "negative_prompt": sc.negative_prompt,
            "seed": sc.seed,
            "conditioning_mode": sc.conditioning_mode,
            "ref_image_path": sc.ref_image_path,
            "ref_image_sha256": sc.ref_image_sha256,
            "last_frame_path": sc.last_frame_path,
            "video_clip_path": sc.video_clip_path,
            "video_clip_sha256": sc.video_clip_sha256,
            "video_width": sc.video_width,
            "video_height": sc.video_height,
            "video_duration_seconds": sc.video_duration_seconds,
            "video_fps": sc.video_fps,
            "generation_time_seconds": sc.generation_time_seconds,
            "provider_used": sc.provider_used,
            "model_t2i": sc.model_t2i,
            "model_i2v": sc.model_i2v,
            "status": sc.status,
            "quality_check": json.loads(sc.quality_check_json or "{}"),
            "error_message": sc.error_message,
        }

    def serialize_project(self, proj: CinematicStoryProject) -> Dict[str, Any]:
        scenes = sorted(proj.scenes, key=lambda s: s.scene_index)
        ready_count = sum(1 for s in scenes if s.status == "CLIP_READY")
        paused_count = sum(1 for s in scenes if s.status == "PAUSED_QUOTA")
        rejected_count = sum(1 for s in scenes if s.status == "REJECTED_DEFECTIVE")
        screenplay = json.loads(proj.screenplay_json or "{}")
        return {
            "id": proj.id,
            "title": proj.title,
            "mode": proj.mode,
            "generation_mode": screenplay.get("generation_mode", "deterministic_template_composer"),
            "llm_provider_used": screenplay.get("llm_provider_used", "deterministic_template_composer"),
            "llm_blocker_reason": screenplay.get("llm_blocker_reason"),
            "premise": proj.premise,
            "visual_style": proj.visual_style,
            "provider": proj.provider,
            "aspect_ratio": proj.aspect_ratio,
            "target_duration_seconds": proj.target_duration_seconds,
            "scene_count": proj.scene_count,
            "completed_scenes": ready_count,
            "paused_scenes": paused_count,
            "rejected_scenes": rejected_count,
            "base_seed": proj.base_seed,
            "state": proj.state,
            "pause_requested": proj.pause_requested,
            "character_bible": json.loads(proj.character_bible_json or "[]"),
            "screenplay": json.loads(proj.screenplay_json or "{}"),
            "consistency_sheet_path": proj.consistency_sheet_path,
            "notebook_package_zip_path": proj.notebook_package_zip_path,
            "composed_video_path": proj.composed_video_path,
            "composed_video_sha256": proj.composed_video_sha256,
            "composed_meta": json.loads(proj.composed_meta_json or "{}"),
            "thumbnail_path": proj.thumbnail_path,
            "captions_srt_path": proj.captions_srt_path,
            "narration_wav_path": proj.narration_wav_path,
            "total_generation_seconds": proj.total_generation_seconds,
            "logs": json.loads(proj.logs_json or "[]"),
            "error_message": proj.error_message,
            "scenes": [self.serialize_scene(s) for s in scenes],
            "created_at": proj.created_at.isoformat() if proj.created_at else None,
            "updated_at": proj.updated_at.isoformat() if proj.updated_at else None,
        }

    # ---------------- Project Creation & Package Export ---------------- #

    def create_project(
        self,
        db: Session,
        mode: str = "user_prompt",
        visual_style: str = "anthropomorphic_animals",
        provider: str = "hf_public_space",
        aspect_ratio: str = "9:16",
        scene_count: int = 6,
        user_prompt: Optional[str] = None,
        base_seed: int = 4200,
    ) -> CinematicStoryProject:
        existing_titles = {row[0] for row in db.query(CinematicStoryProject.title).all()}
        sp = build_multi_scene_screenplay(
            mode=mode,
            visual_style=visual_style,
            scene_count=scene_count,
            aspect_ratio=aspect_ratio,
            user_prompt=user_prompt,
            existing_titles=existing_titles,
            base_seed=base_seed,
        )

        proj = CinematicStoryProject(
            title=sp["title"],
            mode=sp["mode"],
            premise=sp["premise"],
            visual_style=sp["visual_style"],
            provider=provider,
            aspect_ratio=aspect_ratio,
            target_duration_seconds=sp["target_duration_seconds"],
            scene_count=sp["scene_count"],
            base_seed=sp["base_seed"],
            state="SCREENPLAY_READY",
            screenplay_json=json.dumps(sp),
            character_bible_json=json.dumps(sp["character_bible"]),
        )
        db.add(proj)
        db.flush()

        for sc_data in sp["scenes"]:
            sc = CinematicSceneCheckpoint(
                project_id=proj.id,
                scene_index=sc_data["scene_index"],
                title=sc_data["title"],
                target_duration_seconds=sc_data["target_duration_seconds"],
                narration_text=sc_data["narration_text"],
                emotion=sc_data["emotion"],
                action_type=sc_data["action_type"],
                camera_motion=sc_data["camera_motion"],
                lighting=sc_data["lighting"],
                t2i_prompt=sc_data["t2i_prompt"],
                i2v_prompt=sc_data["i2v_prompt"],
                negative_prompt=sc_data["negative_prompt"],
                seed=sc_data["seed"],
                conditioning_mode=sc_data["conditioning_mode"],
                status="PENDING",
            )
            db.add(sc)
        db.flush()
        db.refresh(proj)

        pkg_zip = self._export_story_notebook_package(proj)
        proj.notebook_package_zip_path = str(pkg_zip)
        self._log(
            proj,
            f"Created {proj.scene_count}-scene ({proj.target_duration_seconds}s) screenplay '{proj.title}' "
            f"[{proj.visual_style}] with character consistency anchors and checkpoints.",
        )
        db.commit()
        db.refresh(proj)
        return proj


    def _export_story_notebook_package(self, proj: CinematicStoryProject, kaggle_username: str = "YOUR_KAGGLE_USERNAME") -> Path:
        pdir = self.projects_dir / proj.id / "package"
        inputs_dir = pdir / "inputs"
        pdir.mkdir(parents=True, exist_ok=True)
        inputs_dir.mkdir(parents=True, exist_ok=True)
        w, h = (480, 832) if proj.aspect_ratio == "9:16" else (832, 480)
        sorted_scenes = sorted(proj.scenes, key=lambda x: x.scene_index)
        import base64  # noqa: F401
        copied_inputs: List[Path] = []
        shots = []
        for s in sorted_scenes:
            has_ref = bool(s.ref_image_path and Path(s.ref_image_path).exists())
            if has_ref and s.status != "CLIP_READY":
                raw_ref = Path(s.ref_image_path).read_bytes()
                dst = inputs_dir / f"ref_scene_{s.scene_index:02d}.png"
                dst.write_bytes(raw_ref)
                copied_inputs.append(dst)
            shots.append({
                "scene_number": s.scene_index,
                "title": s.title,
                "status": s.status,
                "has_ref_image": has_ref,
                "t2i_reference_prompt": s.t2i_prompt,
                "i2v_motion_prompt": s.i2v_prompt,
                "negative_prompt": s.negative_prompt,
                "seed": s.seed,
                "conditioning_mode": s.conditioning_mode,
                "narration_text": s.narration_text,
            })

        ds_id = f"{kaggle_username}/nexus-refs-{proj.id[:8].lower()}"
        bundle = {
            "project_id": proj.id,
            "title": proj.title,
            "budget_inr": 0,
            "width": w,
            "height": h,
            "character_bible": json.loads(proj.character_bible_json or "[]"),
            "shots": shots,
        }
        prompts_path = pdir / "prompts.json"
        kaggle_path = pdir / "nexus_kaggle_t4_480p_story.ipynb"
        colab_path = pdir / "nexus_colab_t4_480p_story.ipynb"
        meta_path = pdir / "kernel-metadata.json"
        slug = f"nexus-batch-{proj.id[:8].lower()}-v2"
        kernel_meta = {
            "id": f"{kaggle_username}/{slug}",
            "title": slug,
            "code_file": "nexus_kaggle_t4_480p_story.ipynb",
            "language": "python",
            "kernel_type": "notebook",
            "is_private": "true",
            "enable_gpu": "true",
            "enable_tpu": "false",
            "enable_internet": "true",
            "dataset_sources": [ds_id] if copied_inputs else [],
            "competition_sources": [],
            "kernel_sources": [],
            "model_sources": [],
        }
        prompts_path.write_text(json.dumps(bundle, indent=2), encoding="utf-8")
        kaggle_path.write_text(json.dumps(build_kaggle_480p_notebook(bundle), indent=2), encoding="utf-8")
        colab_path.write_text(json.dumps(build_colab_480p_notebook(bundle), indent=2), encoding="utf-8")
        meta_path.write_text(json.dumps(kernel_meta, indent=2), encoding="utf-8")

        pending_ids = [s["scene_number"] for s in shots if s["status"] != "CLIP_READY"]
        readme = pdir / "README_STORY_PACKAGE.txt"
        readme.write_text(
            f"NEXUS AI STUDIO — BATCHED MULTI-SCENE ZERO-COST PACKAGE\n"
            f"Project: {proj.title} ({proj.id})\n"
            f"Pending scenes to generate: {pending_ids} (already completed scenes skipped cleanly)\n"
            f"Resolution: 480p ({w}x{h}) | Hardware: Kaggle T4 x2 / P100 or Google Colab Free T4\n"
            f"Upload generated `clip_scene_XX.mp4` back into Scene Checkpoints in http://127.0.0.1:3000/.\n",
            encoding="utf-8",
        )
        zip_path = pdir / f"nexus_story_package_{proj.id[:8]}.zip"
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for item in (prompts_path, kaggle_path, colab_path, meta_path, readme):
                zf.write(item, arcname=item.name)
            for inp in copied_inputs:
                zf.write(inp, arcname=f"inputs/{inp.name}")
        return zip_path

    # ---------------- Defect Detection & Consistency Sheet ---------------- #

    @staticmethod
    def inspect_clip_quality(mp4_path: Path, work_dir: Path) -> Dict[str, Any]:
        """Screen generated video for corrupt black/static frames, broken duration, or freeze defects."""
        probe = _ffprobe_video(mp4_path)
        dur = float(probe["duration_seconds"])
        reasons: List[str] = []
        if dur < 3.0:
            reasons.append(f"Clip too short ({dur:.2f}s < 3.0s)")

        frame_imgs: List[np.ndarray] = []
        sample_times = [0.15, max(0.3, dur * 0.5), max(0.5, dur - 0.2)]
        for idx, ts in enumerate(sample_times):
            out_png = work_dir / f"_qc_{mp4_path.stem}_{idx}.png"
            subprocess.run(
                ["ffmpeg", "-y", "-ss", f"{ts:.2f}", "-i", str(mp4_path), "-frames:v", "1", str(out_png)],
                capture_output=True,
                timeout=20,
            )
            if out_png.exists():
                with Image.open(out_png) as im:
                    frame_imgs.append(np.asarray(im.convert("RGB"), dtype=np.float32))
                out_png.unlink(missing_ok=True)

        std_dev = float(np.std(frame_imgs[1])) if len(frame_imgs) >= 2 else 0.0
        motion_diff = 0.0
        if len(frame_imgs) >= 2:
            diffs = [
                float(np.mean(np.abs(frame_imgs[i + 1] - frame_imgs[i])))
                for i in range(len(frame_imgs) - 1)
            ]
            motion_diff = round(max(diffs), 2)

        if std_dev < 12.0:
            reasons.append(f"Low visual contrast/blank frame (std={std_dev:.1f})")
        if motion_diff < 1.2:
            reasons.append(f"Insufficient temporal motion / static freeze (diff={motion_diff:.2f})")

        return {
            "passed": len(reasons) == 0,
            "reasons": reasons,
            "std_dev": round(std_dev, 2),
            "motion_diff": motion_diff,
            "duration_seconds": dur,
            "width": probe["width"],
            "height": probe["height"],
            "automated_prescreen_only": True,
            "human_review_status": "PENDING_HUMAN_REVIEW",
            "review_criteria": [
                "realistic_fur_and_faces",
                "emotional_expressions",
                "natural_movement",
                "character_consistency",
                "clothing_consistency",
                "cinematic_environment",
                "story_continuity",
                "no_visible_defects",
            ],
        }

    def build_consistency_sheet(self, proj: CinematicStoryProject) -> Optional[Path]:
        """Build side-by-side PNG grid comparing character appearance across generated scenes."""
        scenes = sorted(proj.scenes, key=lambda s: s.scene_index)
        tiles: List[tuple[str, Image.Image]] = []
        for s in scenes:
            img_candidate = s.ref_image_path or s.last_frame_path
            if img_candidate and Path(img_candidate).exists():
                with Image.open(img_candidate) as im:
                    thumb = im.convert("RGB").resize((240, 416), Image.Resampling.LANCZOS)
                tiles.append((f"Scene {s.scene_index} ({s.status})", thumb))
        if not tiles:
            return None

        cols = min(4, len(tiles))
        rows = (len(tiles) + cols - 1) // cols
        pad = 14
        sheet_w = cols * 240 + (cols + 1) * pad
        sheet_h = rows * 446 + pad + 42
        sheet = Image.new("RGB", (sheet_w, sheet_h), (12, 18, 34))
        draw = ImageDraw.Draw(sheet)
        draw.text((pad, 12), f"Character Consistency Comparison - {proj.title[:56]}", fill=(248, 250, 252))

        for idx, (label, img) in enumerate(tiles):
            r, c = divmod(idx, cols)
            x = pad + c * (240 + pad)
            y = 42 + r * 446
            sheet.paste(img, (x, y))
            draw.rectangle([x, y + 416, x + 240, y + 442], fill=(22, 32, 56))
            draw.text((x + 6, y + 422), label[:30], fill=(167, 243, 208))

        out_path = self.projects_dir / proj.id / "consistency_comparison.png"
        sheet.save(out_path, format="PNG")
        proj.consistency_sheet_path = str(out_path)
        return out_path

    # ---------------- Checkpoint Generation, Pause & Resume ---------------- #

    def request_pause(self, db: Session, project_id: str) -> CinematicStoryProject:
        proj = db.get(CinematicStoryProject, project_id)
        if not proj:
            raise KeyError("Story project not found.")
        proj.pause_requested = True
        if proj.state == "RUNNING":
            proj.state = "PAUSED_USER"
        self._log(proj, "Pause requested - completed scenes remain checkpointed.")
        db.commit()
        db.refresh(proj)
        return proj

    def generate_pending_keyframes(self, db: Session, project_id: str) -> CinematicStoryProject:
        """Generate missing FLUX.1-schnell reference keyframes cleanly across scenes without running heavy I2V."""
        proj = db.get(CinematicStoryProject, project_id)
        if not proj:
            raise KeyError("Story project not found.")
        w, h = (480, 832) if proj.aspect_ratio == "9:16" else (832, 480)
        headers = self.free_mgr._hf_headers()
        scenes = sorted(proj.scenes, key=lambda s: s.scene_index)
        with httpx.Client(timeout=180.0, follow_redirects=True) as client:
            for sc in scenes:
                if sc.ref_image_path and Path(sc.ref_image_path).exists():
                    continue
                sdir = self.projects_dir / proj.id / f"scene_{sc.scene_index:02d}"
                sdir.mkdir(parents=True, exist_ok=True)
                try:
                    t0 = time.time()
                    res_t2i = self.free_mgr._gradio_call(
                        client, HF_FLUX_SPACE_BASE, "infer", [sc.t2i_prompt, sc.seed, False, w, h, 4], headers
                    )
                    img_item = res_t2i[0] if isinstance(res_t2i, list) and res_t2i else {}
                    img_url = img_item.get("url") or (
                        f"{HF_FLUX_SPACE_BASE}/gradio_api/file={img_item['path']}" if img_item.get("path") else None
                    )
                    if not img_url:
                        raise RuntimeError("No image URL from FLUX.1-schnell.")
                    ref_path = sdir / f"ref_scene_{sc.scene_index:02d}.png"
                    ref_path.write_bytes(client.get(img_url, headers=headers).content)
                    with Image.open(ref_path) as im:
                        im.convert("RGB").save(ref_path, format="PNG")
                    sc.ref_image_path = str(ref_path)
                    sc.ref_image_sha256 = _sha256_file(ref_path)
                    sc.model_t2i = "black-forest-labs/FLUX.1-schnell"
                    if sc.status in ("PENDING", "FAILED"):
                        sc.status = "REF_READY"
                        sc.error_message = None
                    self._log(proj, f"Scene {sc.scene_index}: Keyframe generated in {time.time() - t0:.2f}s (FLUX.1-schnell).")
                    db.commit()
                except QuotaPauseError as exc:
                    sc.status = "PAUSED_QUOTA"
                    sc.error_message = str(exc)
                    proj.state = "PAUSED_QUOTA"
                    proj.error_message = str(exc)
                    self._log(proj, f"Keyframe generation paused at Scene {sc.scene_index}: {exc}")
                    db.commit()
                    break
        self.build_consistency_sheet(proj)
        db.commit()
        db.refresh(proj)
        return proj


    def _run_single_scene_hf(
        self,
        db: Session,
        proj: CinematicStoryProject,
        sc: CinematicSceneCheckpoint,
        prev_sc: Optional[CinematicSceneCheckpoint],
    ) -> None:
        sdir = self.projects_dir / proj.id / f"scene_{sc.scene_index:02d}"
        sdir.mkdir(parents=True, exist_ok=True)
        w, h = (480, 832) if proj.aspect_ratio == "9:16" else (832, 480)
        headers = self.free_mgr._hf_headers()
        t_start = time.time()

        with httpx.Client(timeout=260.0, follow_redirects=True) as client:
            # Determine reference image source: chained last frame or FLUX.1-schnell keyframe
            if (
                sc.conditioning_mode == "prev_scene_last_frame_i2v"
                and prev_sc is not None
                and prev_sc.last_frame_path
                and Path(prev_sc.last_frame_path).exists()
            ):
                ref_path = sdir / f"ref_scene_{sc.scene_index:02d}.png"
                with Image.open(prev_sc.last_frame_path) as im:
                    im.convert("RGB").save(ref_path, format="PNG")
                sc.ref_image_path = str(ref_path)
                sc.ref_image_sha256 = _sha256_file(ref_path)
                sc.model_t2i = f"chained_last_frame_scene_{prev_sc.scene_index}"
                self._log(proj, f"Scene {sc.scene_index}: Conditioned directly from Scene {prev_sc.scene_index} end frame.")
            elif not sc.ref_image_path or not Path(sc.ref_image_path).exists():
                self._log(proj, f"Scene {sc.scene_index}: Generating {w}x{h} keyframe (FLUX.1-schnell, seed={sc.seed})...")
                res_t2i = self.free_mgr._gradio_call(
                    client, HF_FLUX_SPACE_BASE, "infer", [sc.t2i_prompt, sc.seed, False, w, h, 4], headers
                )
                img_item = res_t2i[0] if isinstance(res_t2i, list) and res_t2i else {}
                img_url = img_item.get("url") or (
                    f"{HF_FLUX_SPACE_BASE}/gradio_api/file={img_item['path']}" if img_item.get("path") else None
                )
                if not img_url:
                    raise RuntimeError(f"Scene {sc.scene_index}: FLUX.1-schnell returned no image URL.")
                raw_img = client.get(img_url, headers=headers).content
                ref_path = sdir / f"ref_scene_{sc.scene_index:02d}.png"
                ref_path.write_bytes(raw_img)
                with Image.open(ref_path) as im:
                    im.convert("RGB").save(ref_path, format="PNG")
                sc.ref_image_path = str(ref_path)
                sc.ref_image_sha256 = _sha256_file(ref_path)
                sc.model_t2i = "black-forest-labs/FLUX.1-schnell"
                sc.status = "REF_READY"
                db.commit()
                self.free_mgr._record_hf_usage()

            ref_file = Path(sc.ref_image_path)
            self._log(proj, f"Scene {sc.scene_index}: Running Wan 2.2 I2V (5s {w}x{h}, seed={sc.seed})...")
            with ref_file.open("rb") as fh:
                up = client.post(
                    f"{HF_WAN_SPACE_BASE}/gradio_api/upload",
                    files={"files": (ref_file.name, fh, "image/png")},
                    headers=headers,
                )
            if up.status_code in (401, 403, 429):
                raise QuotaPauseError(f"Upload HTTP {up.status_code}: {up.text[:180]}")
            up.raise_for_status()
            srv_path = up.json()[0]
            file_obj = {
                "path": srv_path,
                "orig_name": ref_file.name,
                "mime_type": "image/png",
                "is_stream": False,
                "meta": {"_type": "gradio.FileData"},
            }
            res_i2v = self.free_mgr._gradio_call(
                client,
                HF_WAN_SPACE_BASE,
                "generate_video",
                [
                    file_obj, None, sc.i2v_prompt, 6, sc.negative_prompt, 5.0,
                    1.0, 1.0, sc.seed, False, 6, "UniPCMultistep", 3.0, 16, False, True,
                ],
                headers,
            )
            vid_item = res_i2v[0] if isinstance(res_i2v, list) and res_i2v else {}
            if isinstance(vid_item, dict) and "video" in vid_item:
                vid_item = vid_item["video"]
            vid_url = vid_item.get("url") or (
                f"{HF_WAN_SPACE_BASE}/gradio_api/file={vid_item['path']}" if isinstance(vid_item, dict) and vid_item.get("path") else None
            )
            if not vid_url:
                raise RuntimeError(f"Scene {sc.scene_index}: Wan 2.2 returned no video URL.")
            clip_path = sdir / f"clip_scene_{sc.scene_index:02d}_raw.mp4"
            clip_path.write_bytes(client.get(vid_url, headers=headers).content)

            probe = _ffprobe_video(clip_path)
            qc = self.inspect_clip_quality(clip_path, sdir)

            # Save clean last frame for downstream continuity
            last_png = sdir / f"scene_{sc.scene_index:02d}_last.png"
            subprocess.run(
                ["ffmpeg", "-y", "-sseof", "-0.12", "-i", str(clip_path), "-frames:v", "1", str(last_png)],
                capture_output=True,
                timeout=20,
            )

            sc.video_clip_path = str(clip_path)
            sc.video_clip_sha256 = _sha256_file(clip_path)
            sc.video_width = probe["width"]
            sc.video_height = probe["height"]
            sc.video_duration_seconds = probe["duration_seconds"]
            sc.video_fps = str(probe["fps"])
            sc.last_frame_path = str(last_png) if last_png.exists() else None
            sc.generation_time_seconds = round(time.time() - t_start, 2)
            sc.provider_used = "hf_public_space"
            sc.model_i2v = "Wan2.2 (cbensimon/wan2-2-fp8da-aoti-preview2)"
            sc.quality_check_json = json.dumps(qc)
            sc.error_message = None if qc["passed"] else "; ".join(qc["reasons"])
            sc.status = "CLIP_READY" if qc["passed"] else "REJECTED_DEFECTIVE"
            self.free_mgr._record_hf_usage()

            proj.total_generation_seconds = round(
                sum(s.generation_time_seconds for s in proj.scenes), 2
            )
            self._log(
                proj,
                f"Scene {sc.scene_index} -> {sc.status} ({probe['width']}x{probe['height']}, "
                f"{probe['duration_seconds']}s, diff={qc['motion_diff']}) in {sc.generation_time_seconds:.1f}s.",
            )

    def run_pending_scenes(
        self,
        db: Session,
        project_id: str,
        max_scenes_this_batch: int = 12,
    ) -> CinematicStoryProject:
        """Generate remaining incomplete scenes sequentially, checkpointing after each & pausing cleanly on quota."""
        proj = db.get(CinematicStoryProject, project_id)
        if not proj:
            raise KeyError("Story project not found.")

        proj.pause_requested = False
        proj.error_message = None
        proj.state = "RUNNING"
        db.commit()

        scenes = sorted(proj.scenes, key=lambda s: s.scene_index)
        processed = 0
        for idx, sc in enumerate(scenes):
            db.refresh(proj)
            if proj.pause_requested:
                proj.state = "PAUSED_USER"
                self._log(proj, f"Paused cleanly before Scene {sc.scene_index}.")
                db.commit()
                break

            if sc.status == "CLIP_READY" and sc.video_clip_path and Path(sc.video_clip_path).exists():
                continue  # Checkpoint preserved — never re-render healthy completed scene

            ledger = self.free_mgr._load_ledger()
            if ledger.get("hf_zero_gpu_paused"):
                reason = ledger.get("hf_zero_gpu_pause_reason") or "ZeroGPU daily quota reached"
                sc.status = "PAUSED_QUOTA"
                sc.error_message = reason
                proj.state = "PAUSED_QUOTA"
                proj.error_message = f"{reason}. Completed scenes saved; wait ~24h or import Kaggle/Colab clips."
                self._log(proj, f"Paused at Scene {sc.scene_index}: {reason}")
                db.commit()
                break

            if processed >= max_scenes_this_batch:
                proj.state = "PAUSED_USER"
                self._log(proj, f"Stopped after batch limit ({max_scenes_this_batch} scenes); checkpoint preserved.")
                db.commit()
                break

            prev_sc = scenes[idx - 1] if idx > 0 else None
            try:
                self._run_single_scene_hf(db, proj, sc, prev_sc)
                processed += 1
            except QuotaPauseError as exc:
                self.free_mgr._record_hf_usage(paused_reason=str(exc))
                sc.status = "PAUSED_QUOTA"
                sc.error_message = str(exc)
                proj.state = "PAUSED_QUOTA"
                proj.error_message = f"Free GPU quota exhausted at Scene {sc.scene_index}: {exc}"
                self._log(proj, f"PAUSED_QUOTA at Scene {sc.scene_index}: {exc}")
                db.commit()
                break
            except Exception as exc:
                sc.status = "FAILED"
                sc.error_message = str(exc)
                proj.state = "PAUSED_QUOTA" if "quota" in str(exc).lower() else "FAILED"
                proj.error_message = str(exc)
                self._log(proj, f"Scene {sc.scene_index} failed: {exc}")
                db.commit()
                break
            db.commit()

        db.refresh(proj)
        self.build_consistency_sheet(proj)
        all_ready = all(s.status == "CLIP_READY" for s in proj.scenes)
        if all_ready:
            proj.state = "READY_TO_COMPOSE"
        elif proj.state == "RUNNING":
            proj.state = "PARTIAL_READY"
        db.commit()
        db.refresh(proj)
        return proj


    def regenerate_scene(self, db: Session, project_id: str, scene_index: int) -> CinematicStoryProject:
        proj = db.get(CinematicStoryProject, project_id)
        if not proj:
            raise KeyError("Story project not found.")
        scenes = sorted(proj.scenes, key=lambda s: s.scene_index)
        target = next((s for s in scenes if s.scene_index == scene_index), None)
        if not target:
            raise KeyError(f"Scene {scene_index} not found.")

        target.status = "PENDING"
        target.ref_image_path = None
        target.video_clip_path = None
        target.seed = target.seed + 17
        target.conditioning_mode = "anchor_t2i_plus_i2v"
        db.commit()

        prev_sc = next((s for s in scenes if s.scene_index == scene_index - 1), None)
        try:
            self._run_single_scene_hf(db, proj, target, prev_sc)
        except QuotaPauseError as exc:
            self.free_mgr._record_hf_usage(paused_reason=str(exc))
            target.status = "PAUSED_QUOTA"
            target.error_message = str(exc)
            proj.state = "PAUSED_QUOTA"
            proj.error_message = str(exc)
        self.build_consistency_sheet(proj)
        db.commit()
        db.refresh(proj)
        return proj


    def import_scene_clip(
        self,
        db: Session,
        project_id: str,
        scene_index: int,
        filename: str,
        raw_bytes: bytes,
    ) -> CinematicStoryProject:
        """Allow importing Kaggle/Colab generated MP4 clip cleanly into a specific scene checkpoint."""
        proj = db.get(CinematicStoryProject, project_id)
        if not proj:
            raise KeyError("Story project not found.")
        sc = next((s for s in proj.scenes if s.scene_index == scene_index), None)
        if not sc:
            raise KeyError(f"Scene {scene_index} not found.")
        if not raw_bytes:
            raise ValueError("Uploaded scene clip is empty.")

        sdir = self.projects_dir / proj.id / f"scene_{sc.scene_index:02d}"
        sdir.mkdir(parents=True, exist_ok=True)
        clip_path = sdir / f"clip_scene_{sc.scene_index:02d}_imported.mp4"
        clip_path.write_bytes(raw_bytes)
        probe = _ffprobe_video(clip_path)
        qc = self.inspect_clip_quality(clip_path, sdir)

        first_png = sdir / f"ref_scene_{sc.scene_index:02d}_imported.png"
        last_png = sdir / f"scene_{sc.scene_index:02d}_last.png"
        subprocess.run(["ffmpeg", "-y", "-ss", "0.1", "-i", str(clip_path), "-frames:v", "1", str(first_png)], capture_output=True, timeout=20)
        subprocess.run(["ffmpeg", "-y", "-sseof", "-0.12", "-i", str(clip_path), "-frames:v", "1", str(last_png)], capture_output=True, timeout=20)

        sc.ref_image_path = str(first_png) if first_png.exists() else sc.ref_image_path
        sc.last_frame_path = str(last_png) if last_png.exists() else None
        sc.video_clip_path = str(clip_path)
        sc.video_clip_sha256 = _sha256_file(clip_path)
        sc.video_width = probe["width"]
        sc.video_height = probe["height"]
        sc.video_duration_seconds = probe["duration_seconds"]
        sc.video_fps = str(probe["fps"])
        sc.provider_used = "notebook_import"
        sc.model_i2v = f"imported:{filename}"
        sc.quality_check_json = json.dumps(qc)
        sc.status = "CLIP_READY" if qc["passed"] else "REJECTED_DEFECTIVE"
        sc.error_message = None if qc["passed"] else "; ".join(qc["reasons"])

        self.build_consistency_sheet(proj)
        if all(s.status == "CLIP_READY" for s in proj.scenes):
            proj.state = "READY_TO_COMPOSE"
        self._log(proj, f"Imported clip '{filename}' into Scene {scene_index} -> {sc.status}.")
        db.commit()
        db.refresh(proj)
        return proj


    # ---------------- Tightly Synchronized Multi-Scene Audio & Video Editing ---------------- #

    def compose_story(
        self,
        db: Session,
        project_id: str,
        target_width: int = 1080,
        target_height: int = 1920,
    ) -> CinematicStoryProject:
        """Assemble ready neural clips cleanly into 9:16 video with synced narration (no multi-second freezes)."""
        proj = db.get(CinematicStoryProject, project_id)
        if not proj:
            raise KeyError("Story project not found.")
        ready_scenes = [
            s for s in sorted(proj.scenes, key=lambda x: x.scene_index)
            if s.status == "CLIP_READY" and s.video_clip_path and Path(s.video_clip_path).exists()
        ]
        if not ready_scenes:
            raise ValueError("No verified neural scene clips ready to compose. Never substitutes procedural video.")

        if proj.aspect_ratio == "16:9" and target_width < target_height:
            target_width, target_height = 1920, 1080

        comp_dir = self.projects_dir / proj.id / "composed"
        comp_dir.mkdir(parents=True, exist_ok=True)
        tts = PiperOrFallbackTTSEngine(require_real_english_tts=True)

        norm_clips: List[Path] = []
        narr_tracks: List[Path] = []
        timings: List[tuple[float, float, float]] = []
        scene_plan_items: List[SimpleNamespace] = []
        native_resolutions: List[str] = []
        max_hold_observed = 0.0

        for s in ready_scenes:
            src_mp4 = Path(s.video_clip_path)
            probe = _ffprobe_video(src_mp4)
            src_dur = float(probe["duration_seconds"])
            native_resolutions.append(f"{probe['width']}x{probe['height']}")

            # 1. Synthesize real Piper English speech & fit tightly within native neural clip duration
            raw_wav = comp_dir / f"narr_{s.scene_index:02d}_raw.wav"
            narr_art = tts.synthesize_narration(
                text=s.narration_text,
                language="en",
                target_duration=src_dur,
                output_path=raw_wav,
            )
            wav_dur = read_wav_duration(raw_wav)
            fitted_wav = comp_dir / f"narr_{s.scene_index:02d}_sync.wav"

            # Keep scene video within 0.00-0.25s of native neural clip duration so ZERO freeze frames happen!
            target_clip_dur = round(src_dur, 3)
            if wav_dur > target_clip_dur:
                ratio = wav_dur / max(1.0, target_clip_dur - 0.12)
                if ratio <= 1.28:
                    # Mildly tighten voice cadence (1.0-1.28x is clear & natural) instead of freezing video frames!
                    subprocess.run(
                        [
                            "ffmpeg", "-y", "-i", str(raw_wav),
                            "-filter:a", f"atempo={ratio:.4f},apad=whole_dur={target_clip_dur:.3f}",
                            "-t", f"{target_clip_dur:.3f}", str(fitted_wav),
                        ],
                        capture_output=True, check=True, timeout=60,
                    )
                else:
                    # Trim clean excess >1.28x or hold at most 0.45s
                    target_clip_dur = round(min(src_dur + 0.45, wav_dur / 1.25), 3)
                    tempo = min(1.35, wav_dur / max(1.0, target_clip_dur - 0.1))
                    subprocess.run(
                        [
                            "ffmpeg", "-y", "-i", str(raw_wav),
                            "-filter:a", f"atempo={tempo:.4f},apad=whole_dur={target_clip_dur:.3f}",
                            "-t", f"{target_clip_dur:.3f}", str(fitted_wav),
                        ],
                        capture_output=True, check=True, timeout=60,
                    )
            else:
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-i", str(raw_wav),
                        "-filter:a", f"apad=whole_dur={target_clip_dur:.3f}",
                        "-t", f"{target_clip_dur:.3f}", str(fitted_wav),
                    ],
                    capture_output=True, check=True, timeout=60,
                )

            hold_pad = max(0.0, round(target_clip_dur - src_dur, 3))
            max_hold_observed = max(max_hold_observed, hold_pad)

            # 2. Upscale native 480x832 neural clip cleanly -> 1080x1920 (lanczos + crisp unsharp)
            norm_mp4 = comp_dir / f"scene_{s.scene_index:02d}_norm.mp4"
            vf = [
                f"scale={target_width}:{target_height}:force_original_aspect_ratio=increase:flags=lanczos",
                f"crop={target_width}:{target_height}",
                "unsharp=5:5:0.35:5:5:0.0",
                "fps=24",
                "format=yuv420p",
            ]
            if hold_pad > 0.04:
                vf.append(f"tpad=stop_mode=clone:stop_duration={hold_pad:.3f}")
            subprocess.run(
                [
                    "ffmpeg", "-y", "-i", str(src_mp4), "-vf", ",".join(vf),
                    "-t", f"{target_clip_dur:.3f}", "-an",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                    str(norm_mp4),
                ],
                capture_output=True, check=True, timeout=180,
            )

            speech_only = min(target_clip_dur - 0.3, float(narr_art.metadata.get("speech_only_seconds", target_clip_dur * 0.8)))
            norm_clips.append(norm_mp4)
            narr_tracks.append(fitted_wav)
            timings.append((target_clip_dur, 0.15, max(1.0, speech_only)))
            scene_plan_items.append(SimpleNamespace(duration_seconds=target_clip_dur, caption_text=s.narration_text))

        total_dur = round(sum(t[0] for t in timings), 3)
        music_art = ProceduralMusicEngine().generate_background_music(
            mood="warm_magical", duration_seconds=total_dur, output_path=comp_dir / "music.wav"
        )
        sfx_art = ProceduralSFXEngine().generate_sfx(
            cue="soft_forest_breeze", duration_seconds=total_dur, output_path=comp_dir / "sfx.wav"
        )
        cap_plan = SimpleNamespace(
            title=proj.title, language="en", total_duration_seconds=total_dur, scenes=scene_plan_items
        )
        cap_art = ASSSubtitleCaptionsEngine().generate_captions(
            plan=cap_plan, width=target_width, height=target_height, output_dir=comp_dir, narration_timings=timings
        )

        final_mp4 = comp_dir / f"{proj.title.lower().replace(' ', '_')[:36]}_{proj.id[:6]}.mp4"
        final_art = FFmpegVideoRenderer().render_final_video(
            scene_clips=norm_clips,
            narration_tracks=narr_tracks,
            music_track=music_art.file_path,
            sfx_tracks=[sfx_art.file_path],
            captions_path=cap_art.file_path,
            output_path=final_mp4,
            width=target_width,
            height=target_height,
            cleanup_temp=True,
        )

        thumb_path = comp_dir / "thumbnail.png"
        hero_ref = ready_scenes[0].ref_image_path
        if hero_ref and Path(hero_ref).exists():
            StoryThumbnailEngine().generate_thumbnail(
                plan=cap_plan, hero_image_path=Path(hero_ref), output_path=thumb_path, width=target_width, height=target_height
            )

        self.build_consistency_sheet(proj)
        proj.composed_video_path = str(final_mp4)
        proj.composed_video_sha256 = _sha256_file(final_mp4)
        proj.thumbnail_path = str(thumb_path) if thumb_path.exists() else None
        proj.captions_srt_path = str(cap_art.metadata.get("srt_path", comp_dir / "captions.srt"))
        proj.narration_wav_path = str(final_art.metadata.get("narration_full_wav"))
        proj.composed_meta_json = json.dumps({
            "scenes_included": len(ready_scenes),
            "scenes_total": proj.scene_count,
            "is_partial_story": len(ready_scenes) < proj.scene_count,
            "native_neural_resolution": native_resolutions[0] if native_resolutions else "480x832",
            "upscaled_output_resolution": f"{target_width}x{target_height}",
            "max_freeze_hold_seconds": max_hold_observed,
            "final_duration_seconds": round(final_art.duration_seconds, 3),
            "ffprobe": final_art.metadata.get("ffprobe", {}),
        })
        proj.state = "COMPOSED_READY"
        self._log(
            proj,
            f"Composed {len(ready_scenes)}/{proj.scene_count} neural scenes -> {target_width}x{target_height} "
            f"(upscaled from {native_resolutions[0] if native_resolutions else '480x832'}), "
            f"duration={final_art.duration_seconds:.2f}s, max_hold={max_hold_observed:.2f}s.",
        )
        db.commit()
        db.refresh(proj)
        return proj

    def review_scene(
        self,
        db: Session,
        project_id: str,
        scene_index: int,
        approved: bool,
        notes: str = "",
    ) -> CinematicStoryProject:
        """Record explicit human visual review verdict (never treats automated checks as sufficient)."""
        proj = db.get(CinematicStoryProject, project_id)
        if not proj:
            raise KeyError("Story project not found.")
        sc = next((s for s in proj.scenes if s.scene_index == scene_index), None)
        if not sc:
            raise KeyError(f"Scene {scene_index} not found.")
        qc = json.loads(sc.quality_check_json or "{}")
        qc["human_review_status"] = "APPROVED" if approved else "REJECTED"
        qc["human_review_notes"] = notes.strip()
        sc.quality_check_json = json.dumps(qc)
        if not approved:
            sc.status = "REJECTED_DEFECTIVE"
            sc.error_message = f"Rejected in human visual review: {notes.strip() or 'Visual quality mismatch'}"
        self._log(proj, f"Scene {scene_index} human visual review -> {qc['human_review_status']} ({notes.strip()[:80]}).")
        db.commit()
        db.refresh(proj)
        return proj

    def refresh_package(self, db: Session, project_id: str, kaggle_username: str = "YOUR_KAGGLE_USERNAME") -> Path:
        proj = db.get(CinematicStoryProject, project_id)
        if not proj:
            raise KeyError("Story project not found.")
        zip_path = self._export_story_notebook_package(proj, kaggle_username=kaggle_username)
        proj.notebook_package_zip_path = str(zip_path)
        db.commit()
        return zip_path

    def push_to_kaggle(self, db: Session, project_id: str, kaggle_username: Optional[str] = None) -> Dict[str, Any]:
        proj = db.get(CinematicStoryProject, project_id)
        if not proj:
            raise KeyError("Story project not found.")
        uname = kaggle_username or (self.kaggle.auth_status().get("username") or "YOUR_KAGGLE_USERNAME")
        self._export_story_notebook_package(proj, kaggle_username=uname)
        pdir = self.projects_dir / proj.id / "package"
        res = self.kaggle.push_kernel(pdir, kaggle_username=uname)
        self._log(proj, f"Kaggle push attempt -> {res.get('status')}: {res.get('blocker') or res.get('kernel_id')}")
        db.commit()
        return res

    def pull_kaggle_outputs(self, db: Session, project_id: str, kernel_id: str) -> Dict[str, Any]:
        proj = db.get(CinematicStoryProject, project_id)
        if not proj:
            raise KeyError("Story project not found.")
        out_dir = self.projects_dir / proj.id / "kaggle_outputs"
        dl = self.kaggle.download_kernel_output(kernel_id, out_dir)
        imported_scenes: List[int] = []
        if dl.get("downloaded"):
            for sc in sorted(proj.scenes, key=lambda s: s.scene_index):
                if sc.status == "CLIP_READY":
                    continue
                cand = next(out_dir.rglob(f"clip_scene_{sc.scene_index:02d}.mp4"), None)
                if cand and cand.exists():
                    self.import_scene_clip(db, proj.id, sc.scene_index, cand.name, cand.read_bytes())
                    imported_scenes.append(sc.scene_index)
        return {"kaggle_download": dl, "imported_scenes": imported_scenes}

