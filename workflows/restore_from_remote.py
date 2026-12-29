"""Clean restore procedure from private GitHub repository and Kaggle backup datasets.

Restores remote asset bundles, verifies SHA-256 integrity of every file against
the recorded sha256_manifest.json, and rehydrates local directories cleanly.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from workflows.remote_backup import sha256_file, verify_restored_tar_bundle


def verify_extracted_bundle(
    extracted_subroot: Path,
    manifest_path: Path,
) -> Dict[str, Any]:
    """Verify every file in an extracted Kaggle dataset directory against sha256_manifest.json."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    missing: List[str] = []
    mismatches: List[str] = []
    verified = 0
    for rec in manifest["files"]:
        p = extracted_subroot / rec["archive_path"]
        if not p.exists():
            missing.append(rec["archive_path"])
            continue
        if p.stat().st_size != rec["bytes"] or sha256_file(p) != rec["sha256"]:
            mismatches.append(rec["archive_path"])
            continue
        verified += 1
    return {
        "ok": not missing and not mismatches and verified == manifest["file_count"],
        "verified_files": verified,
        "expected_files": manifest["file_count"],
        "missing": missing,
        "mismatches": mismatches,
        "tar_sha256": manifest.get("tar_sha256"),
    }


def clone_repo_clean(repo_url: str, dest_dir: Path, branch: str = "master") -> Dict[str, Any]:
    """Clone the private GitHub repository cleanly into dest_dir."""
    if dest_dir.exists() and any(dest_dir.iterdir()):
        raise FileExistsError(f"Destination {dest_dir} already exists and is non-empty.")
    proc = subprocess.run(
        ["git", "clone", "--branch", branch, repo_url, str(dest_dir)],
        capture_output=True,
        text=True,
        timeout=180,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git clone failed: {proc.stderr.strip()}")
    rev = subprocess.check_output(["git", "-C", str(dest_dir), "rev-parse", "HEAD"], text=True).strip()
    return {"ok": True, "repo_url": repo_url, "branch": branch, "commit": rev, "dest": str(dest_dir)}


def restore_kaggle_bundle(
    kaggle_api: Any,
    dataset_ref: str,
    bundle_tar_name: str,
    restore_root: Path,
    download_cache_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Download a Kaggle backup dataset, verify tar + per-file SHA-256, and extract to restore_root."""
    dl_dir = download_cache_dir or (restore_root / "_download_tmp" / dataset_ref.replace("/", "_"))
    dl_dir.mkdir(parents=True, exist_ok=True)
    kaggle_api.dataset_download_files(dataset_ref, path=str(dl_dir), unzip=True, quiet=False)

    tar_path = dl_dir / bundle_tar_name
    manifest_path = dl_dir / "sha256_manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(
            f"Missing sha256_manifest.json in downloaded dataset {dataset_ref}."
        )

    if tar_path.exists():
        res = verify_restored_tar_bundle(tar_path, manifest_path, restore_root)
        if res["ok"] and download_cache_dir is None:
            shutil.rmtree(dl_dir, ignore_errors=True)
        return {
            "dataset": dataset_ref,
            "restore_root": str(restore_root),
            **res,
        }

    # Kaggle extracts uploaded .tar archives into <bundle_stem>/ inside the dataset download
    bundle_stem = Path(bundle_tar_name).stem
    subroot = dl_dir / bundle_stem
    if not subroot.exists():
        raise FileNotFoundError(
            f"Neither {bundle_tar_name} nor extracted {bundle_stem}/ found in {dl_dir}."
        )
    restore_root.mkdir(parents=True, exist_ok=True)
    target_dir = restore_root / bundle_stem
    if target_dir.exists():
        shutil.rmtree(target_dir)
    shutil.move(str(subroot), str(target_dir))
    res = verify_extracted_bundle(target_dir, manifest_path)
    if res["ok"] and download_cache_dir is None:
        shutil.rmtree(dl_dir, ignore_errors=True)
    return {
        "dataset": dataset_ref,
        "restore_root": str(restore_root),
        **res,
    }
