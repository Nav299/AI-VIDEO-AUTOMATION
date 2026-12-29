"""Zero-GPU tests for remote backup packaging, SHA-256 verification, and clean restore."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from workflows.remote_backup import build_tar_bundle_with_manifest, sha256_file, verify_restored_tar_bundle
from workflows.restore_from_remote import restore_kaggle_bundle


class _FakeKaggleDatasetClient:
    def __init__(self, staged_dir: Path) -> None:
        self.staged_dir = staged_dir

    def dataset_download_files(self, dataset_ref: str, path: str, unzip: bool = True, quiet: bool = False) -> None:
        dest = Path(path)
        dest.mkdir(parents=True, exist_ok=True)
        for p in self.staged_dir.iterdir():
            if p.is_file() and p.name != "dataset-metadata.json":
                (dest / p.name).write_bytes(p.read_bytes())


class TestRemoteBackupAndRestore(unittest.TestCase):
    def test_bundle_excludes_secrets_and_restores_with_exact_sha256(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "project"
            (src / "evidence").mkdir(parents=True)
            (src / "oauth_tokens").mkdir(parents=True)
            (src / "evidence" / "clip.mp4").write_bytes(b"fake-video-bytes-12345")
            (src / "evidence" / "manifest.json").write_text('{"ok": true}', encoding="utf-8")
            (src / "oauth_tokens" / "secret.json").write_text('{"token": "do-not-backup"}', encoding="utf-8")
            (src / ".env").write_text("SECRET=1", encoding="utf-8")

            stage = root / "stage"
            man = build_tar_bundle_with_manifest(
                "test_bundle",
                [("evidence", src / "evidence"), ("oauth_tokens", src / "oauth_tokens"), ("", src / ".env")],
                stage,
            )
            self.assertEqual(man["file_count"], 2)
            arc_paths = {f["archive_path"] for f in man["files"]}
            self.assertEqual(arc_paths, {"evidence/clip.mp4", "evidence/manifest.json"})

            # Clean restore test into a separate directory
            restore_dir = root / "restored"
            client = _FakeKaggleDatasetClient(stage)
            res = restore_kaggle_bundle(client, "naveen321nrom/test-bundle", "test_bundle.tar", restore_dir)
            self.assertTrue(res["ok"])
            self.assertEqual(res["verified_files"], 2)
            self.assertEqual(
                sha256_file(restore_dir / "evidence" / "clip.mp4"),
                sha256_file(src / "evidence" / "clip.mp4"),
            )

            # Tamper detection check
            (stage / "test_bundle.tar").write_bytes(b"corrupted")
            bad = verify_restored_tar_bundle(stage / "test_bundle.tar", stage / "sha256_manifest.json", root / "bad_out")
            self.assertFalse(bad["ok"])


if __name__ == "__main__":
    unittest.main()
