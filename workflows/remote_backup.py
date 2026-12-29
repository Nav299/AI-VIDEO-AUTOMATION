"""Remote asset backup, SHA-256 manifest generation, and clean restore verification."""

from __future__ import annotations

import hashlib
import json
import shutil
import tarfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


EXCLUDED_SUBSTRINGS = (
    "oauth_tokens",
    ".studio_admin_token",
    ".scheduler.lock",
    ".env",
    "kaggle.json",
    "__pycache__",
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_excluded(path: Path) -> bool:
    s = path.as_posix().lower()
    return any(tok in s for tok in EXCLUDED_SUBSTRINGS)


def build_tar_bundle_with_manifest(
    bundle_name: str,
    sources: Sequence[Tuple[str, Path]],
    stage_dir: Path,
) -> Dict[str, Any]:
    """Package source paths into a single uncompressed tar + SHA-256 manifest in stage_dir."""
    stage_dir.mkdir(parents=True, exist_ok=True)
    tar_path = stage_dir / f"{bundle_name}.tar"
    manifest_path = stage_dir / "sha256_manifest.json"
    entries: List[Dict[str, Any]] = []
    total_bytes = 0
    seen_arcnames: set[str] = set()

    with tarfile.open(tar_path, "w") as tf:
        for arc_prefix, src in sources:
            if not src.exists():
                continue
            if src.is_file():
                if _is_excluded(src):
                    continue
                arcname = f"{arc_prefix}/{src.name}" if arc_prefix else src.name
                if arcname in seen_arcnames:
                    continue
                seen_arcnames.add(arcname)
                tf.add(src, arcname=arcname, recursive=False)
                sz = src.stat().st_size
                total_bytes += sz
                entries.append({
                    "archive_path": arcname,
                    "source_path": str(src),
                    "bytes": sz,
                    "sha256": sha256_file(src),
                })
            elif src.is_dir():
                for f in sorted(src.rglob("*")):
                    if not f.is_file() or _is_excluded(f):
                        continue
                    rel = f.relative_to(src).as_posix()
                    arcname = f"{arc_prefix}/{rel}" if arc_prefix else rel
                    if arcname in seen_arcnames:
                        continue
                    seen_arcnames.add(arcname)
                    tf.add(f, arcname=arcname, recursive=False)
                    sz = f.stat().st_size
                    total_bytes += sz
                    entries.append({
                        "archive_path": arcname,
                        "source_path": str(f),
                        "bytes": sz,
                        "sha256": sha256_file(f),
                    })

    manifest = {
        "bundle_name": bundle_name,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "file_count": len(entries),
        "total_source_bytes": total_bytes,
        "tar_file": tar_path.name,
        "tar_bytes": tar_path.stat().st_size,
        "tar_sha256": sha256_file(tar_path),
        "files": entries,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def upload_bundle_to_kaggle(
    kaggle_api: Any,
    owner: str,
    dataset_slug: str,
    title: str,
    stage_dir: Path,
    version_notes: str = "Verified remote backup with SHA-256 manifest",
) -> Dict[str, Any]:
    """Create or update a private Kaggle dataset for the staged bundle."""
    meta = {
        "title": title,
        "id": f"{owner}/{dataset_slug}",
        "licenses": [{"name": "CC0-1.0"}],
        "isPrivate": True,
    }
    (stage_dir / "dataset-metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    existing_refs = {getattr(d, "ref", "") for d in kaggle_api.dataset_list(mine=True)}
    full_id = f"{owner}/{dataset_slug}"
    if full_id in existing_refs:
        res = kaggle_api.dataset_create_version(
            str(stage_dir), version_notes=version_notes, dir_mode="skip", quiet=False
        )
        action = "version_updated"
    else:
        res = kaggle_api.dataset_create_new(
            str(stage_dir), public=False, dir_mode="skip", quiet=False
        )
        action = "created_private"
    return {"dataset": full_id, "action": action, "response": str(res)}


def verify_restored_tar_bundle(
    tar_path: Path,
    manifest_path: Path,
    extract_dir: Path,
    expected_tar_sha256: Optional[str] = None,
) -> Dict[str, Any]:
    """Verify tar SHA-256, extract to extract_dir, and check every file size + SHA-256."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    actual_tar_sha = sha256_file(tar_path)
    if expected_tar_sha256 and actual_tar_sha != expected_tar_sha256:
        return {"ok": False, "reason": "tar sha256 mismatch"}
    if actual_tar_sha != manifest["tar_sha256"]:
        return {"ok": False, "reason": "tar sha256 mismatch against manifest"}

    extract_dir.mkdir(parents=True, exist_ok=True)
    with tarfile.open(tar_path, "r") as tf:
        tf.extractall(extract_dir)

    mismatches: List[str] = []
    missing: List[str] = []
    verified = 0
    for rec in manifest["files"]:
        p = extract_dir / rec["archive_path"]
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
        "tar_sha256": actual_tar_sha,
    }
