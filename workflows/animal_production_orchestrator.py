"""Automated production orchestrator for NEXUS Animal Channel (THE LITTLE HERO).

Enforces character-reference dependencies, live Kaggle GPU quota + founder budget
preflight, duplicate-job prevention, queue monitoring/recovery with retry limits,
automatic output downloads + SHA-256 integrity checks, visual/audio quality gates,
zero-GPU FFmpeg editing/audio/soft-SRT/thumbnail assembly, channel separation,
atomic checkpoints, and strict publishing kill-switch (founder approval required).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import subprocess
import tempfile
import wave
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from engines.audio_engines import ProceduralMusicEngine, ProceduralSFXEngine, read_wav_duration
from engines.captions_and_render import _fmt_srt_time, _load_font


REQUIRED_CHARACTERS = ("chintu", "amma", "raja", "sheru")
REQUIRED_CHAR_VIEWS = ("front", "three_quarter", "side_profile", "full_body", "facial")
CHANNEL_PATHS = {
    "nexus_cinema_little_hero": "NEXUS_ANIMAL_CHANNEL",
    "wildheart_stories": "storage/multi_channel/wildheart_stories",
    "nexus_cinema_human_archive": "storage/upgrade_evidence/nexus_cinema",
}

SHARED_ANIMAL_NEGATIVE_PROMPT = (
    "blurry, deformed hands, extra limbs, missing limbs, malformed paws, distorted face, "
    "flicker, watermark, text, logo, cartoon, anime, humanoid human face, animal-human hybrid, "
    "distorted anatomy, furless, patchy fur, clothing drift, inconsistent costume"
)

CINEMATIC_TECHNIQUES: Dict[str, str] = {
    # Character realism
    "fur_anatomy": "detailed strand-level natural fur and believable animal facial anatomy",
    "subsurface_ear_glow": "subtle warm subsurface light glow along thin ear edges",
    "blinking_micro_expressions": "natural blinking, focused eye gaze, and subtle facial micro-expressions",
    "fur_hair_dynamics": "natural fur and hair movement responding softly to motion and breeze",
    "secondary_motion": "subtle chest breathing, natural head turns, and body weight shifts",
    # Body and action
    "grounded_foot_contact": "firm bare-foot ground contact and balanced bipedal stride",
    "joint_muscle_deformation": "natural limb joint articulation and muscle movement",
    "cloth_dynamics": "natural cloth folds and dynamic fabric movement in shirt, trousers, or sari",
    "object_physics": "realistic two-handed grip, weight transfer, and natural object sway",
    "upright_locomotion": "natural upright bipedal posture and expressive human-like gesture",
    # Cinematography
    "gi_ambient_occlusion": "soft global illumination bounce light and natural contact shadows",
    "dof_bokeh": "natural shallow depth of field with soft background bokeh",
    "natural_reflections": "subtle realistic reflections in eyes and smooth surfaces",
    "volumetric_light": "soft atmospheric light shafts in air",
    "controlled_tracking_camera": "smooth controlled tracking camera motion with natural framing",
    "slow_motion_emphasis": "subtle dramatic slow-motion beat for emotional emphasis",
}

SHOT_TECHNIQUE_PRESETS: Dict[str, Tuple[str, ...]] = {
    "S1-01": ("fur_anatomy", "secondary_motion", "object_physics", "gi_ambient_occlusion"),
    "S1-02": ("blinking_micro_expressions", "cloth_dynamics", "object_physics", "dof_bokeh"),
    "S2-01": ("grounded_foot_contact", "cloth_dynamics", "object_physics", "controlled_tracking_camera", "dof_bokeh"),
    "S2-02": ("blinking_micro_expressions", "secondary_motion", "subsurface_ear_glow", "dof_bokeh"),
    "S3-01": ("blinking_micro_expressions", "cloth_dynamics", "upright_locomotion", "gi_ambient_occlusion"),
    "S3-02": ("joint_muscle_deformation", "object_physics", "cloth_dynamics", "controlled_tracking_camera"),
    "S4-01": ("grounded_foot_contact", "object_physics", "fur_anatomy", "gi_ambient_occlusion"),
    "S5-01": ("secondary_motion", "cloth_dynamics", "blinking_micro_expressions", "volumetric_light"),
    "S6-01": ("blinking_micro_expressions", "subsurface_ear_glow", "secondary_motion", "dof_bokeh"),
    "S6-02": ("blinking_micro_expressions", "fur_hair_dynamics", "slow_motion_emphasis", "dof_bokeh"),
    "S7-01": ("object_physics", "natural_reflections", "volumetric_light", "slow_motion_emphasis"),
}

GRADE_FILTERS: Dict[str, str] = {
    "warm_daylight": "eq=contrast=1.04:saturation=1.06,noise=alls=3:allf=t",
    "interior_soft": "eq=contrast=1.02:saturation=0.96,colorbalance=bs=0.03:rs=-0.02,noise=alls=3:allf=t",
    "dusk_cool": "eq=contrast=1.05:saturation=0.94,colorbalance=bs=0.06:rs=-0.04,noise=alls=3:allf=t",
}


def select_shot_techniques(
    shot_id: str,
    custom_techniques: Optional[Sequence[str]] = None,
    min_techniques: int = 3,
    max_techniques: int = 5,
) -> List[str]:
    """Select 3-5 cohesive cinematic techniques for a shot without stacking unrelated effects."""
    chosen = list(custom_techniques) if custom_techniques is not None else list(
        SHOT_TECHNIQUE_PRESETS.get(
            shot_id,
            ("fur_anatomy", "secondary_motion", "cloth_dynamics", "dof_bokeh"),
        )
    )
    if not (min_techniques <= len(chosen) <= max_techniques):
        raise ValueError(
            f"Shot {shot_id} must use {min_techniques}-{max_techniques} techniques; got {len(chosen)}: {chosen}"
        )
    unknown = [t for t in chosen if t not in CINEMATIC_TECHNIQUES]
    if unknown:
        raise ValueError(f"Unknown cinematic technique(s) for {shot_id}: {unknown}")
    return chosen


def compose_cinematic_shot_prompt(
    shot_id: str,
    base_prompt: str,
    tear_active: bool = False,
    custom_techniques: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Build a focused shot prompt applying 3-5 relevant cinematic realism techniques and continuity invariants."""
    techniques = select_shot_techniques(shot_id, custom_techniques=custom_techniques)
    clauses = [base_prompt.strip().rstrip(".")]
    if tear_active and "torn" not in base_prompt.lower():
        clauses.append("Chintu wearing his torn faded blue shirt (shoulder tear visible)")
    clauses.extend(CINEMATIC_TECHNIQUES[t] for t in techniques)
    clauses.append("photorealistic 9:16 cinema film still")
    return {
        "shot_id": shot_id,
        "techniques_applied": techniques,
        "prompt": ", ".join(clauses),
        "negative_prompt": SHARED_ANIMAL_NEGATIVE_PROMPT,
    }


class PipelineBlockedError(RuntimeError):
    """Raised cleanly when quota, dependency, duplicate-job, or QA gates block execution."""


class KaggleClientProtocol(Protocol):
    def quota_view(self) -> Any: ...
    def kernels_status(self, kernel_slug: str) -> Any: ...
    def kernels_push(self, folder: str) -> Any: ...
    def kernels_output(self, kernel_slug: str, path: str) -> Any: ...


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def atomic_write_json(target: Path, payload: Any) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.stem}_", suffix=".tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, target)
    finally:
        if os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


def _parse_seconds_str(val: Any) -> float:
    """Parse Kaggle duration strings like '19375.105s' or malformed '19375.105.0s' safely."""
    if val is None:
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().rstrip("sS")
    m = re.match(r"^(\d+(?:\.\d+)?)", s)
    return float(m.group(1)) if m else 0.0


def parse_kaggle_quota(raw_quota: Any) -> Dict[str, Any]:
    data = json.loads(raw_quota) if isinstance(raw_quota, str) else dict(raw_quota or {})
    gpu = data.get("gpuQuota") or {}
    used_s = _parse_seconds_str(gpu.get("timeUsed"))
    reserved_s = _parse_seconds_str(gpu.get("timeReserved"))
    total_s = _parse_seconds_str(gpu.get("totalTimeAllowed"))
    remaining_s = max(0.0, total_s - used_s - reserved_s)
    return {
        "quota_refresh_time": data.get("quotaRefreshTime"),
        "used_seconds": round(used_s, 3),
        "reserved_seconds": round(reserved_s, 3),
        "total_seconds": round(total_s, 3),
        "remaining_seconds": round(remaining_s, 3),
        "remaining_hours": round(remaining_s / 3600.0, 3),
    }


def check_gpu_quota_preflight(
    kaggle_client: KaggleClientProtocol,
    required_gpu_seconds: float,
    founder_budget_seconds: float = 10800.0,
    founder_used_seconds: float = 0.0,
) -> Dict[str, Any]:
    """Verify both live Kaggle weekly quota and founder-authorized budget before GPU submission."""
    live = parse_kaggle_quota(kaggle_client.quota_view())
    founder_remaining_s = max(0.0, float(founder_budget_seconds) - float(founder_used_seconds))
    effective_remaining_s = min(live["remaining_seconds"], founder_remaining_s)
    ok = effective_remaining_s >= float(required_gpu_seconds)
    reason = None
    if not ok:
        reason = (
            f"Insufficient GPU quota: need {required_gpu_seconds:.1f}s, "
            f"effective remaining {effective_remaining_s:.1f}s "
            f"(kaggle={live['remaining_seconds']:.1f}s, founder={founder_remaining_s:.1f}s)."
        )
    return {
        "preflight_ok": ok,
        "required_gpu_seconds": round(float(required_gpu_seconds), 2),
        "live_kaggle": live,
        "founder_remaining_seconds": round(founder_remaining_s, 2),
        "effective_remaining_seconds": round(effective_remaining_s, 2),
        "blocker": reason,
    }


def verify_charrefs_ready(
    char_packs_root: Path,
    characters: Sequence[str] = REQUIRED_CHARACTERS,
    require_founder_approval: bool = True,
) -> Dict[str, Any]:
    """Enforce that permanent character reference packs exist, pass SHA-256 & image checks, and are approved."""
    missing: List[str] = []
    corrupt: List[str] = []
    unapproved: List[str] = []
    verified_chars: Dict[str, Any] = {}

    for cid in characters:
        cdir = char_packs_root / cid
        if not cdir.exists():
            missing.append(f"{cid}: directory missing ({cdir})")
            continue
        manifest_path = cdir / "character_pack_manifest.json"
        if not manifest_path.exists():
            missing.append(f"{cid}: character_pack_manifest.json missing")
            continue
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if require_founder_approval and not bool(manifest.get("founder_approved", False)):
            unapproved.append(cid)

        expected_hashes = manifest.get("file_sha256") or {}
        view_files = {f"{v}.png" for v in REQUIRED_CHAR_VIEWS}
        view_files.add("turnaround_4angle_sheet.png")
        char_hashes: Dict[str, str] = {}
        for fname in sorted(view_files):
            fpath = cdir / fname
            if not fpath.exists() or fpath.stat().st_size == 0:
                missing.append(f"{cid}/{fname}")
                continue
            try:
                with Image.open(fpath) as im:
                    im.verify()
                with Image.open(fpath) as im:
                    w, h = im.size
                if w < 256 or h < 256:
                    corrupt.append(f"{cid}/{fname}: too small ({w}x{h})")
                    continue
            except Exception as exc:
                corrupt.append(f"{cid}/{fname}: invalid image ({exc})")
                continue
            digest = sha256_file(fpath)
            if fname in expected_hashes and expected_hashes[fname] != digest:
                corrupt.append(f"{cid}/{fname}: sha256 mismatch")
                continue
            char_hashes[fname] = digest
        verified_chars[cid] = {
            "files": len(char_hashes),
            "sha256": char_hashes,
            "founder_approved": bool(manifest.get("founder_approved", False)),
        }

    ok = not missing and not corrupt and not unapproved
    return {
        "ready": ok,
        "missing": missing,
        "corrupt": corrupt,
        "unapproved": unapproved,
        "characters": verified_chars,
    }


def _parse_kernel_status(raw_status: Any) -> Tuple[str, Optional[str]]:
    if isinstance(raw_status, str):
        try:
            obj = json.loads(raw_status)
        except Exception:
            return raw_status.upper(), None
    elif isinstance(raw_status, dict):
        obj = raw_status
    else:
        obj = {
            "status": getattr(raw_status, "status", str(raw_status)),
            "failureMessage": getattr(raw_status, "failure_message", None),
        }
    st = str(obj.get("status", "UNKNOWN")).upper()
    if "." in st:
        st = st.split(".")[-1]
    return st, obj.get("failureMessage")


class CheckpointStore:
    """Atomic checkpoint, duplicate-job guard, retry tracker, and failure notification store."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.data = self._load()

    def _load(self) -> Dict[str, Any]:
        if self.path.exists():
            return json.loads(self.path.read_text(encoding="utf-8"))
        return {
            "channel_slug": "nexus_cinema_little_hero",
            "series": "the_little_hero",
            "auto_publish_enabled": False,
            "require_founder_approval": True,
            "active_jobs": {},
            "completed_jobs": {},
            "retries": {},
            "notifications": [],
            "founder_gpu_seconds_used": 0.0,
            "updated_at": utc_now_iso(),
        }

    def save(self) -> None:
        self.data["updated_at"] = utc_now_iso()
        atomic_write_json(self.path, self.data)

    def notify(self, level: str, code: str, message: str, detail: Optional[Dict[str, Any]] = None) -> None:
        self.data.setdefault("notifications", []).append({
            "timestamp": utc_now_iso(),
            "level": level,
            "code": code,
            "message": message,
            "detail": detail or {},
        })
        self.save()


def guard_no_duplicate_job(
    kaggle_client: KaggleClientProtocol,
    kernel_slug: str,
    checkpoint: CheckpointStore,
    max_concurrent_gpu: int = 2,
) -> Dict[str, Any]:
    """Prevent duplicate Kaggle submissions and enforce concurrency limits."""
    active = checkpoint.data.get("active_jobs", {})
    if kernel_slug in active:
        return {
            "allowed": False,
            "reason": f"Duplicate job prevented (local checkpoint): {kernel_slug} is already active.",
        }
    if len(active) >= max_concurrent_gpu:
        return {
            "allowed": False,
            "reason": f"Concurrency limit reached: {len(active)}/{max_concurrent_gpu} Kaggle GPU jobs active.",
        }
    try:
        st, _ = _parse_kernel_status(kaggle_client.kernels_status(kernel_slug))
    except Exception:
        st = "NOT_FOUND"
    if st in {"QUEUED", "RUNNING"}:
        return {
            "allowed": False,
            "reason": f"Duplicate job prevented (live Kaggle): {kernel_slug} is currently {st}.",
        }
    return {"allowed": True, "live_status": st}


def submit_or_recover_kaggle_job(
    kaggle_client: KaggleClientProtocol,
    package_dir: Path,
    kernel_slug: str,
    checkpoint: CheckpointStore,
    required_gpu_seconds: float,
    founder_budget_seconds: float = 10800.0,
    max_retries: int = 2,
    char_packs_root: Optional[Path] = None,
    require_charrefs: bool = True,
    require_founder_charref_approval: bool = True,
) -> Dict[str, Any]:
    """Preflight dependencies, quota, retry limits, and duplicate guards before pushing a Kaggle job."""
    if require_charrefs:
        if char_packs_root is None:
            raise PipelineBlockedError("char_packs_root must be provided when require_charrefs=True.")
        cr = verify_charrefs_ready(
            char_packs_root, require_founder_approval=require_founder_charref_approval
        )
        if not cr["ready"]:
            checkpoint.notify("ERROR", "CHARREF_DEPENDENCY_FAILED", "Character references not ready/approved.", cr)
            return {"submitted": False, "status": "BLOCKED_CHARREFS", "details": cr}

    retries_used = int(checkpoint.data.get("retries", {}).get(kernel_slug, 0))
    if retries_used >= max_retries:
        msg = f"Retry limit reached for {kernel_slug} ({retries_used}/{max_retries})."
        checkpoint.notify("CRITICAL", "RETRY_LIMIT_EXCEEDED", msg)
        return {"submitted": False, "status": "BLOCKED_RETRY_LIMIT", "reason": msg}

    dup = guard_no_duplicate_job(kaggle_client, kernel_slug, checkpoint)
    if not dup["allowed"]:
        checkpoint.notify("WARN", "DUPLICATE_JOB_BLOCKED", dup["reason"])
        return {"submitted": False, "status": "BLOCKED_DUPLICATE", "reason": dup["reason"]}

    preflight = check_gpu_quota_preflight(
        kaggle_client,
        required_gpu_seconds=required_gpu_seconds,
        founder_budget_seconds=founder_budget_seconds,
        founder_used_seconds=float(checkpoint.data.get("founder_gpu_seconds_used", 0.0)),
    )
    if not preflight["preflight_ok"]:
        checkpoint.notify("ERROR", "QUOTA_INSUFFICIENT", preflight["blocker"], preflight)
        return {"submitted": False, "status": "BLOCKED_QUOTA", "preflight": preflight}

    push_res = kaggle_client.kernels_push(str(package_dir))
    checkpoint.data.setdefault("active_jobs", {})[kernel_slug] = {
        "package_dir": str(package_dir),
        "submitted_at": utc_now_iso(),
        "estimated_gpu_seconds": required_gpu_seconds,
        "status": "QUEUED",
    }
    checkpoint.save()
    return {"submitted": True, "status": "SUBMITTED", "push_result": str(push_res), "preflight": preflight}


def poll_and_handle_job(
    kaggle_client: KaggleClientProtocol,
    kernel_slug: str,
    dest_dir: Path,
    checkpoint: CheckpointStore,
    expected_outputs: Sequence[str],
    max_retries: int = 2,
) -> Dict[str, Any]:
    """Monitor Kaggle job status; on COMPLETE download and SHA-256 verify; on ERROR record retry/alert."""
    st, failure_msg = _parse_kernel_status(kaggle_client.kernels_status(kernel_slug))
    active = checkpoint.data.setdefault("active_jobs", {})
    if st in {"QUEUED", "RUNNING"}:
        if kernel_slug in active:
            active[kernel_slug]["status"] = st
            checkpoint.save()
        return {"status": st, "completed": False}

    if st == "ERROR":
        active.pop(kernel_slug, None)
        retries = checkpoint.data.setdefault("retries", {})
        retries[kernel_slug] = int(retries.get(kernel_slug, 0)) + 1
        exhausted = retries[kernel_slug] >= max_retries
        checkpoint.notify(
            "CRITICAL" if exhausted else "WARN",
            "KERNEL_ERROR",
            f"Kernel {kernel_slug} failed (attempt {retries[kernel_slug]}/{max_retries}): {failure_msg}",
            {"failure_message": failure_msg, "exhausted": exhausted},
        )
        return {"status": "ERROR", "completed": False, "retries_used": retries[kernel_slug], "exhausted": exhausted}

    if st == "COMPLETE":
        dest_dir.mkdir(parents=True, exist_ok=True)
        kaggle_client.kernels_output(kernel_slug, str(dest_dir))
        integrity = verify_downloaded_outputs(dest_dir, expected_outputs)
        if not integrity["ok"]:
            checkpoint.notify("ERROR", "OUTPUT_INTEGRITY_FAILED", f"Missing/invalid outputs for {kernel_slug}", integrity)
            return {"status": "INTEGRITY_FAILED", "completed": False, "integrity": integrity}
        info = active.pop(kernel_slug, {})
        est_gpu = float(info.get("estimated_gpu_seconds", 0.0))
        checkpoint.data["founder_gpu_seconds_used"] = round(
            float(checkpoint.data.get("founder_gpu_seconds_used", 0.0)) + est_gpu, 2
        )
        checkpoint.data.setdefault("completed_jobs", {})[kernel_slug] = {
            "completed_at": utc_now_iso(),
            "dest_dir": str(dest_dir),
            "files": integrity["files"],
        }
        checkpoint.save()
        return {"status": "COMPLETE", "completed": True, "integrity": integrity}

    return {"status": st, "completed": False}


def verify_downloaded_outputs(dest_dir: Path, expected_outputs: Sequence[str]) -> Dict[str, Any]:
    missing: List[str] = []
    files: Dict[str, Dict[str, Any]] = {}
    for rel in expected_outputs:
        p = dest_dir / rel
        if not p.exists() or p.stat().st_size == 0:
            missing.append(rel)
            continue
        files[rel] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
    return {"ok": len(missing) == 0, "missing": missing, "files": files}


def probe_media(path: Path) -> Dict[str, Any]:
    proc = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        raise PipelineBlockedError(f"ffprobe failed for {path}: {proc.stderr[-300:]}")
    info = json.loads(proc.stdout)
    streams = info.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    dur = float(info.get("format", {}).get("duration") or 0.0)
    return {
        "duration": round(dur, 3),
        "video": {
            "codec": v.get("codec_name"),
            "width": int(v.get("width", 0)),
            "height": int(v.get("height", 0)),
            "nb_frames": int(v.get("nb_frames") or 0),
            "r_frame_rate": v.get("r_frame_rate"),
        } if v else None,
        "audio": {
            "codec": a.get("codec_name"),
            "sample_rate": int(a.get("sample_rate") or 0),
            "channels": int(a.get("channels") or 0),
        } if a else None,
    }


def _image_sharpness(arr_gray: np.ndarray) -> float:
    gx = np.diff(arr_gray, axis=1)
    gy = np.diff(arr_gray, axis=0)
    return float((np.mean(gx ** 2) + np.mean(gy ** 2)) / 2.0)


def run_visual_quality_gate(
    video_path: Path,
    min_width: int = 480,
    min_height: int = 832,
    min_duration_s: float = 2.5,
    min_motion_delta: float = 0.25,
    min_sharpness: float = 3.0,
) -> Dict[str, Any]:
    """Verify video resolution, duration, sharpness, and non-frozen frames via FFmpeg + numpy."""
    meta = probe_media(video_path)
    v = meta.get("video")
    if not v:
        return {"passed": False, "reason": "No video stream found.", "meta": meta}
    if v["width"] < min_width or v["height"] < min_height:
        return {"passed": False, "reason": f"Resolution {v['width']}x{v['height']} < {min_width}x{min_height}.", "meta": meta}
    if meta["duration"] < min_duration_s:
        return {"passed": False, "reason": f"Duration {meta['duration']}s < {min_duration_s}s.", "meta": meta}

    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        timestamps = [0.1, max(0.2, meta["duration"] * 0.5), max(0.3, meta["duration"] - 0.2)]
        arrays: List[np.ndarray] = []
        sharp_vals: List[float] = []
        for idx, ts in enumerate(timestamps):
            out_png = tdir / f"f_{idx}.png"
            subprocess.run(
                ["ffmpeg", "-y", "-ss", f"{ts:.3f}", "-i", str(video_path), "-frames:v", "1", str(out_png)],
                capture_output=True, text=True, timeout=30,
            )
            if not out_png.exists():
                return {"passed": False, "reason": f"Could not extract frame at {ts:.2f}s.", "meta": meta}
            with Image.open(out_png) as im:
                gray = np.asarray(im.convert("L"), dtype=np.float32)
            arrays.append(gray)
            sharp_vals.append(_image_sharpness(gray))

        d01 = float(np.mean(np.abs(arrays[1] - arrays[0])))
        d12 = float(np.mean(np.abs(arrays[2] - arrays[1])))
        motion = max(d01, d12)
        avg_sharp = float(np.mean(sharp_vals))
        passed = motion >= min_motion_delta and avg_sharp >= min_sharpness
        reason = None if passed else f"Visual gate failed: motion={motion:.3f} (min {min_motion_delta}), sharpness={avg_sharp:.2f} (min {min_sharpness})."
        return {
            "passed": passed,
            "reason": reason,
            "motion_delta": round(motion, 3),
            "avg_sharpness": round(avg_sharp, 3),
            "meta": meta,
        }


def run_audio_quality_gate(
    audio_or_video_path: Path,
    min_duration_s: float = 2.0,
    min_rms_dbfs: float = -45.0,
    max_peak_dbfs: float = -0.1,
) -> Dict[str, Any]:
    """Verify non-silent, non-clipping audio track using FFmpeg WAV extraction + numpy analysis."""
    with tempfile.TemporaryDirectory() as tmp:
        wav_path = Path(tmp) / "probe.wav"
        if audio_or_video_path.suffix.lower() != ".wav":
            proc = subprocess.run(
                ["ffmpeg", "-y", "-i", str(audio_or_video_path), "-vn", "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le", str(wav_path)],
                capture_output=True, text=True, timeout=30,
            )
            if proc.returncode != 0 or not wav_path.exists():
                return {"passed": False, "reason": "No valid audio stream extracted."}
        else:
            wav_path = audio_or_video_path

        with wave.open(str(wav_path), "rb") as wf:
            sr = wf.getframerate()
            n_frames = wf.getnframes()
            raw = wf.readframes(n_frames)
        dur = n_frames / float(sr) if sr > 0 else 0.0
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32767.0
        if len(samples) == 0 or dur < min_duration_s:
            return {"passed": False, "reason": f"Audio too short ({dur:.2f}s < {min_duration_s}s)."}

        rms = float(np.sqrt(np.mean(samples ** 2)))
        peak = float(np.max(np.abs(samples)))
        rms_db = 20.0 * math.log10(max(rms, 1e-9))
        peak_db = 20.0 * math.log10(max(peak, 1e-9))
        passed = rms_db >= min_rms_dbfs and peak_db <= max_peak_dbfs
        reason = None if passed else f"Audio gate failed: rms={rms_db:.2f} dBFS, peak={peak_db:.2f} dBFS."
        return {
            "passed": passed,
            "reason": reason,
            "duration_s": round(dur, 3),
            "sample_rate": sr,
            "rms_dbfs": round(rms_db, 2),
            "peak_dbfs": round(peak_db, 2),
        }


def load_episode_shot_plan(
    editing_manifest_path: Path,
    dialogue_md_path: Path,
    screenplay_md_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Parse Episode 1 editing manifest, screenplay prompts, and dialogue table into structured shot & cue plans."""
    screenplay_prompts: Dict[str, str] = {}
    if screenplay_md_path is not None and screenplay_md_path.exists():
        cur_shot: Optional[str] = None
        for ln in screenplay_md_path.read_text(encoding="utf-8").splitlines():
            sm = re.match(r"^-\s+\*\*(S\d-\d+)\s*\(", ln)
            if sm:
                cur_shot = sm.group(1).strip()
                continue
            if cur_shot:
                pm = re.search(r'(?:Image prompt|Prompt):\s*"([^"]+)"', ln)
                if pm:
                    screenplay_prompts[cur_shot] = pm.group(1).strip()
                    cur_shot = None

    shots: List[Dict[str, Any]] = []
    for line in editing_manifest_path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\|\s*(S\d-\d+)\s*\|\s*([^|]+)\|\s*([^|]+)\|\s*(\d+(?:\.\d+)?)\s*s\s*\|\s*([^|]+)\|\s*([^|]+)\|", line)
        if m:
            sid = m.group(1).strip()
            tear_active = sid >= "S3-02"
            base_desc = screenplay_prompts.get(sid) or f"{m.group(2).strip()}, {m.group(5).strip()}"
            prompt_spec = compose_cinematic_shot_prompt(sid, base_desc, tear_active=tear_active)
            grade_profile = (
                "dusk_cool" if sid.startswith("S7")
                else ("interior_soft" if sid.startswith(("S5", "S6")) else "warm_daylight")
            )
            shots.append({
                "shot_id": sid,
                "scene_desc": m.group(2).strip(),
                "timecode": m.group(3).strip(),
                "duration_s": float(m.group(4)),
                "beat": m.group(5).strip(),
                "characters": [c.strip().lower() for c in m.group(6).split(",") if c.strip()],
                "tear_active": tear_active,
                "grade_profile": grade_profile,
                "techniques_applied": prompt_spec["techniques_applied"],
                "cinematic_prompt": prompt_spec["prompt"],
                "negative_prompt": prompt_spec["negative_prompt"],
            })

    cues: List[Dict[str, Any]] = []
    for line in dialogue_md_path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\|\s*(\d+:\d+)\s*\|\s*([A-Za-z]+)\s*\|\s*\"([^\"]+)\"\s*\|\s*([^|]+)\|", line)
        if m:
            mins, secs = m.group(1).split(":")
            start_s = int(mins) * 60 + int(secs)
            cues.append({
                "timecode": m.group(1),
                "start_s": float(start_s),
                "speaker": m.group(2).strip(),
                "text": m.group(3).strip(),
                "delivery": m.group(4).strip(),
            })

    return {
        "shots": shots,
        "total_duration_s": round(sum(s["duration_s"] for s in shots), 2),
        "dialogue_cues": cues,
    }


def generate_soft_srt(cues: Sequence[Dict[str, Any]], srt_path: Path, max_end_s: float = 57.0) -> Path:
    """Create optional external soft .srt subtitles (never burned into the clean master)."""
    srt_path.parent.mkdir(parents=True, exist_ok=True)
    lines: List[str] = []
    for idx, cue in enumerate(cues, start=1):
        start_s = float(cue["start_s"])
        dur = max(1.6, min(4.2, len(cue["text"].split()) * 0.42))
        end_s = min(max_end_s - 0.1, start_s + dur)
        lines.append(f"{idx}\n{_fmt_srt_time(start_s)} --> {_fmt_srt_time(end_s)}\n{cue['speaker']}: {cue['text']}\n")
    srt_path.write_text("\n".join(lines), encoding="utf-8")
    return srt_path


def build_zero_gpu_audio_bed(
    cues: Sequence[Dict[str, Any]],
    total_duration_s: float,
    output_dir: Path,
    dialogue_wavs: Optional[Dict[int, Path]] = None,
) -> Path:
    """Generate original procedural score + ambience/SFX + dialogue track mixed with FFmpeg (zero GPU)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    music_path = output_dir / "original_score.wav"
    sfx_path = output_dir / "ambience_sfx.wav"
    mixed_path = output_dir / "episode_audio_mix.wav"

    ProceduralMusicEngine().generate_background_music("emotional_strings_piano", total_duration_s, music_path)
    ProceduralSFXEngine().generate_sfx("bird_forest_ambience", 3.0, sfx_path)

    if dialogue_wavs:
        inputs = ["-i", str(music_path), "-stream_loop", "-1", "-i", str(sfx_path)]
        filter_parts = ["[0:a]volume=0.55[m]", "[1:a]volume=0.30[s]"]
        mix_labels = ["[m]", "[s]"]
        for i, (cue_idx, wav_p) in enumerate(sorted(dialogue_wavs.items())):
            in_idx = i + 2
            delay_ms = int(round(float(cues[cue_idx]["start_s"]) * 1000))
            inputs.extend(["-i", str(wav_p)])
            lbl = f"[d{i}]"
            filter_parts.append(f"[{in_idx}:a]adelay={delay_ms}|{delay_ms},volume=1.0{lbl}")
            mix_labels.append(lbl)
        filter_parts.append(
            f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:normalize=0,alimiter=limit=0.89[out]"
        )
        cmd = ["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filter_parts), "-map", "[out]", "-t", f"{total_duration_s:.3f}", "-ar", "48000", "-ac", "2", str(mixed_path)]
    else:
        cmd = [
            "ffmpeg", "-y", "-i", str(music_path), "-stream_loop", "-1", "-i", str(sfx_path),
            "-filter_complex", "[0:a]volume=0.65[m];[1:a]volume=0.30[s];[m][s]amix=inputs=2:normalize=0,alimiter=limit=0.89[out]",
            "-map", "[out]", "-t", f"{total_duration_s:.3f}", "-ar", "48000", "-ac", "2", str(mixed_path),
        ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        raise PipelineBlockedError(f"Audio mix failed: {proc.stderr[-300:]}")
    return mixed_path


def assemble_clean_episode(
    clip_specs: Sequence[Tuple[Path, float]],
    audio_mix_path: Path,
    output_mp4: Path,
    width: int = 1080,
    height: int = 1920,
    fps: int = 16,
    cinematic_grade: bool = True,
    shot_grades: Optional[Sequence[str]] = None,
) -> Path:
    """Scale, trim/normalize, apply optional subtle FFmpeg film grade/grain, concatenate without burned subs, and mux audio."""
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        norm_clips: List[Path] = []
        for idx, (clip_p, dur_s) in enumerate(clip_specs):
            out_seg = tdir / f"seg_{idx:02d}.mp4"
            vf_parts = [
                f"scale={width}:{height}:force_original_aspect_ratio=increase",
                f"crop={width}:{height}",
                f"fps={fps}",
            ]
            if cinematic_grade:
                g_key = shot_grades[idx] if shot_grades and idx < len(shot_grades) else "warm_daylight"
                vf_parts.append(GRADE_FILTERS.get(g_key, GRADE_FILTERS["warm_daylight"]))
            vf_parts.append("format=yuv420p")
            vf = ",".join(vf_parts)
            proc = subprocess.run(
                [
                    "ffmpeg", "-y", "-i", str(clip_p), "-t", f"{dur_s:.3f}",
                    "-vf", vf, "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "18",
                    str(out_seg),
                ],
                capture_output=True, text=True, timeout=60,
            )
            if proc.returncode != 0 or not out_seg.exists():
                raise PipelineBlockedError(f"Segment normalize failed for {clip_p}: {proc.stderr[-300:]}")
            norm_clips.append(out_seg)

        concat_txt = tdir / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{c.as_posix()}'" for c in norm_clips), encoding="utf-8")
        total_dur = sum(d for _, d in clip_specs)
        proc = subprocess.run(
            [
                "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
                "-i", str(audio_mix_path),
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                "-t", f"{total_dur:.3f}", "-movflags", "+faststart", str(output_mp4),
            ],
            capture_output=True, text=True, timeout=90,
        )
        if proc.returncode != 0 or not output_mp4.exists():
            raise PipelineBlockedError(f"Episode assembly failed: {proc.stderr[-300:]}")
    return output_mp4


def create_clean_thumbnail(
    hero_image_path: Path,
    title_text: str,
    out_landscape_jpg: Path,
    out_vertical_jpg: Path,
) -> Dict[str, Any]:
    """Generate 1280x720 & 1080x1920 thumbnails from approved charref (title only, no dialogue subs)."""
    with Image.open(hero_image_path) as src:
        base = src.convert("RGB")
    results: Dict[str, Any] = {}
    for label, (tw, th), out_p in [
        ("landscape_1280x720", (1280, 720), out_landscape_jpg),
        ("vertical_1080x1920", (1080, 1920), out_vertical_jpg),
    ]:
        out_p.parent.mkdir(parents=True, exist_ok=True)
        scale = max(tw / base.width, th / base.height)
        nw, nh = int(round(base.width * scale)), int(round(base.height * scale))
        resized = base.resize((nw, nh), Image.Resampling.LANCZOS)
        left = (nw - tw) // 2
        # Keep portrait upper-frame headroom intact so character eyes/faces are never cropped in 16:9 thumbnails
        top = max(0, min(nh - th, (nh - th) // 12))
        crop = resized.crop((left, top, left + tw, top + th))
        draw = ImageDraw.Draw(crop)
        font = _load_font(68 if tw >= 1200 else 64)
        bbox = draw.textbbox((0, 0), title_text, font=font)
        text_w = bbox[2] - bbox[0]
        x = (tw - text_w) // 2
        y = int(th * 0.82)
        for dx in (-3, 0, 3):
            for dy in (-3, 0, 3):
                draw.text((x + dx, y + dy), title_text, fill=(10, 12, 18), font=font)
        draw.text((x, y), title_text, fill=(255, 224, 130), font=font)
        crop.save(out_p, format="JPEG", quality=92, optimize=True)
        results[label] = {"path": str(out_p), "sha256": sha256_file(out_p), "bytes": out_p.stat().st_size}
    return results


def write_episode_production_manifest(
    manifest_path: Path,
    episode_id: str,
    channel_slug: str,
    charrefs_verification: Dict[str, Any],
    shots: Sequence[Dict[str, Any]],
    master_path: Path,
    srt_path: Path,
    thumbnails: Dict[str, Any],
    visual_qa: Dict[str, Any],
    audio_qa: Dict[str, Any],
    gpu_seconds_used: float,
) -> Dict[str, Any]:
    """Persist verifiable production manifest with strict publishing-disabled safety metadata."""
    manifest = {
        "episode_id": episode_id,
        "channel_slug": channel_slug,
        "channel_root": CHANNEL_PATHS.get(channel_slug, "NEXUS_ANIMAL_CHANNEL"),
        "created_at": utc_now_iso(),
        "auto_publish_enabled": False,
        "founder_approval_required": True,
        "charrefs_verified": charrefs_verification,
        "shots": list(shots),
        "deliverables": {
            "master_mp4": {"path": str(master_path), "sha256": sha256_file(master_path), "bytes": master_path.stat().st_size},
            "soft_srt": {"path": str(srt_path), "sha256": sha256_file(srt_path), "bytes": srt_path.stat().st_size},
            "thumbnails": thumbnails,
        },
        "quality_gates": {"visual": visual_qa, "audio": audio_qa},
        "gpu_seconds_used": round(float(gpu_seconds_used), 2),
    }
    atomic_write_json(manifest_path, manifest)
    return manifest
