"""Secure per-channel local YouTube OAuth 2.0 Connection Wizard (PKCE + loopback callback, zero secret leaks)."""

from __future__ import annotations

import base64
import ctypes
import ctypes.wintypes
import hashlib
import json
import os
import secrets
import sys
import tempfile
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, Optional
from urllib.parse import urlencode, urlparse

import httpx
from sqlalchemy.orm import Session

from backend.config import Settings
from backend.db_models import ChannelProfile


YOUTUBE_OAUTH_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.stem}_", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    finally:
        if os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


def _dpapi_protect(plaintext: str) -> str:
    """Encrypt secret via Windows DPAPI CryptProtectData (current user scope)."""
    if not plaintext:
        return ""
    if sys.platform != "win32":
        return plaintext
    class _DataBlob(ctypes.Structure):
        _fields_ = [("cbData", ctypes.wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    raw = plaintext.encode("utf-8")
    in_blob = _DataBlob(len(raw), ctypes.create_string_buffer(raw, len(raw)))
    out_blob = _DataBlob()
    ok = ctypes.windll.crypt32.CryptProtectData(ctypes.byref(in_blob), "NEXUS-OAuth", None, None, None, 0x01, ctypes.byref(out_blob))
    if not ok:
        raise RuntimeError("Windows DPAPI CryptProtectData failed for OAuth token storage.")
    try:
        enc_bytes = ctypes.string_at(out_blob.pbData, out_blob.cbData)
        return "dpapi:v1:" + base64.b64encode(enc_bytes).decode("ascii")
    finally:
        ctypes.windll.kernel32.LocalFree(out_blob.pbData)


def _dpapi_unprotect(stored: str) -> str:
    """Decrypt Windows DPAPI encrypted blob (backward-compatible with legacy unprefixed strings)."""
    if not stored:
        return ""
    if not stored.startswith("dpapi:v1:"):
        return stored
    if sys.platform != "win32":
        raise RuntimeError("Cannot decrypt Windows DPAPI token on non-Windows host.")
    class _DataBlob(ctypes.Structure):
        _fields_ = [("cbData", ctypes.wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    raw = base64.b64decode(stored[len("dpapi:v1:"):])
    in_blob = _DataBlob(len(raw), ctypes.create_string_buffer(raw, len(raw)))
    out_blob = _DataBlob()
    ok = ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(in_blob), None, None, None, None, 0x01, ctypes.byref(out_blob))
    if not ok:
        raise RuntimeError("Windows DPAPI CryptUnprotectData failed — reauthorize OAuth token under current Windows user.")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData).decode("utf-8")
    finally:
        ctypes.windll.kernel32.LocalFree(out_blob.pbData)


@contextmanager
def _cross_process_lock(lock_path: Path) -> Iterator[None]:
    """Acquire exclusive file lock across processes for atomic OAuth state consumption."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with open(lock_path, "a+b") as fh:
        if sys.platform == "win32":
            import msvcrt
            msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                try:
                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass
        else:
            import fcntl
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


class YouTubeOAuthWizard:
    """Manages isolated per-channel OAuth client config, DPAPI token protection, PKCE loopback flow & replay lock."""

    _SECRET_KEYS = ("client_secret", "refresh_token", "access_token")
    _PERSONAL_BLOCK_TOKENS = ("naveen roman", "naveenrom")

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.vault_dir = settings.storage_dir / "oauth_tokens"
        self.pending_path = self.vault_dir / "_pending_states.json"
        self.state_lock_path = self.vault_dir / ".oauth_state.lock"

    @staticmethod
    def _safe_slug(slug: str) -> str:
        return "".join(c for c in slug if c.isalnum() or c in {"_", "-"})

    def _channel_vault_path(self, channel_slug: str) -> Path:
        return self.vault_dir / f"{self._safe_slug(channel_slug)}.json"

    def _read_vault(self, channel_slug: str) -> Dict[str, Any]:
        p = self._channel_vault_path(channel_slug)
        if p.exists():
            try:
                raw = json.loads(p.read_text(encoding="utf-8"))
                for sk in self._SECRET_KEYS:
                    if isinstance(raw.get(sk), str) and raw[sk]:
                        raw[sk] = _dpapi_unprotect(raw[sk])
                return raw
            except Exception:
                return {}
        return {}

    def _write_vault(self, channel_slug: str, data: Dict[str, Any]) -> None:
        payload = dict(data)
        for sk in self._SECRET_KEYS:
            if isinstance(payload.get(sk), str) and payload[sk]:
                payload[sk] = _dpapi_protect(payload[sk])
        payload["protection_mode"] = "windows_dpapi_current_user" if sys.platform == "win32" else "chmod_0600_posix"
        _atomic_write_json(self._channel_vault_path(channel_slug), payload)

    def _load_pending(self) -> Dict[str, Any]:
        if self.pending_path.exists():
            try:
                return json.loads(self.pending_path.read_text(encoding="utf-8"))
            except Exception:
                return {}
        return {}

    @staticmethod
    def validate_desktop_client_json(
        raw_json: str,
        expected_project_id: Optional[str] = "nexus-ai-studio-516618",
    ) -> Dict[str, Any]:
        """Validate Google Desktop OAuth JSON structure and project ID without exposing secrets."""
        data = json.loads(raw_json)
        if "installed" in data and isinstance(data["installed"], dict):
            client_type = "installed"
            block = data["installed"]
        elif "web" in data and isinstance(data["web"], dict):
            client_type = "web"
            block = data["web"]
        else:
            client_type = "unknown"
            block = data if isinstance(data, dict) else {}

        cid = str(block.get("client_id") or "").strip()
        csec = str(block.get("client_secret") or "").strip()
        proj_id = str(block.get("project_id") or "").strip()
        redirect_uris = list(block.get("redirect_uris") or [])
        if not cid or not csec:
            raise ValueError("Invalid Google OAuth client_secret.json: missing client_id or client_secret.")
        if expected_project_id and proj_id and proj_id != expected_project_id:
            raise ValueError(
                f"OAUTH_PROJECT_MISMATCH: expected Google Cloud project '{expected_project_id}', got '{proj_id}'."
            )
        return {
            "client_type": client_type,
            "project_id": proj_id or expected_project_id,
            "redirect_uris": redirect_uris,
            "client_id": cid,
            "client_secret": csec,
        }

    @staticmethod
    def parse_client_secret_json(raw_json: str) -> tuple[str, str]:
        info = YouTubeOAuthWizard.validate_desktop_client_json(raw_json, expected_project_id=None)
        return info["client_id"], info["client_secret"]

    def import_desktop_client_to_channels(
        self,
        channels: list[ChannelProfile],
        client_json_path: Path,
        expected_project_id: str = "nexus-ai-studio-516618",
    ) -> Dict[str, Any]:
        """Import and validate Desktop OAuth client into each isolated DPAPI channel vault without printing secrets."""
        raw_json = client_json_path.read_text(encoding="utf-8")
        meta = self.validate_desktop_client_json(raw_json, expected_project_id=expected_project_id)
        if meta["client_type"] != "installed":
            raise ValueError(f"Expected Desktop ('installed') OAuth client JSON, got '{meta['client_type']}'.")

        updated_channels: list[str] = []
        for ch in channels:
            vault = self._read_vault(ch.slug)
            vault["client_id"] = meta["client_id"]
            vault["client_secret"] = meta["client_secret"]
            vault["oauth_project_id"] = meta["project_id"]
            vault["oauth_client_type"] = meta["client_type"]
            vault["oauth_client_file_name"] = client_json_path.name
            self._write_vault(ch.slug, vault)
            updated_channels.append(ch.slug)

        return {
            "validated": True,
            "project_id": meta["project_id"],
            "client_type": meta["client_type"],
            "redirect_uris": meta["redirect_uris"],
            "file_name": client_json_path.name,
            "channels_configured": updated_channels,
            "protection_mode": "windows_dpapi_current_user" if sys.platform == "win32" else "chmod_0600_posix",
        }

    def load_channel_credentials(self, channel: ChannelProfile) -> Optional[Dict[str, Any]]:
        """Return isolated credential dict strictly for target channel (vault first, then {PREFIX}_* env vars)."""
        vault = self._read_vault(channel.slug)
        if vault.get("client_id") and vault.get("client_secret") and vault.get("refresh_token"):
            return {
                "client_id": vault["client_id"],
                "client_secret": vault["client_secret"],
                "refresh_token": vault["refresh_token"],
                "access_token": vault.get("access_token"),
                "expires_at": vault.get("expires_at"),
                "source": "local_token_vault",
            }
        prefix = channel.credential_env_prefix.strip().upper()
        cid = os.getenv(f"{prefix}_CLIENT_ID", "").strip()
        csec = os.getenv(f"{prefix}_CLIENT_SECRET", "").strip()
        rtok = os.getenv(f"{prefix}_REFRESH_TOKEN", "").strip()
        if cid and csec and rtok:
            return {
                "client_id": cid,
                "client_secret": csec,
                "refresh_token": rtok,
                "access_token": None,
                "expires_at": None,
                "source": "env_vars",
            }
        return None

    @staticmethod
    def lookup_channel_identity(yt: Any, expected_handle: str = "") -> Dict[str, Any]:
        """Resolve YouTube channel ID, title, handle, and audience status safely across mine/id/forHandle."""
        resp = yt.channels().list(part="snippet,contentDetails,status", mine=True).execute()
        items = resp.get("items") or []
        if not items:
            return {"actual_channel_id": "", "actual_channel_title": "", "actual_channel_handle": "", "status": {}}
        first = items[0]
        actual_id = str(first.get("id") or "").strip()
        snippet = first.get("snippet") or {}
        actual_title = str(snippet.get("title") or "").strip()
        actual_handle = str(snippet.get("customUrl") or "").strip()
        status_obj = first.get("status") or {}

        # Google OAuth mine=true occasionally omits customUrl on newly created channels; query by id / forHandle
        if actual_id and not actual_handle:
            try:
                id_resp = yt.channels().list(part="snippet,status", id=actual_id).execute()
                id_items = id_resp.get("items") or []
                if id_items:
                    id_snip = id_items[0].get("snippet") or {}
                    actual_handle = str(id_snip.get("customUrl") or "").strip() or actual_handle
                    actual_title = str(id_snip.get("title") or "").strip() or actual_title
                    status_obj = id_items[0].get("status") or status_obj
            except Exception:
                pass
        if actual_id and not actual_handle and expected_handle:
            try:
                hdl_resp = yt.channels().list(part="id,snippet,status", forHandle=expected_handle).execute()
                hdl_items = hdl_resp.get("items") or []
                if hdl_items and str(hdl_items[0].get("id") or "").strip() == actual_id:
                    hdl_snip = hdl_items[0].get("snippet") or {}
                    actual_handle = str(hdl_snip.get("customUrl") or "").strip() or actual_handle
            except Exception:
                pass
        return {
            "actual_channel_id": actual_id,
            "actual_channel_title": actual_title,
            "actual_channel_handle": actual_handle,
            "status": status_obj,
        }

    def ensure_valid_access_token(self, channel: ChannelProfile) -> Optional[Dict[str, Any]]:
        """Return credentials for channel, proactively refreshing via DPAPI vault if expired or <5m remaining."""
        creds = self.load_channel_credentials(channel)
        if not creds:
            return None
        expires_raw = str(creds.get("expires_at") or "").strip()
        needs_refresh = not bool(creds.get("access_token"))
        if expires_raw and not needs_refresh:
            try:
                exp_dt = datetime.fromisoformat(expires_raw.replace("Z", "+00:00"))
                if exp_dt.tzinfo is None:
                    exp_dt = exp_dt.replace(tzinfo=timezone.utc)
                needs_refresh = exp_dt <= (_utc_now() + timedelta(minutes=5))
            except Exception:
                needs_refresh = True
        if needs_refresh:
            ref = self.refresh_channel_token(channel)
            if ref.get("refreshed"):
                return self.load_channel_credentials(channel)
        return creds

    def connection_status(self, channel: ChannelProfile) -> Dict[str, Any]:
        vault = self._read_vault(channel.slug)
        creds = self.load_channel_credentials(channel)
        prefix = channel.credential_env_prefix.strip().upper()
        client_configured = bool(
            (vault.get("client_id") and vault.get("client_secret"))
            or (os.getenv(f"{prefix}_CLIENT_ID", "").strip() and os.getenv(f"{prefix}_CLIENT_SECRET", "").strip())
            or (os.getenv("YOUTUBE_OAUTH_CLIENT_ID", "").strip() and os.getenv("YOUTUBE_OAUTH_CLIENT_SECRET", "").strip())
        )
        meta_defaults = {}
        try:
            meta_defaults = json.loads(channel.metadata_defaults_json or "{}")
        except Exception:
            meta_defaults = {}
        return {
            "channel_id": channel.id,
            "channel_slug": channel.slug,
            "channel_name": channel.name,
            "credential_env_prefix": prefix,
            "client_configured": client_configured,
            "oauth_configured": creds is not None,
            "credential_source": creds["source"] if creds else "none",
            "expected_channel_ref": channel.youtube_channel_ref,
            "expected_youtube_handle": meta_defaults.get("youtube_handle"),
            "verified_channel_id": vault.get("verified_channel_id"),
            "verified_channel_title": vault.get("verified_channel_title"),
            "verified_channel_handle": vault.get("verified_channel_handle"),
            "oauth_project_id": vault.get("oauth_project_id"),
            "oauth_client_type": vault.get("oauth_client_type"),
            "connected_at": vault.get("connected_at"),
            "expires_at": vault.get("expires_at"),
            "reauth_required": bool(vault.get("reauth_required", False)),
            "testing_mode_expired": bool(vault.get("testing_mode_expired", False)),
            "last_error": vault.get("last_error"),
            "scopes": vault.get("scopes") or (YOUTUBE_OAUTH_SCOPES if creds else []),
            "protection_mode": vault.get("protection_mode") or ("windows_dpapi_current_user" if sys.platform == "win32" else "chmod_0600_posix"),
            "vault_file": f"storage/oauth_tokens/{self._safe_slug(channel.slug)}.json",
            "isolation_guarantee": f"Isolated per-channel token vault ({channel.slug}.json) and {prefix}_* env vars only.",
        }

    def start_authorization(
        self,
        channel: ChannelProfile,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        client_secret_json: Optional[str] = None,
        redirect_uri: str = "http://127.0.0.1:8000/api/youtube/oauth/callback",
    ) -> Dict[str, Any]:
        """Configure channel OAuth client locally (no manual refresh token copy) and return PKCE Google auth URL."""
        vault = self._read_vault(channel.slug)
        parsed_redir = urlparse(redirect_uri)
        if parsed_redir.scheme != "http" or parsed_redir.hostname not in {"127.0.0.1", "localhost"}:
            raise ValueError("Redirect URI must target loopback host 127.0.0.1 or localhost.")
        prefix = channel.credential_env_prefix.strip().upper()

        cid = (client_id or "").strip()
        csec = (client_secret or "").strip()
        if client_secret_json and client_secret_json.strip():
            cid, csec = self.parse_client_secret_json(client_secret_json.strip())
        if not cid or not csec:
            cid = cid or str(vault.get("client_id") or os.getenv(f"{prefix}_CLIENT_ID", "") or os.getenv("YOUTUBE_OAUTH_CLIENT_ID", "")).strip()
            csec = csec or str(vault.get("client_secret") or os.getenv(f"{prefix}_CLIENT_SECRET", "") or os.getenv("YOUTUBE_OAUTH_CLIENT_SECRET", "")).strip()

        if not cid or not csec:
            raise ValueError(
                f"Provide OAuth Client ID + Client Secret (or Google client_secret.json) for channel '{channel.slug}', or set {prefix}_CLIENT_ID / _SECRET."
            )

        vault["client_id"] = cid
        vault["client_secret"] = csec
        vault["reauth_required"] = False
        vault["last_error"] = None
        self._write_vault(channel.slug, vault)

        state = secrets.token_urlsafe(24)
        code_verifier = secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(code_verifier.encode("ascii")).digest()).decode("ascii").rstrip("=")

        with _cross_process_lock(self.state_lock_path):
            pending = self._load_pending()
            cutoff = (_utc_now() - timedelta(minutes=15)).isoformat()
            pending = {k: v for k, v in pending.items() if str(v.get("created_at", "")) >= cutoff}
            pending[state] = {
                "channel_id": channel.id,
                "channel_slug": channel.slug,
                "redirect_uri": redirect_uri,
                "code_verifier": code_verifier,
                "created_at": _utc_now().isoformat(),
            }
            _atomic_write_json(self.pending_path, pending)

        params = {
            "client_id": cid,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": " ".join(YOUTUBE_OAUTH_SCOPES),
            "access_type": "offline",
            "prompt": "select_account consent",
            "include_granted_scopes": "true",
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
        auth_url = f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"
        return {
            "channel_id": channel.id,
            "channel_slug": channel.slug,
            "redirect_uri": redirect_uri,
            "state": state,
            "authorize_url": auth_url,
            "client_configured": True,
            "manual_refresh_token_copy_required": False,
        }

    def complete_callback(
        self,
        db: Session,
        code: str,
        state: str,
        token_post_fn: Optional[Callable[..., Dict[str, Any]]] = None,
        channel_lookup_fn: Optional[Callable[[str, str, str, str], Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Exchange OAuth code via PKCE + single-use replay lock, verify YouTube channel ID & store DPAPI vault token."""
        with _cross_process_lock(self.state_lock_path):
            pending = self._load_pending()
            entry = pending.pop(state, None)
            _atomic_write_json(self.pending_path, pending)
        if not entry:
            raise ValueError("Invalid, replayed, or expired OAuth state parameter. Restart authorization from the channel wizard.")
        cutoff = (_utc_now() - timedelta(minutes=15)).isoformat()
        if str(entry.get("created_at", "")) < cutoff:
            raise ValueError("OAuth state expired (>15m). Restart authorization from the channel wizard.")

        ch = db.get(ChannelProfile, entry["channel_id"])
        if not ch or ch.slug != entry["channel_slug"]:
            raise ValueError("Target channel no longer matches pending OAuth state.")

        vault = self._read_vault(ch.slug)
        cid = str(vault.get("client_id") or "").strip()
        csec = str(vault.get("client_secret") or "").strip()
        if not cid or not csec:
            raise ValueError(f"OAuth client credentials missing for channel '{ch.slug}'.")

        token_payload = {
            "code": code,
            "client_id": cid,
            "client_secret": csec,
            "redirect_uri": entry["redirect_uri"],
            "grant_type": "authorization_code",
            "code_verifier": entry["code_verifier"],
        }
        if token_post_fn is not None:
            tok = token_post_fn("https://oauth2.googleapis.com/token", token_payload)
        else:
            r = httpx.post("https://oauth2.googleapis.com/token", data=token_payload, timeout=20.0)
            r.raise_for_status()
            tok = r.json()

        access_token = str(tok.get("access_token") or "").strip()
        refresh_token = str(tok.get("refresh_token") or vault.get("refresh_token") or "").strip()
        expires_in = int(tok.get("expires_in") or 3600)
        if not access_token or not refresh_token:
            raise ValueError("Google OAuth token exchange did not return access/refresh tokens (ensure prompt=consent).")

        meta_defaults: Dict[str, Any] = {}
        try:
            meta_defaults = json.loads(ch.metadata_defaults_json or "{}")
        except Exception:
            meta_defaults = {}
        expected_handle = str(meta_defaults.get("youtube_handle") or "").strip()

        # Verify Google account owns expected YouTube channel before saving refresh token
        if channel_lookup_fn is not None:
            yt_info = channel_lookup_fn(access_token, cid, csec, refresh_token)
        else:
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build

            creds = Credentials(
                token=access_token,
                refresh_token=refresh_token,
                token_uri="https://oauth2.googleapis.com/token",
                client_id=cid,
                client_secret=csec,
                scopes=YOUTUBE_OAUTH_SCOPES,
            )
            yt = build("youtube", "v3", credentials=creds)
            yt_info = self.lookup_channel_identity(yt, expected_handle=expected_handle)
            if not yt_info.get("actual_channel_id"):
                raise ValueError("Authorized Google account has no active YouTube channel.")

        actual_id = str(yt_info.get("actual_channel_id") or "").strip()
        actual_title = str(yt_info.get("actual_channel_title") or "").strip()
        actual_handle = str(yt_info.get("actual_channel_handle") or "").strip()

        if self.is_blocked_personal_channel(actual_title, actual_handle):
            err_msg = (
                f"PERSONAL_CHANNEL_BLOCKED: Refusing to bind personal YouTube channel '{actual_title}' "
                f"({actual_handle or 'no-handle'}, {actual_id}). Select the dedicated Brand Channel for '{ch.name}'."
            )
            vault["last_error"] = err_msg
            self._write_vault(ch.slug, vault)
            raise ValueError(err_msg)

        if expected_handle and actual_handle and actual_handle.lower() != expected_handle.lower():
            err_msg = (
                f"CHANNEL_HANDLE_MISMATCH: Expected '{expected_handle}' for '{ch.name}', "
                f"got '{actual_handle}' ({actual_title}, {actual_id}). Select the matching Brand Channel and retry."
            )
            vault["last_error"] = err_msg
            self._write_vault(ch.slug, vault)
            raise ValueError(err_msg)

        # Prevent duplicate or cross-channel identity bindings across all 5 studio profiles
        other_channels = db.query(ChannelProfile).filter(ChannelProfile.id != ch.id).all()
        for other in other_channels:
            other_ref = (other.youtube_channel_ref or "").strip()
            other_vault_id = str(self._read_vault(other.slug).get("verified_channel_id") or "").strip()
            if actual_id and actual_id in {other_ref, other_vault_id}:
                err_msg = (
                    f"DUPLICATE_CHANNEL_BINDING_BLOCKED: YouTube channel '{actual_title}' ({actual_id}) "
                    f"is already connected to '{other.name}' ({other.slug}). Select the dedicated channel for '{ch.name}'."
                )
                vault["last_error"] = err_msg
                self._write_vault(ch.slug, vault)
                raise ValueError(err_msg)
            if (
                actual_title
                and other.name.strip().lower() == actual_title.strip().lower()
                and ch.name.strip().lower() != actual_title.strip().lower()
            ):
                err_msg = (
                    f"CROSS_CHANNEL_IDENTITY_MISMATCH: Selected channel '{actual_title}' matches '{other.name}', "
                    f"not '{ch.name}'. Re-run OAuth choosing '{ch.name}'."
                )
                vault["last_error"] = err_msg
                self._write_vault(ch.slug, vault)
                raise ValueError(err_msg)

        expected_ref = (ch.youtube_channel_ref or "").strip()
        is_explicit_ref = bool(expected_ref and not expected_ref.startswith("UNBOUND_"))
        if is_explicit_ref and actual_id != expected_ref:
            vault["last_error"] = f"CHANNEL_ID_MISMATCH: expected '{expected_ref}', authorized '{actual_id}' ({actual_title})."
            self._write_vault(ch.slug, vault)
            raise ValueError(vault["last_error"])

        if not is_explicit_ref and not self._title_matches_channel(ch.name, actual_title, actual_handle):
            err_msg = (
                f"INCORRECT_CHANNEL_IDENTITY: Authorized YouTube channel '{actual_title}' ({actual_handle or 'no-handle'}, {actual_id}) "
                f"does not match target profile '{ch.name}'. Select the dedicated Brand Channel for '{ch.name}' in Google's account chooser "
                f"(or create it at https://www.youtube.com/channel_switcher) and retry."
            )
            vault["last_error"] = err_msg
            self._write_vault(ch.slug, vault)
            raise ValueError(err_msg)

        if not is_explicit_ref and actual_id:
            ch.youtube_channel_ref = actual_id
            db.commit()

        vault.update(
            {
                "access_token": access_token,
                "refresh_token": refresh_token,
                "expires_at": (_utc_now() + timedelta(seconds=expires_in)).isoformat(),
                "scopes": YOUTUBE_OAUTH_SCOPES,
                "verified_channel_id": actual_id,
                "verified_channel_title": actual_title,
                "verified_channel_handle": actual_handle or None,
                "reauth_required": False,
                "testing_mode_expired": False,
                "last_error": None,
                "connected_at": _utc_now().isoformat(),
            }
        )
        self._write_vault(ch.slug, vault)
        return {
            "connected": True,
            "channel_slug": ch.slug,
            "verified_channel_id": actual_id,
            "verified_channel_title": actual_title,
            "verified_channel_handle": actual_handle or None,
            "expires_at": vault["expires_at"],
        }

    def refresh_channel_token(
        self,
        channel: ChannelProfile,
        token_post_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        creds = self.load_channel_credentials(channel)
        if not creds:
            return {"refreshed": False, "status": "NOT_CONFIGURED", "channel_slug": channel.slug}

        payload = {
            "client_id": creds["client_id"],
            "client_secret": creds["client_secret"],
            "refresh_token": creds["refresh_token"],
            "grant_type": "refresh_token",
        }
        vault = self._read_vault(channel.slug)
        try:
            if token_post_fn is not None:
                tok = token_post_fn("https://oauth2.googleapis.com/token", payload)
            else:
                r = httpx.post("https://oauth2.googleapis.com/token", data=payload, timeout=20.0)
                if r.status_code >= 400:
                    raise RuntimeError(f"OAuth token refresh failed ({r.status_code}): {r.text[:220]}")
                tok = r.json()
            expires_in = int(tok.get("expires_in") or 3600)
            vault.update(
                {
                    "client_id": creds["client_id"],
                    "client_secret": creds["client_secret"],
                    "refresh_token": tok.get("refresh_token") or creds["refresh_token"],
                    "access_token": tok.get("access_token"),
                    "expires_at": (_utc_now() + timedelta(seconds=expires_in)).isoformat(),
                    "reauth_required": False,
                    "testing_mode_expired": False,
                    "last_error": None,
                }
            )
            self._write_vault(channel.slug, vault)
            return {
                "refreshed": True,
                "status": "REFRESHED",
                "channel_slug": channel.slug,
                "expires_at": vault["expires_at"],
            }
        except Exception as exc:
            err_s = str(exc)[:220]
            testing_exp = "invalid_grant" in err_s.lower() or "expired or revoked" in err_s.lower()
            vault["reauth_required"] = True
            vault["testing_mode_expired"] = testing_exp
            vault["last_error"] = err_s
            if vault.get("client_id"):
                self._write_vault(channel.slug, vault)
            return {
                "refreshed": False,
                "status": "REAUTH_REQUIRED_TESTING_MODE_EXPIRED" if testing_exp else "REAUTH_REQUIRED",
                "testing_mode_expired": testing_exp,
                "channel_slug": channel.slug,
                "error": err_s,
            }

    @classmethod
    def is_blocked_personal_channel(cls, actual_title: str, actual_handle: str = "") -> bool:
        """Hard-block personal channels (e.g. Naveen Roman) from ever binding or receiving uploads."""
        combined = f"{actual_title} {actual_handle}".strip().lower()
        return any(tok in combined for tok in cls._PERSONAL_BLOCK_TOKENS)

    @staticmethod
    def _title_matches_channel(expected_name: str, actual_title: str, actual_handle: str = "") -> bool:
        """Verify an unbound YouTube channel title or @handle reasonably matches the intended NEXUS channel brand."""
        exp = expected_name.strip().lower()
        act = actual_title.strip().lower()
        hdl = actual_handle.strip().lower()
        if not act and not hdl:
            return False
        words = [
            w
            for w in "".join(c if c.isalnum() else " " for c in exp).split()
            if w not in {"ai", "nexus", "stories", "tales", "uncovered", "reality"}
        ]
        primary = words or [w for w in "".join(c if c.isalnum() else " " for c in exp).split() if len(w) >= 3]
        if any(tok in act or tok in hdl for tok in primary):
            return True
        if "knowledgestream" in exp and (act == "ks" or act.startswith("ks ") or "knowledgestreamai" in hdl):
            return True
        return False

    def clear_channel_binding_preserve_client(self, db: Session, channel: ChannelProfile) -> Dict[str, Any]:
        """Safely revoke/remove tokens & incorrect UC binding while preserving DPAPI Desktop OAuth client credentials."""
        vault = self._read_vault(channel.slug)
        prev_id = vault.get("verified_channel_id")
        prev_title = vault.get("verified_channel_title")
        for key in ("access_token", "refresh_token", "verified_channel_id", "verified_channel_title", "connected_at", "expires_at"):
            vault.pop(key, None)
        vault["reauth_required"] = False
        vault["testing_mode_expired"] = False
        vault["last_error"] = None
        if vault.get("client_id"):
            self._write_vault(channel.slug, vault)
        default_unbound = f"UNBOUND_YT_{channel.credential_env_prefix.replace('YT_', '').upper()}"
        if channel.slug == "knowledgestream_ai":
            default_unbound = "UNBOUND_YT_KNOWLEDGESTREAM"
        elif channel.slug == "wildheart_stories":
            default_unbound = "UNBOUND_YT_WILDHEART"
        channel.youtube_channel_ref = default_unbound
        db.commit()
        return {
            "disconnected_wrong_binding": True,
            "channel_slug": channel.slug,
            "cleared_channel_id": prev_id,
            "cleared_channel_title": prev_title,
            "reset_ref": channel.youtube_channel_ref,
            "client_preserved": bool(vault.get("client_id")),
        }

    def disconnect_channel(self, channel: ChannelProfile) -> Dict[str, Any]:
        p = self._channel_vault_path(channel.slug)
        removed = False
        if p.exists():
            p.unlink()
            removed = True
        return {
            "disconnected": True,
            "channel_slug": channel.slug,
            "vault_removed": removed,
        }
