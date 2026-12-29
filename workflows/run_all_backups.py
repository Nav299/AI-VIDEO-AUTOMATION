"""Upload and remotely verify all NEXUS AI Studio asset backup bundles to private Kaggle datasets."""

from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

from kaggle.api.kaggle_api_extended import KaggleApi

from workflows.remote_backup import build_tar_bundle_with_manifest, upload_bundle_to_kaggle


ROOT = Path(r"C:\Users\navee\Desktop\NEXUS-AI-STUDIO")
DESK = Path(r"C:\Users\navee\Desktop")
MANIFESTS_DIR = ROOT / "documentation" / "backup_manifests"


def verify_remote_dataset(api: KaggleApi, slug: str, tar_prefix: str, manifest_path: Path, timeout_s: int = 240) -> Dict[str, int]:
    """Wait until Kaggle finishes indexing the uploaded archive and verify every file & size."""
    deadline = time.time() + timeout_s
    last_err = None
    while time.time() < deadline:
        try:
            st = str(api.dataset_status(slug)).lower()
            if "ready" in st:
                break
        except Exception as exc:
            last_err = str(exc)
        time.sleep(10)
    else:
        raise TimeoutError(f"Dataset {slug} did not become ready within {timeout_s}s (last_err={last_err})")

    man = json.loads(manifest_path.read_text(encoding="utf-8"))
    remote_map: Dict[str, int] = {}
    token = None
    while True:
        resp = api.dataset_list_files(slug, page_token=token, page_size=200)
        for f in resp.files:
            remote_map[getattr(f, "name", "")] = int(getattr(f, "total_bytes", getattr(f, "totalBytes", 0)) or 0)
        token = getattr(resp, "next_page_token", None) or getattr(resp, "nextPageToken", None)
        if not token:
            break

    missing = []
    size_mismatch = []
    for rec in man["files"]:
        rname = f"{tar_prefix}/{rec['archive_path']}"
        if rname not in remote_map:
            missing.append(rname)
        elif remote_map[rname] != rec["bytes"]:
            size_mismatch.append((rname, rec["bytes"], remote_map[rname]))

    if missing or size_mismatch or "sha256_manifest.json" not in remote_map:
        raise RuntimeError(
            f"Verification failed for {slug}: missing={len(missing)} ({missing[:3]}), size_mismatch={len(size_mismatch)}"
        )
    return {"expected_files": man["file_count"], "remote_files": len(remote_map)}


def get_bundles() -> List[Tuple[str, str, str, List[Tuple[str, Path]]]]:
    already_ev = {
        "wildheart_repaired_master", "wildheart_wan22_final", "wildheart_v3_render", "wildheart_frames",
        "wh_origins_render_v2", "wh_origins_realism_v1", "wh_sc8_repaired.mp4",
        "nexus_cinema", "nexus_cinema_wan22_final", "nexus_cinema_repaired_master", "cinema_v3_render", "cinema_frames",
    }

    cinema_deliv_p1: List[Tuple[str, Path]] = [
        ("multi_channel/nexus_cinema", ROOT / "storage/multi_channel/nexus_cinema"),
        ("desktop", DESK / "NEXUS_CINEMA_EP01_FINAL.mp4"),
        ("desktop", DESK / "NEXUS_CINEMA_EP01_35s_INTERMEDIATE.mp4"),
        ("desktop", DESK / "NEXUS_CINEMA_EP01_THUMBNAIL.jpg"),
        ("desktop", DESK / "NEXUS-EPISODE-1-assembly.mp4"),
        ("desktop", DESK / "NEXUS_EPISODE_SCREENPLAY.md"),
        ("desktop", DESK / "QUALITY_REPORT.md"),
        ("desktop", DESK / "GPU_USAGE_REPORT.md"),
        ("desktop", DESK / "TEST_RESULTS.md"),
    ]
    for f in sorted(DESK.glob("scene*")) + sorted(DESK.glob("nexus_*")):
        if f.is_file() and f.suffix.lower() != ".zip":
            cinema_deliv_p1.append(("desktop", f))

    cinema_deliv_p2: List[Tuple[str, Path]] = [
        ("upgrade_evidence/nexus_cinema_wan22_final", ROOT / "storage/upgrade_evidence/nexus_cinema_wan22_final"),
        ("upgrade_evidence/nexus_cinema_repaired_master", ROOT / "storage/upgrade_evidence/nexus_cinema_repaired_master"),
        ("upgrade_evidence/cinema_v3_render", ROOT / "storage/upgrade_evidence/cinema_v3_render"),
        ("upgrade_evidence/cinema_frames", ROOT / "storage/upgrade_evidence/cinema_frames"),
        ("desktop/wan22_shots", DESK / "wan22_shots"),
    ]

    core_db: List[Tuple[str, Path]] = [
        ("db", ROOT / "storage/db"),
        ("character_packs", ROOT / "storage/character_packs"),
        ("jobs", ROOT / "storage/jobs"),
        ("free_workflow", ROOT / "storage/free_workflow"),
        ("multi_channel_pilots", ROOT / "storage/multi_channel_pilots"),
        ("neural_benchmarks", ROOT / "storage/neural_benchmarks"),
        ("benchmarks", ROOT / "storage/benchmarks"),
        ("kaggle_benchmarks", ROOT / "storage/kaggle_benchmarks"),
        ("test_voices", ROOT / "storage/test_voices"),
        ("instagram_reels", ROOT / "storage/instagram_reels"),
        ("scenes_3d", ROOT / "storage/scenes_3d"),
    ]
    for item in sorted((ROOT / "storage/upgrade_evidence").iterdir()):
        if item.name not in already_ev:
            arc = f"upgrade_evidence/{item.name}" if item.is_dir() else "upgrade_evidence"
            core_db.append((arc, item))

    return [
        ("cinema_evidence", "nexus-backup-cinema-evidence-v1", "NEXUS Cinema Raw Evidence Backup v1", [("upgrade_evidence/nexus_cinema", ROOT / "storage/upgrade_evidence/nexus_cinema")]),
        ("cinema_deliv_p1", "nexus-backup-cinema-deliv-p1-v1", "NEXUS Cinema Deliverables P1 Backup v1", cinema_deliv_p1),
        ("cinema_deliv_p2", "nexus-backup-cinema-deliv-p2-v1", "NEXUS Cinema Deliverables P2 Backup v1", cinema_deliv_p2),
    ]


def main() -> None:
    api = KaggleApi()
    api.authenticate()
    MANIFESTS_DIR.mkdir(parents=True, exist_ok=True)
    existing = {getattr(d, "ref", "") for d in api.dataset_list(mine=True)}

    for bundle_name, ds_slug, title, sources in get_bundles():
        full_ref = f"naveen321nrom/{ds_slug}"
        man_copy = MANIFESTS_DIR / f"{bundle_name}_sha256_manifest.json"
        if full_ref in existing and man_copy.exists():
            print(f"SKIP_ALREADY_VERIFIED {full_ref}", flush=True)
            continue

        stage = Path(os.environ["TEMP"]) / f"nexus_bk_{bundle_name}"
        if stage.exists():
            shutil.rmtree(stage)
        print(f"=== STAGING {bundle_name} -> {full_ref} ===", flush=True)
        man = build_tar_bundle_with_manifest(bundle_name, sources, stage)
        print(f"STAGED {bundle_name}: {man['file_count']} files, {man['tar_bytes']} bytes, sha={man['tar_sha256']}", flush=True)
        shutil.copy2(stage / "sha256_manifest.json", man_copy)

        res = upload_bundle_to_kaggle(api, "naveen321nrom", ds_slug, title, stage)
        print(f"UPLOADED {full_ref}: {res['action']}", flush=True)
        shutil.rmtree(stage, ignore_errors=True)

        ver = verify_remote_dataset(api, full_ref, bundle_name, man_copy, timeout_s=300)
        print(f"VERIFIED {full_ref}: {ver}", flush=True)


if __name__ == "__main__":
    main()
