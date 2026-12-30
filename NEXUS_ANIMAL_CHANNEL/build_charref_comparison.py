#!/usr/bin/env python3
"""Zero-GPU character reference audit & v3-vs-v4 visual comparison tool.

Preserves existing v3 assets untouched, computes sharpness and inter-view pose
diversity metrics, and generates side-by-side comparison sheets when v4 outputs
are staged in a separate directory (e.g. `_v4_staging/`).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
from PIL import Image, ImageDraw, ImageFont


CHARACTERS = ("chintu", "amma", "raja", "sheru")
VIEWS = ("front", "three_quarter", "side_profile", "full_body", "facial")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_sharpness(gray: np.ndarray) -> float:
    gx = np.diff(gray, axis=1)
    gy = np.diff(gray, axis=0)
    return float((np.mean(gx ** 2) + np.mean(gy ** 2)) / 2.0)


def measure_character_pack(pack_dir: Path) -> Dict[str, Any]:
    """Measure resolution, sharpness, SHA-256, and inter-view diversity against front.png."""
    results: Dict[str, Any] = {}
    for cid in CHARACTERS:
        cdir = pack_dir / cid
        front_p = cdir / "front.png"
        if not front_p.exists():
            results[cid] = {"present": False}
            continue
        with Image.open(front_p) as im:
            front_gray = np.asarray(im.convert("L").resize((256, 384), Image.Resampling.BILINEAR), dtype=np.float32)

        views_info: Dict[str, Any] = {}
        deltas: List[float] = []
        for view in VIEWS:
            vp = cdir / f"{view}.png"
            if not vp.exists():
                views_info[view] = {"present": False}
                continue
            with Image.open(vp) as im:
                w, h = im.size
                gray_full = np.asarray(im.convert("L"), dtype=np.float32)
                gray_cmp = np.asarray(im.convert("L").resize((256, 384), Image.Resampling.BILINEAR), dtype=np.float32)
            delta = float(np.mean(np.abs(gray_cmp - front_gray))) if view != "front" else 0.0
            if view != "front":
                deltas.append(delta)
            views_info[view] = {
                "present": True,
                "size": f"{w}x{h}",
                "bytes": vp.stat().st_size,
                "sha256": sha256_file(vp),
                "mean_luma": round(float(np.mean(gray_full)), 2),
                "sharpness": round(compute_sharpness(gray_full), 2),
                "delta_vs_front": round(delta, 2),
            }

        results[cid] = {
            "present": True,
            "mean_inter_view_delta": round(float(np.mean(deltas)), 2) if deltas else 0.0,
            "views": views_info,
        }
    return results


def build_facial_contact_sheet(pack_dir: Path, out_path: Path) -> Path:
    """Render a 4-panel facial close-up contact sheet without modifying source files."""
    tw, th, pad, hdr = 384, 576, 16, 44
    sheet = Image.new("RGB", (len(CHARACTERS) * tw + (len(CHARACTERS) + 1) * pad, th + hdr + pad), (18, 18, 18))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for i, cid in enumerate(CHARACTERS):
        fp = pack_dir / cid / "facial.png"
        x = pad + i * (tw + pad)
        draw.text((x + 8, 12), f"{cid.upper()} (FACIAL)", fill=(240, 240, 240), font=font)
        if fp.exists():
            with Image.open(fp) as im:
                tile = im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            sheet.paste(tile, (x, hdr))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, optimize=True)
    return out_path


def build_side_by_side_comparison(
    v3_dir: Path,
    v4_dir: Path,
    out_dir: Path,
    views: Sequence[str] = ("front", "three_quarter", "side_profile", "full_body", "facial"),
) -> Dict[str, Any]:
    """Generate per-character v3-vs-v4 comparison PNGs and JSON metric report."""
    out_dir.mkdir(parents=True, exist_ok=True)
    m_v3 = measure_character_pack(v3_dir)
    m_v4 = measure_character_pack(v4_dir)
    tw, th, pad, hdr = 240, 360, 12, 36
    sheets: Dict[str, str] = {}

    for cid in CHARACTERS:
        cols = len(views)
        w = cols * tw + (cols + 1) * pad
        h = 2 * th + 3 * pad + hdr * 2
        canvas = Image.new("RGB", (w, h), (16, 18, 22))
        draw = ImageDraw.Draw(canvas)
        font = ImageFont.load_default()
        for cidx, view in enumerate(views):
            x = pad + cidx * (tw + pad)
            for ridx, (ver, base_dir) in enumerate([("v3", v3_dir), ("v4", v4_dir)]):
                y_lbl = pad + ridx * (th + hdr + pad)
                y_img = y_lbl + hdr
                draw.text((x + 4, y_lbl + 10), f"{cid.upper()} {ver} {view}", fill=(235, 235, 235), font=font)
                vp = base_dir / cid / f"{view}.png"
                if vp.exists():
                    with Image.open(vp) as im:
                        tile = im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
                    canvas.paste(tile, (x, y_img))
        sp = out_dir / f"{cid}_v3_vs_v4.png"
        canvas.save(sp, optimize=True)
        sheets[cid] = str(sp)

    report = {
        "v3_metrics": m_v3,
        "v4_metrics": m_v4,
        "comparison_sheets": sheets,
    }
    report_path = out_dir / "v3_vs_v4_comparison_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return {"report_path": str(report_path), "sheets": sheets, "v3_metrics": m_v3, "v4_metrics": m_v4}


def main() -> None:
    packs = Path(r"C:\Users\navee\Desktop\NEXUS-AI-STUDIO\NEXUS_ANIMAL_CHANNEL\character_packs\nexus_cinema")
    v3_metrics = measure_character_pack(packs)
    (packs / "v3_baseline_metrics.json").write_text(json.dumps(v3_metrics, indent=2), encoding="utf-8")
    facial_sheet = build_facial_contact_sheet(packs, packs / "v3_facial_contact_sheet.png")
    print("V3_BASELINE_WRITTEN:", packs / "v3_baseline_metrics.json")
    print("V3_FACIAL_SHEET:", facial_sheet)
    for cid, info in v3_metrics.items():
        print(f"  {cid}: mean_inter_view_delta={info.get('mean_inter_view_delta')}")


if __name__ == "__main__":
    main()
