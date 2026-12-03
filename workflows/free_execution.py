"""Zero-cost neural video execution workflow: Hugging Face Public Space, Kaggle & Colab packages, import & FFmpeg composition."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple

if sys.platform == "win32":
    import winreg
else:
    winreg = None  # type: ignore[assignment]

import httpx
from PIL import Image
from sqlalchemy.orm import Session

from agents.cinematic_prompt_director import CinematicPromptDirector
from backend.config import Settings
from backend.db_models import FreeNeuralRun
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
from workflows.free_notebooks import (
    AUDITED_ZERO_COST_REPOS,
    export_notebook_execution_package,
)


HF_FLUX_SPACE_BASE = "https://black-forest-labs-flux-1-schnell.hf.space"
HF_WAN_SPACE_BASE = "https://cbensimon-wan2-2-fp8da-aoti-preview2.hf.space"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _ffprobe_video(video_path: Path) -> Dict[str, Any]:
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        raise ValueError(f"ffprobe failed for {video_path.name}: {proc.stderr[-300:]}")
    info = json.loads(proc.stdout)
    video_streams = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
    if not video_streams:
        raise ValueError(f"File '{video_path.name}' contains no valid video stream.")
    duration = float(info.get("format", {}).get("duration", 0.0) or 0.0)
    if duration <= 0.05:
        raise ValueError(f"Video duration too short or invalid ({duration}s).")
    vs = video_streams[0]
    return {
        "codec": vs.get("codec_name"),
        "width": int(vs.get("width", 0)),
        "height": int(vs.get("height", 0)),
        "fps": vs.get("r_frame_rate"),
        "duration_seconds": round(duration, 3),
        "size_bytes": video_path.stat().st_size,
    }


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class QuotaPauseError(RuntimeError):
    """Raised cleanly when a free tier reports quota exhaustion or auth block."""


class FreeExecutionManager:
    """Manages strictly Rs. 0 neural video packages, free HF Space inference, imports, quotas, and composition."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.root_dir = settings.storage_dir / "free_workflow"
        self.runs_dir = self.root_dir / "runs"
        self.ledger_path = self.root_dir / "quota_ledger.json"
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        self.director = CinematicPromptDirector()

    # ---------------- Quota & Credentials ---------------- #

    def _load_ledger(self) -> Dict[str, Any]:
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        default = {
            "date": today,
            "budget_policy": "STRICT_ZERO_COST_INR_0",
            "kaggle_weekly_gpu_hours_limit": 30.0,
            "kaggle_weekly_gpu_hours_used": 0.0,
            "kaggle_paused": False,
            "colab_daily_sessions_used": 0,
            "colab_paused": False,
            "hf_zero_gpu_requests_today": 0,
            "hf_zero_gpu_paused": False,
            "hf_zero_gpu_pause_reason": None,
            "last_updated": _now_iso(),
        }
        if not self.ledger_path.exists():
            self.ledger_path.write_text(json.dumps(default, indent=2), encoding="utf-8")
            return default
        data = json.loads(self.ledger_path.read_text(encoding="utf-8"))
        if data.get("date") != today:
            data["date"] = today
            data["colab_daily_sessions_used"] = 0
            data["colab_paused"] = False
            data["hf_zero_gpu_requests_today"] = 0
            data["hf_zero_gpu_paused"] = False
            data["hf_zero_gpu_pause_reason"] = None
            data["last_updated"] = _now_iso()
            self._save_ledger(data)
        return data

    def _save_ledger(self, data: Dict[str, Any]) -> None:
        data["last_updated"] = _now_iso()
        self.ledger_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def _record_hf_usage(self, paused_reason: Optional[str] = None) -> Dict[str, Any]:
        ledger = self._load_ledger()
        ledger["hf_zero_gpu_requests_today"] = int(ledger.get("hf_zero_gpu_requests_today", 0)) + 1
        if paused_reason:
            ledger["hf_zero_gpu_paused"] = True
            ledger["hf_zero_gpu_pause_reason"] = paused_reason
        self._save_ledger(ledger)
        return ledger

    def set_hf_pause(self, paused: bool, reason: Optional[str] = None) -> Dict[str, Any]:
        ledger = self._load_ledger()
        ledger["hf_zero_gpu_paused"] = paused
        ledger["hf_zero_gpu_pause_reason"] = reason
        self._save_ledger(ledger)
        return self.get_quota_and_provider_status()

    @staticmethod
    def _resolve_hf_token() -> str:
        tok = (os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACEHUB_API_TOKEN") or "").strip()
        if not tok and winreg is not None:
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
                    val, _ = winreg.QueryValueEx(key, "HF_TOKEN")
                    tok = str(val).strip()
            except OSError:
                pass
        if not tok:
            tok_path = Path.home() / ".cache" / "huggingface" / "token"
            if tok_path.exists():
                tok = tok_path.read_text(encoding="utf-8").strip()
        return tok

    def _detect_credentials(self) -> Dict[str, Any]:
        home = Path.home()
        kaggle_json = home / ".kaggle" / "kaggle.json"
        venv_kaggle = Path(sys.executable).parent / ("kaggle.exe" if sys.platform == "win32" else "kaggle")
        kaggle_cli = shutil.which("kaggle") or (str(venv_kaggle) if venv_kaggle.exists() else None)
        return {
            "kaggle_cli_installed": kaggle_cli is not None,
            "kaggle_json_configured": kaggle_json.exists(),
            "kaggle_ready_for_cli_push": bool(kaggle_cli and kaggle_json.exists()),
            "hf_token_configured": bool(self._resolve_hf_token()),
            "colab_ready_via_browser": True,
        }

    def get_quota_and_provider_status(self) -> Dict[str, Any]:
        ledger = self._load_ledger()
        creds = self._detect_credentials()
        return {
            "budget_inr": 0,
            "paid_services_disabled": True,
            "credentials": creds,
            "quota_ledger": ledger,
            "providers": [
                {
                    "id": "hf_public_space",
                    "name": "Hugging Face Public ZeroGPU Spaces (Experimental Demo Tier)",
                    "cost": "₹0 (Experimental fair-use demo only)",
                    "provider_scope": "experimental_demo_only",
                    "commercial_production_permitted": False,
                    "execution_mode": "DIRECT_FREE_API" if not ledger["hf_zero_gpu_paused"] else "PAUSED_QUOTA_OR_UNAVAILABLE",
                    "auto_paused": bool(ledger["hf_zero_gpu_paused"]),
                    "pause_reason": ledger.get("hf_zero_gpu_pause_reason"),
                    "notes": "Experimental demo tier (~2-5 min/day quota). Model weights are Apache-2.0, but hosted ZeroGPU is not for heavy commercial batching.",
                },
                {
                    "id": "kaggle_free_notebook",
                    "name": "Kaggle Free GPU Batch Notebook (T4 / P100 — 30 hrs/week)",
                    "cost": "₹0",
                    "provider_scope": "batch_open_weights_permitted",
                    "commercial_production_permitted": True,
                    "execution_mode": "CLI_READY" if creds["kaggle_ready_for_cli_push"] else "MANUAL_NOTEBOOK_PACKAGE",
                    "auto_paused": bool(ledger["kaggle_paused"]),
                    "notes": "Independently written batch notebook (Apache-2.0 Wan2.2-TI2V-5B + FLUX.1-schnell, CPU offload, 480p). No persistent tunnels.",
                },
                {
                    "id": "colab_free_notebook",
                    "name": "Google Colab Free Tier (15 GB T4 Interactive)",
                    "cost": "₹0",
                    "provider_scope": "interactive_open_weights_permitted",
                    "commercial_production_permitted": True,
                    "execution_mode": "MANUAL_NOTEBOOK_PACKAGE",
                    "auto_paused": bool(ledger["colab_paused"]),
                    "notes": "Exports batched 480p Wan2.2-TI2V-5B / FLUX.1-schnell Colab notebook with T4 CPU offload.",
                },
            ],
            "audited_repos": AUDITED_ZERO_COST_REPOS,
        }

    # ---------------- Helper Formatting & Logging ---------------- #

    @staticmethod
    def _append_log(run: FreeNeuralRun, msg: str) -> None:
        logs = json.loads(run.logs_json or "[]")
        logs.append(f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] {msg}")
        run.logs_json = json.dumps(logs)

    @staticmethod
    def _set_provenance(run: FreeNeuralRun, key: str, value: Any) -> None:
        prov = json.loads(run.provenance_json or "{}")
        prov[key] = value
        run.provenance_json = json.dumps(prov)

    def serialize_run(self, run: FreeNeuralRun) -> Dict[str, Any]:
        return {
            "id": run.id,
            "title": run.title,
            "provider": run.provider,
            "visual_style": run.visual_style,
            "aspect_ratio": run.aspect_ratio,
            "resolution": run.resolution,
            "scene_count": run.scene_count,
            "premise": run.premise,
            "narration_text": run.narration_text,
            "state": run.state,
            "prompt_bundle_path": run.prompt_bundle_path,
            "notebook_package_zip_path": run.notebook_package_zip_path,
            "kaggle_notebook_path": run.kaggle_notebook_path,
            "colab_notebook_path": run.colab_notebook_path,
            "ref_image_path": run.ref_image_path,
            "ref_image_sha256": run.ref_image_sha256,
            "imported_video_path": run.imported_video_path,
            "imported_video_sha256": run.imported_video_sha256,
            "composed_video_path": run.composed_video_path,
            "composed_video_sha256": run.composed_video_sha256,
            "thumbnail_path": run.thumbnail_path,
            "captions_srt_path": run.captions_srt_path,
            "narration_wav_path": run.narration_wav_path,
            "provenance": json.loads(run.provenance_json or "{}"),
            "logs": json.loads(run.logs_json or "[]"),
            "error_message": run.error_message,
            "created_at": run.created_at.isoformat() if run.created_at else None,
            "updated_at": run.updated_at.isoformat() if run.updated_at else None,
        }

    # ---------------- Run Creation & Export ---------------- #

    def create_run(
        self,
        db: Session,
        title: str,
        premise: str,
        visual_style: str = "anthropomorphic_animals",
        provider: str = "hf_public_space",
        aspect_ratio: str = "9:16",
        scene_count: int = 1,
        narration_text: Optional[str] = None,
    ) -> FreeNeuralRun:
        width, height = (480, 832) if aspect_ratio == "9:16" else (832, 480)
        package = self.director.compose_multi_scene_story(
            visual_style=visual_style,
            premise=premise,
            scene_count=scene_count,
            aspect_ratio=aspect_ratio,
        )
        effective_narration = (narration_text or "").strip()
        if not effective_narration:
            effective_narration = " ".join(s.narration_text for s in package.shots).strip()

        run = FreeNeuralRun(
            title=title.strip() or "Zero-Cost Neural Story Clip",
            provider=provider,
            visual_style=visual_style,
            aspect_ratio=aspect_ratio,
            resolution=f"{width}x{height}",
            scene_count=scene_count,
            premise=premise.strip(),
            narration_text=effective_narration,
            state="PACKAGE_READY",
        )
        db.add(run)
        db.flush()

        run_dir = self.runs_dir / run.id
        pkg_dir = run_dir / "package"
        prompt_bundle = {
            "run_id": run.id,
            "title": run.title,
            "budget_inr": 0,
            "visual_style": visual_style,
            "aspect_ratio": aspect_ratio,
            "width": width,
            "height": height,
            "premise": premise,
            "narration_text": effective_narration,
            "characters": [c.model_dump() for c in package.character_bible],
            "shots": [s.model_dump() for s in package.shots],
        }
        artifacts = export_notebook_execution_package(pkg_dir, run.id, prompt_bundle)
        run.prompt_bundle_path = str(artifacts["prompts_path"])
        run.kaggle_notebook_path = str(artifacts["kaggle_notebook_path"])
        run.colab_notebook_path = str(artifacts["colab_notebook_path"])
        run.notebook_package_zip_path = str(artifacts["zip_path"])

        self._set_provenance(run, "prompt_bundle", {
            "width": width,
            "height": height,
            "recommended_t2i": "black-forest-labs/FLUX.1-schnell (Apache-2.0)",
            "recommended_i2v": "Wan-AI/Wan2.2-TI2V-5B / cbensimon Wan2.2 Preview (Apache-2.0)",
        })
        self._append_log(run, f"Exported 480p ({width}x{height}) prompt bundle + Kaggle & Colab notebooks.")
        db.commit()
        db.refresh(run)
        return run

    # ---------------- Hugging Face ZeroGPU Execution ---------------- #

    def _hf_headers(self) -> Dict[str, str]:
        token = self._resolve_hf_token()
        if token:
            return {"Authorization": f"Bearer {token}"}
        return {}

    def _gradio_call(
        self,
        client: httpx.Client,
        base_url: str,
        fn_name: str,
        data: List[Any],
        headers: Dict[str, str],
    ) -> Any:
        resp = client.post(f"{base_url}/gradio_api/call/{fn_name}", json={"data": data}, headers=headers)
        if resp.status_code in (401, 403, 429):
            raise QuotaPauseError(f"HTTP {resp.status_code} from {base_url}: {resp.text[:200]}")
        resp.raise_for_status()
        event_id = resp.json().get("event_id")
        if not event_id:
            raise RuntimeError(f"Missing event_id from {base_url}/{fn_name}")

        with client.stream("GET", f"{base_url}/gradio_api/call/{fn_name}/{event_id}", headers=headers) as stream:
            if stream.status_code in (401, 403, 429):
                raise QuotaPauseError(f"SSE HTTP {stream.status_code} from {base_url}")
            ev_type = None
            for line in stream.iter_lines():
                if not line:
                    continue
                if line.startswith("event:"):
                    ev_type = line.split(":", 1)[1].strip()
                elif line.startswith("data:"):
                    raw_payload = line.split(":", 1)[1].strip()
                    if ev_type == "error":
                        lower = raw_payload.lower()
                        if raw_payload.strip() in ("null", "", "{}") or any(
                            k in lower for k in ("quota", "exceeded", "rate", "sign in", "limit", "login")
                        ):
                            raise QuotaPauseError(
                                f"ZeroGPU slot unavailable or daily free quota reached (payload={raw_payload[:160]})."
                            )
                        raise RuntimeError(f"Gradio Space error: {raw_payload[:240]}")
                    if ev_type == "complete":
                        return json.loads(raw_payload)
        raise RuntimeError(f"Gradio SSE stream ended without completion for {fn_name}.")

    def execute_hf_zero_gpu(self, db: Session, run_id: str) -> FreeNeuralRun:
        run = db.get(FreeNeuralRun, run_id)
        if not run:
            raise KeyError("FreeNeuralRun not found.")

        ledger = self._load_ledger()
        if ledger.get("hf_zero_gpu_paused"):
            run.state = "PAUSED_QUOTA_OR_UNAVAILABLE"
            run.error_message = ledger.get("hf_zero_gpu_pause_reason") or "HF ZeroGPU quota paused."
            self._append_log(run, f"Execution auto-paused: {run.error_message}")
            db.commit()
            db.refresh(run)
            return run

        run_dir = self.runs_dir / run.id
        run_dir.mkdir(parents=True, exist_ok=True)
        bundle = json.loads(Path(run.prompt_bundle_path).read_text(encoding="utf-8")) if run.prompt_bundle_path else {}
        shot = (bundle.get("shots") or [{}])[0]
        w = int(bundle.get("width", 480))
        h = int(bundle.get("height", 832))
        t2i_prompt = shot.get("t2i_reference_prompt") or run.premise
        i2v_prompt = shot.get("i2v_motion_prompt") or run.premise
        neg_prompt = shot.get("negative_prompt") or "blurry, static, watermark, text"
        headers = self._hf_headers()

        try:
            with httpx.Client(timeout=260.0, follow_redirects=True) as client:
                t0 = time.time()
                self._append_log(run, f"Calling public ZeroGPU FLUX.1-schnell ({w}x{h})...")
                res_t2i = self._gradio_call(
                    client, HF_FLUX_SPACE_BASE, "infer", [t2i_prompt, 42, False, w, h, 4], headers
                )
                img_item = res_t2i[0] if isinstance(res_t2i, list) and res_t2i else {}
                img_url = img_item.get("url") or (
                    f"{HF_FLUX_SPACE_BASE}/gradio_api/file={img_item['path']}" if img_item.get("path") else None
                )
                if not img_url:
                    raise RuntimeError("FLUX.1-schnell returned no image URL.")
                raw_img = client.get(img_url, headers=headers).content
                ref_path = run_dir / "ref_scene_01.png"
                ref_path.write_bytes(raw_img)
                with Image.open(ref_path) as im:
                    im.convert("RGB").save(ref_path, format="PNG")
                run.ref_image_path = str(ref_path)
                run.ref_image_sha256 = _sha256_file(ref_path)
                self._append_log(run, f"FLUX.1-schnell generated reference PNG in {time.time() - t0:.1f}s.")
                self._record_hf_usage()

                t1 = time.time()
                self._append_log(run, "Uploading reference PNG and invoking Wan 2.2 public ZeroGPU Space (5s, 480p)...")
                with ref_path.open("rb") as fh:
                    up = client.post(
                        f"{HF_WAN_SPACE_BASE}/gradio_api/upload",
                        files={"files": (ref_path.name, fh, "image/png")},
                        headers=headers,
                    )
                if up.status_code in (401, 403, 429):
                    raise QuotaPauseError(f"Upload HTTP {up.status_code}: {up.text[:180]}")
                up.raise_for_status()
                srv_path = up.json()[0]
                file_obj = {
                    "path": srv_path,
                    "orig_name": ref_path.name,
                    "mime_type": "image/png",
                    "is_stream": False,
                    "meta": {"_type": "gradio.FileData"},
                }
                res_i2v = self._gradio_call(
                    client,
                    HF_WAN_SPACE_BASE,
                    "generate_video",
                    [file_obj, None, i2v_prompt, 6, neg_prompt, 5.0, 1.0, 1.0, 42, False, 6, "UniPCMultistep", 3.0, 16, False, True],
                    headers,
                )
                vid_item = res_i2v[0] if isinstance(res_i2v, list) and res_i2v else {}
                if isinstance(vid_item, dict) and "video" in vid_item:
                    vid_item = vid_item["video"]
                vid_url = vid_item.get("url") or (
                    f"{HF_WAN_SPACE_BASE}/gradio_api/file={vid_item['path']}" if isinstance(vid_item, dict) and vid_item.get("path") else None
                )
                if not vid_url:
                    raise RuntimeError("Wan 2.2 Space returned no video URL.")
                raw_vid = client.get(vid_url, headers=headers).content
                clip_path = run_dir / "clip_scene_01_neural.mp4"
                clip_path.write_bytes(raw_vid)
                probe = _ffprobe_video(clip_path)
                run.imported_video_path = str(clip_path)
                run.imported_video_sha256 = _sha256_file(clip_path)
                run.state = "NEURAL_CLIP_READY"
                run.error_message = None
                self._set_provenance(run, "neural_clip", {
                    "provider": "huggingface_public_zerogpu",
                    "t2i_model": "black-forest-labs/FLUX.1-schnell (Apache-2.0)",
                    "i2v_model": "Wan2.2 (cbensimon/wan2-2-fp8da-aoti-preview2, Apache-2.0 weights)",
                    "ffprobe": probe,
                    "elapsed_seconds": round(time.time() - t1, 2),
                })
                self._append_log(run, f"Wan 2.2 generated {probe['duration_seconds']}s MP4 ({probe['width']}x{probe['height']}) in {time.time() - t1:.1f}s.")
                self._record_hf_usage()
        except QuotaPauseError as exc:
            self._record_hf_usage(paused_reason=str(exc))
            run.state = "PAUSED_QUOTA_OR_UNAVAILABLE"
            run.error_message = str(exc)
            self._append_log(run, f"PAUSED (Quota/Auth): {exc} — Export Kaggle/Colab notebook or configure free HF_TOKEN.")
        except Exception as exc:
            run.state = "FAILED"
            run.error_message = str(exc)
            self._append_log(run, f"HF Space inference failed: {exc}")

        db.commit()
        db.refresh(run)
        return run

    # ---------------- Manual / Notebook Asset Import ---------------- #

    def import_reference_image(
        self,
        db: Session,
        run_id: str,
        filename: str,
        raw_bytes: bytes,
        source_label: str = "manual_notebook_upload",
    ) -> FreeNeuralRun:
        run = db.get(FreeNeuralRun, run_id)
        if not run:
            raise KeyError("FreeNeuralRun not found.")
        if not raw_bytes:
            raise ValueError("Uploaded reference image is empty.")

        run_dir = self.runs_dir / run.id
        run_dir.mkdir(parents=True, exist_ok=True)
        ref_path = run_dir / "ref_scene_01.png"
        tmp_path = run_dir / f"upload_{Path(filename).name}"
        tmp_path.write_bytes(raw_bytes)
        try:
            with Image.open(tmp_path) as im:
                rgb = im.convert("RGB")
                width, height = rgb.size
                rgb.save(ref_path, format="PNG")
        finally:
            tmp_path.unlink(missing_ok=True)

        run.ref_image_path = str(ref_path)
        run.ref_image_sha256 = _sha256_file(ref_path)
        if run.state == "PACKAGE_READY":
            run.state = "REF_IMAGE_IMPORTED"
        self._set_provenance(run, "reference_image", {
            "source": source_label,
            "original_filename": filename,
            "width": width,
            "height": height,
        })
        self._append_log(run, f"Imported validated reference image ({width}x{height}) from {source_label}.")
        db.commit()
        db.refresh(run)
        return run

    def import_neural_video(
        self,
        db: Session,
        run_id: str,
        filename: str,
        raw_bytes: bytes,
        source_label: str = "manual_notebook_upload",
    ) -> FreeNeuralRun:
        run = db.get(FreeNeuralRun, run_id)
        if not run:
            raise KeyError("FreeNeuralRun not found.")
        if not raw_bytes:
            raise ValueError("Uploaded MP4 video is empty.")

        run_dir = self.runs_dir / run.id
        run_dir.mkdir(parents=True, exist_ok=True)
        clip_path = run_dir / "clip_scene_01_neural.mp4"
        clip_path.write_bytes(raw_bytes)
        probe = _ffprobe_video(clip_path)

        run.imported_video_path = str(clip_path)
        run.imported_video_sha256 = _sha256_file(clip_path)
        run.state = "NEURAL_CLIP_READY"
        run.error_message = None
        self._set_provenance(run, "neural_clip", {
            "source": source_label,
            "original_filename": filename,
            "ffprobe": probe,
        })
        self._append_log(
            run,
            f"Imported validated neural MP4 ({probe['width']}x{probe['height']}, {probe['duration_seconds']}s, {probe['codec']}) from {source_label}.",
        )
        db.commit()
        db.refresh(run)
        return run

    # ---------------- Final FFmpeg Story Composition ---------------- #

    def compose_final_video(
        self,
        db: Session,
        run_id: str,
        target_width: int = 720,
        target_height: int = 1280,
    ) -> FreeNeuralRun:
        """Merge imported neural MP4 with Piper English narration, ducked music, SFX, and burned captions."""
        run = db.get(FreeNeuralRun, run_id)
        if not run:
            raise KeyError("FreeNeuralRun not found.")
        if not run.imported_video_path or not Path(run.imported_video_path).exists():
            raise ValueError("No neural MP4 clip available to compose. Run free HF Space or upload notebook MP4 first.")

        if run.aspect_ratio == "16:9" and target_width < target_height:
            target_width, target_height = 1280, 720

        run_dir = self.runs_dir / run.id
        comp_dir = run_dir / "composed"
        comp_dir.mkdir(parents=True, exist_ok=True)

        # 1. Real Piper English narration
        tts = PiperOrFallbackTTSEngine(require_real_english_tts=True)
        narr_wav = comp_dir / "narration_scene_01.wav"
        narr_art = tts.synthesize_narration(
            text=run.narration_text or run.premise,
            language="en",
            target_duration=5.0,
            output_path=narr_wav,
        )
        narr_dur = read_wav_duration(narr_wav)
        clip_dur = max(5.0, round(narr_dur + 0.15, 2))
        src_probe = _ffprobe_video(Path(run.imported_video_path))
        src_dur = float(src_probe["duration_seconds"])

        # 2. Upscale/normalize imported neural clip cleanly with lanczos + pad tail gently ONLY if voice runs past clip
        norm_clip = comp_dir / "scene_01_normalized.mp4"
        extra_pad = max(0.0, round(clip_dur - src_dur, 3))
        vf_parts = [
            f"scale={target_width}:{target_height}:force_original_aspect_ratio=increase:flags=lanczos",
            f"crop={target_width}:{target_height}",
            "fps=24",
            "format=yuv420p",
        ]
        if extra_pad > 0.05:
            vf_parts.append(f"tpad=stop_mode=clone:stop_duration={extra_pad:.3f}")
        cmd_norm = [
            "ffmpeg",
            "-y",
            "-i",
            str(Path(run.imported_video_path).resolve()),
            "-vf",
            ",".join(vf_parts),
            "-t",
            f"{clip_dur:.3f}",
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "19",
            "-pix_fmt",
            "yuv420p",
            str(norm_clip.resolve()),
        ]
        proc_norm = subprocess.run(cmd_norm, capture_output=True, text=True, timeout=180)
        if proc_norm.returncode != 0:
            raise RuntimeError(f"FFmpeg neural clip normalize failed: {proc_norm.stderr[-400:]}")

        # 3. Music & SFX
        music_art = ProceduralMusicEngine().generate_background_music(
            mood="warm_magical", duration_seconds=clip_dur, output_path=comp_dir / "music.wav"
        )
        sfx_art = ProceduralSFXEngine().generate_sfx(
            cue="soft_forest_breeze", duration_seconds=clip_dur, output_path=comp_dir / "sfx.wav"
        )

        # 4. Timed Captions
        speech_only = float(narr_art.metadata.get("speech_only_seconds", max(1.5, narr_dur - 0.8)))
        pad_start = float(narr_art.metadata.get("pad_start_seconds", 0.35))
        cap_text = (run.narration_text or run.premise).strip()
        fake_plan = SimpleNamespace(
            title=run.title,
            language="en",
            total_duration_seconds=clip_dur,
            scenes=[
                SimpleNamespace(
                    duration_seconds=clip_dur,
                    caption_text=cap_text,
                )
            ],
        )
        cap_art = ASSSubtitleCaptionsEngine().generate_captions(
            plan=fake_plan,
            width=target_width,
            height=target_height,
            output_dir=comp_dir,
            narration_timings=[(clip_dur, pad_start, speech_only)],
        )

        # 5. Render final H.264/AAC MP4 + extract thumbnail
        final_mp4 = comp_dir / f"nexus_neural_composed_{run.id[:8]}.mp4"
        renderer = FFmpegVideoRenderer()
        final_art = renderer.render_final_video(
            scene_clips=[norm_clip],
            narration_tracks=[narr_wav],
            music_track=music_art.file_path,
            sfx_tracks=[sfx_art.file_path],
            captions_path=cap_art.file_path,
            output_path=final_mp4,
            width=target_width,
            height=target_height,
            cleanup_temp=True,
        )

        thumb_path = comp_dir / "thumbnail.png"
        if run.ref_image_path and Path(run.ref_image_path).exists():
            StoryThumbnailEngine().generate_thumbnail(
                plan=fake_plan,
                hero_image_path=Path(run.ref_image_path),
                output_path=thumb_path,
                width=target_width,
                height=target_height,
            )

        run.narration_wav_path = str(final_art.metadata.get("narration_full_wav", narr_wav))
        run.captions_srt_path = str(cap_art.metadata.get("srt_path", comp_dir / "captions.srt"))
        run.composed_video_path = str(final_mp4)
        run.composed_video_sha256 = _sha256_file(final_mp4)
        run.thumbnail_path = str(thumb_path) if thumb_path.exists() else None
        run.state = "COMPOSED_READY"
        self._set_provenance(run, "final_composed", {
            "tts_provider": narr_art.provider_name,
            "tts_model": narr_art.model_id,
            "target_resolution": f"{target_width}x{target_height}",
            "final_duration_seconds": final_art.duration_seconds,
            "source_neural_duration_seconds": src_dur,
        })
        self._append_log(
            run,
            f"Composed final MP4 ({target_width}x{target_height}, {final_art.duration_seconds:.2f}s) with Piper narration, ducked music & burned captions.",
        )
        db.commit()
        db.refresh(run)
        return run
