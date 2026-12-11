"""Official Kaggle CLI / REST integration for pushing 480p batch notebooks and retrieving outputs."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import httpx


KAGGLE_SETUP_STEPS = [
    "1. Create or log into a free Kaggle account (https://www.kaggle.com) and phone-verify it to unlock free GPU quota (30 hrs/week).",
    "2. Open https://www.kaggle.com/settings -> scroll to 'API' -> click 'Create New Token' to download `kaggle.json`.",
    r"3. Save the token file to `C:\Users\<YOUR_USER>\.kaggle\kaggle.json` (never commit it to Git).",
    "4. Optional CLI install inside venv: `.\\.venv\\Scripts\\pip install kaggle`.",
    "5. Update `YOUR_KAGGLE_USERNAME` inside `kernel-metadata.json` (or pass it in NEXUS push request).",
    "6. Submit batch job: `kaggle kernels push -p <package_dir>`, check status: `kaggle kernels status <user>/<slug>`, fetch results: `kaggle kernels output <user>/<slug> -p ./kaggle_outputs`.",
]


class KaggleRunner:
    """Interfaces with official Kaggle CLI/API safely without storing or exposing credentials."""

    def __init__(self) -> None:
        venv_bin = Path(sys.executable).parent / ("kaggle.exe" if sys.platform == "win32" else "kaggle")
        self.kaggle_bin = shutil.which("kaggle") or (str(venv_bin) if venv_bin.exists() else None)

    @staticmethod
    def _read_kaggle_credentials() -> Optional[Tuple[str, str]]:
        env_user = os.getenv("KAGGLE_USERNAME", "").strip()
        env_key = os.getenv("KAGGLE_KEY", "").strip()
        if env_user and env_key:
            return env_user, env_key
        cfg = Path.home() / ".kaggle" / "kaggle.json"
        if cfg.exists():
            try:
                data = json.loads(cfg.read_text(encoding="utf-8"))
                u, k = str(data.get("username", "")).strip(), str(data.get("key", "")).strip()
                if u and k:
                    return u, k
            except Exception:
                return None
        return None

    def auth_status(self) -> Dict[str, Any]:
        creds = self._read_kaggle_credentials()
        return {
            "cli_installed": self.kaggle_bin is not None,
            "credentials_configured": creds is not None,
            "username": creds[0] if creds else None,
            "automated_push_available": creds is not None,
            "weekly_free_gpu_quota_hours": 30.0,
            "setup_steps": KAGGLE_SETUP_STEPS,
        }

    def push_kernel(self, package_dir: Path, kaggle_username: Optional[str] = None) -> Dict[str, Any]:
        """Push a prepared kernel package directory cleanly via official Kaggle CLI or API."""
        status = self.auth_status()
        if not status["credentials_configured"]:
            return {
                "submitted": False,
                "status": "AUTH_REQUIRED",
                "blocker": "Kaggle credentials missing (`~/.kaggle/kaggle.json` or `KAGGLE_USERNAME`/`KAGGLE_KEY`).",
                "manual_workflow": (
                    f"Upload `{package_dir / 'nexus_kaggle_t4_480p_story.ipynb'}` and `{package_dir / 'prompts.json'}` "
                    "on https://www.kaggle.com/code -> Settings -> Accelerator: GPU T4 x2 or P100 & Internet: On -> Run All."
                ),
                "setup_steps": KAGGLE_SETUP_STEPS,
            }

        meta_path = package_dir / "kernel-metadata.json"
        if not meta_path.exists():
            raise FileNotFoundError(f"Missing kernel-metadata.json in {package_dir}")

        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        username = (kaggle_username or status["username"] or "").strip()
        if "/" in str(meta.get("id", "")):
            _, slug = str(meta["id"]).split("/", 1)
            meta["id"] = f"{username}/{slug}"
            meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

        # Prevent duplicate GPU submissions if kernel is already queued or running
        cur_status = self.get_kernel_status(meta["id"])
        raw_stat = str(cur_status.get("raw") or cur_status.get("data") or "").upper()
        if any(tok in raw_stat for tok in ("QUEUED", "RUNNING")):
            return {
                "submitted": False,
                "status": "ALREADY_QUEUED_OR_RUNNING",
                "kernel_id": meta["id"],
                "blocker": f"Duplicate GPU submission prevented: kernel {meta['id']} is already active ({raw_stat[:120]}).",
            }

        if self.kaggle_bin:
            # Ensure referenced private inputs dataset exists if inputs/ folder has keyframes
            inputs_dir = package_dir / "inputs"
            ds_sources = list(meta.get("dataset_sources") or [])
            has_payload = inputs_dir.exists() and any(
                p.is_file() and p.name != "dataset-metadata.json" for p in inputs_dir.iterdir()
            )
            if has_payload and ds_sources:
                ds_id = ds_sources[0]
                ds_meta = inputs_dir / "dataset-metadata.json"
                ds_slug = ds_id.split("/", 1)[1] if "/" in ds_id else ds_id
                ds_meta.write_text(
                    json.dumps(
                        {"title": ds_slug, "id": f"{username}/{ds_slug}", "licenses": [{"name": "CC0-1.0"}]},
                        indent=2,
                    ),
                    encoding="utf-8",
                )
                # Try create private dataset first; if already exists, create a new version cleanly
                cr = subprocess.run(
                    [self.kaggle_bin, "datasets", "create", "-p", str(inputs_dir)],
                    capture_output=True, text=True, timeout=120,
                )
                if cr.returncode != 0:
                    subprocess.run(
                        [self.kaggle_bin, "datasets", "version", "-p", str(inputs_dir), "-m", "Update keyframes"],
                        capture_output=True, text=True, timeout=120,
                    )

            proc = subprocess.run(
                [self.kaggle_bin, "kernels", "push", "-p", str(package_dir), "--accelerator", "NvidiaTeslaT4"],
                capture_output=True,
                text=True,
                timeout=90,
            )
            if proc.returncode != 0:
                return {
                    "submitted": False,
                    "status": "PUSH_FAILED",
                    "blocker": (proc.stderr or proc.stdout).strip()[:400],
                    "kernel_id": meta["id"],
                }
            stdout_txt = proc.stdout.strip()
            actual_kid = meta["id"]
            m_url = re.search(r"https?://(?:www\.)?kaggle\.com/code/([A-Za-z0-9_-]+/[A-Za-z0-9_-]+)", stdout_txt)
            if m_url:
                actual_kid = m_url.group(1).lower()
            return {
                "submitted": True,
                "status": "SUBMITTED",
                "kernel_id": actual_kid,
                "message": stdout_txt,
            }

        # Official Kaggle REST API v1 push fallback if kaggle.json exists without CLI binary
        creds = self._read_kaggle_credentials()
        assert creds is not None
        code_file = package_dir / str(meta.get("code_file", "nexus_kaggle_t4_480p_story.ipynb"))
        payload = {
            "slug": meta["id"],
            "newTitle": meta["title"],
            "text": code_file.read_text(encoding="utf-8"),
            "language": "python",
            "kernelType": "notebook",
            "isPrivate": True,
            "enableGpu": True,
            "enableTpu": False,
            "enableInternet": True,
        }
        with httpx.Client(timeout=45.0, auth=creds) as client:
            resp = client.post("https://www.kaggle.com/api/v1/kernels/push", json=payload)
            if resp.status_code >= 400:
                return {
                    "submitted": False,
                    "status": "PUSH_FAILED",
                    "blocker": f"Kaggle API HTTP {resp.status_code}: {resp.text[:300]}",
                    "kernel_id": meta["id"],
                }
            return {
                "submitted": True,
                "status": "SUBMITTED",
                "kernel_id": meta["id"],
                "response": resp.json(),
            }

    def get_kernel_status(self, kernel_id: str) -> Dict[str, Any]:
        status = self.auth_status()
        if not status["credentials_configured"]:
            return {"status": "AUTH_REQUIRED", "kernel_id": kernel_id}
        if self.kaggle_bin:
            proc = subprocess.run(
                [self.kaggle_bin, "kernels", "status", kernel_id],
                capture_output=True,
                text=True,
                timeout=30,
            )
            return {
                "kernel_id": kernel_id,
                "status": "OK" if proc.returncode == 0 else "ERROR",
                "raw": (proc.stdout or proc.stderr).strip(),
            }
        creds = self._read_kaggle_credentials()
        assert creds is not None
        with httpx.Client(timeout=30.0, auth=creds) as client:
            resp = client.get("https://www.kaggle.com/api/v1/kernels/status", params={"userName": kernel_id.split("/")[0], "kernelSlug": kernel_id.split("/")[1]})
            return {"kernel_id": kernel_id, "http_status": resp.status_code, "data": resp.json() if resp.status_code == 200 else resp.text[:300]}

    def download_kernel_output(self, kernel_id: str, output_dir: Path) -> Dict[str, Any]:
        status = self.auth_status()
        if not status["credentials_configured"]:
            return {"downloaded": False, "status": "AUTH_REQUIRED", "setup_steps": KAGGLE_SETUP_STEPS}
        output_dir.mkdir(parents=True, exist_ok=True)
        if not self.kaggle_bin:
            return {
                "downloaded": False,
                "status": "CLI_REQUIRED_FOR_OUTPUT_PULL",
                "message": "Install `kaggle` CLI inside .venv (`pip install kaggle`) or download outputs manually from Kaggle UI.",
            }
        proc = subprocess.run(
            [self.kaggle_bin, "kernels", "output", kernel_id, "-p", str(output_dir)],
            capture_output=True,
            text=True,
            timeout=180,
        )
        files = [str(p) for p in output_dir.rglob("*") if p.is_file()]
        return {
            "downloaded": proc.returncode == 0,
            "kernel_id": kernel_id,
            "files": files,
            "raw": (proc.stdout or proc.stderr).strip()[:400],
        }
