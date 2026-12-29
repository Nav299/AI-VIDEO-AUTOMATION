"""FastAPI router serving ASTRA v2 benchmark samples A-E for founder visual review.

Read-only over storage/upgrade_evidence/charlib_v2/samples_v2 (composed in
compose_samples.py). Samples are generation-quality candidates only; nothing
here feeds production/scheduler/publishing paths.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from backend.config import load_settings

router = APIRouter(prefix="/api/benchmark", tags=["benchmark-samples-v2"])

_LABELS = {
    "A_face": "A - Meera close-up acting (720x1280, silent)",
    "B_walk": "B - Adi courtyard walk, full body (480x832, silent)",
    "C_interact": "C - Two-shot dialogue interaction (480x832, Kokoro dialogue)",
    "D_reach_ti2v": "D (TI2V) - Adi bend/reach pickup (480x832, silent)",
    "D_reach_vace": "D (VACE pose-control) - Adi pickup and sit (480x832, silent)",
    "E1_wide": "E1 - Wide establishing, steps (480x832, silent)",
    "E4_react": "E4 - Meera emotional reaction (480x832, Kokoro dialogue)",
}

_SHEETS = {
    "A_face": "upgrade_evidence/charlib_v2/bench_ti2v_review/clip_A_face_contact_sheet.jpg",
    "B_walk": "upgrade_evidence/charlib_v2/bench_ti2v_review/clip_B_walk_contact_sheet.jpg",
    "D_reach_ti2v": "upgrade_evidence/charlib_v2/bench_ti2v_review/clip_D_reach_contact_sheet.jpg",
    "C_interact": "upgrade_evidence/charlib_v2/bench_wave2_review/clip_C_interact_contact_sheet.jpg",
    "E1_wide": "upgrade_evidence/charlib_v2/bench_wave2_review/clip_E1_wide_contact_sheet.jpg",
    "E4_react": "upgrade_evidence/charlib_v2/bench_wave2_review/clip_E4_react_contact_sheet.jpg",
    "D_reach_vace": "upgrade_evidence/charlib_v2/bench_wave2_review/clip_D_pickup_sit_vace13b_contact_sheet.jpg",
}


def _storage_root() -> Path:
    return load_settings().storage_dir


def _samples_dir() -> Path:
    return _storage_root() / "upgrade_evidence" / "charlib_v2" / "samples_v2"


def _load_manifest() -> Dict[str, Any]:
    path = _samples_dir() / "samples_manifest_v2.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Benchmark samples manifest not found.")
    return json.loads(path.read_text(encoding="utf-8"))


def _wave2_metrics() -> Dict[str, Any]:
    path = _storage_root() / "upgrade_evidence" / "charlib_v2" / "bench_wave2_review" / "inspect_report.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _find_sample(sample_id: str, manifest: Dict[str, Any]) -> Dict[str, Any]:
    for s in manifest.get("samples", []):
        if s.get("sample") == sample_id:
            return s
    raise HTTPException(status_code=404, detail=f"Unknown benchmark sample '{sample_id}'.")


@router.get("/samples")
def list_benchmark_samples() -> Dict[str, Any]:
    manifest = _load_manifest()
    metrics = _wave2_metrics()
    items: List[Dict[str, Any]] = []
    for s in manifest.get("samples", []):
        sid = s.get("sample", "")
        clip_name = Path(s.get("source", "")).name
        items.append(
            {
                "sample": sid,
                "label": _LABELS.get(sid, sid),
                "source": s.get("source"),
                "audio": s.get("audio"),
                "probe": s.get("probe"),
                "sha256": s.get("sha256"),
                "video_url": f"/api/benchmark/samples/{sid}/video",
                "contact_sheet_url": f"/api/benchmark/samples/{sid}/contact-sheet" if sid in _SHEETS else None,
                "metrics": metrics.get(clip_name),
            }
        )
    return {
        "note": manifest.get("note"),
        "gate": "FOUNDER VISUAL APPROVAL REQUIRED - not approved for pilot production",
        "expenditure_inr": 0,
        "count": len(items),
        "samples": items,
    }


@router.get("/samples/{sample_id}/video")
def get_benchmark_sample_video(sample_id: str):
    manifest = _load_manifest()
    s = _find_sample(sample_id, manifest)
    samples_dir = _samples_dir().resolve()
    video = (samples_dir / Path(s.get("output", "")).name).resolve()
    if not str(video).startswith(str(samples_dir)) or not video.exists():
        raise HTTPException(status_code=404, detail="Benchmark sample video not found.")
    return FileResponse(video, media_type="video/mp4")


@router.get("/samples/{sample_id}/contact-sheet")
def get_benchmark_sample_contact_sheet(sample_id: str):
    rel = _SHEETS.get(sample_id)
    if not rel:
        raise HTTPException(status_code=404, detail=f"No contact sheet for '{sample_id}'.")
    sheet = (_storage_root() / rel).resolve()
    if not sheet.exists():
        raise HTTPException(status_code=404, detail="Benchmark contact sheet not found.")
    return FileResponse(sheet, media_type="image/jpeg")
