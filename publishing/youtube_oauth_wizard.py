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
    def parse_client_secret_json(raw_json: str) -> tuple[str, str]:
        data = json.loads(raw_json)
        block = data.get("installed") or data.get("web") or data
        cid = str(block.get("client_id") or "").strip()
        csec = str(block.get("client_secret") or "").strip()
        if not cid or not csec:
            raise ValueError("Invalid Google OAuth client_secret.json: missing client_id or client_secret.")
        return cid, csec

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

    def connection_status(self, channel: ChannelProfile) -> Dict[str, Any]:
        vault = self._read_vault(channel.slug)
        creds = self.load_channel_credentials(channel)
        prefix = channel.credential_env_prefix.strip().upper()
        client_configured = bool(
            (vault.get("client_id") and vault.get("client_secret"))
            or (os.getenv(f"{prefix}_CLIENT_ID", "").strip() and os.getenv(f"{prefix}_CLIENT_SECRET", "").strip())
            or (os.getenv("YOUTUBE_OAUTH_CLIENT_ID", "").strip() and os.getenv("YOUTUBE_OAUTH_CLIENT_SECRET", "").strip())
        )
        return {
            "channel_id": channel.id,
            "channel_slug": channel.slug,
            "channel_name": channel.name,
            "credential_env_prefix": prefix,
            "client_configured": client_configured,
            "oauth_configured": creds is not None,
            "credential_source": creds["source"] if creds else "none",
            "expected_channel_ref": channel.youtube_channel_ref,
            "verified_channel_id": vault.get("verified_channel_id"),
            "verified_channel_title": vault.get("verified_channel_title"),
            "expires_at": vault.get("expires_at"),
            "reauth_required": bool(vault.get("reauth_required", False)),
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
            "prompt": "consent",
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
            resp = yt.channels().list(part="snippet,contentDetails", mine=True).execute()
            items = resp.get("items") or []
            if not items:
                raise ValueError("Authorized Google account has no active YouTube channel.")
            yt_info = {
                "actual_channel_id": str(items[0].get("id") or ""),
                "actual_channel_title": str((items[0].get("snippet") or {}).get("title") or ""),
            }

        actual_id = str(yt_info.get("actual_channel_id") or "").strip()
        actual_title = str(yt_info.get("actual_channel_title") or "").strip()
        expected_ref = (ch.youtube_channel_ref or "").strip()
        is_explicit_ref = bool(expected_ref and not expected_ref.startswith("UNBOUND_"))
        if is_explicit_ref and actual_id != expected_ref:
            vault["last_error"] = f"CHANNEL_ID_MISMATCH: expected '{expected_ref}', authorized '{actual_id}' ({actual_title})."
            self._write_vault(ch.slug, vault)
            raise ValueError(vault["last_error"])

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
                "reauth_required": False,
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
                r.raise_for_status()
                tok = r.json()
            expires_in = int(tok.get("expires_in") or 3600)
            vault.update(
                {
                    "client_id": creds["client_id"],
                    "client_secret": creds["client_secret"],
                    "refresh_token": creds["refresh_token"],
                    "access_token": tok.get("access_token"),
                    "expires_at": (_utc_now() + timedelta(seconds=expires_in)).isoformat(),
                    "reauth_required": False,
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
            vault["reauth_required"] = True
            vault["last_error"] = str(exc)[:220]
            if vault.get("client_id"):
                self._write_vault(channel.slug, vault)
            return {
                "refreshed": False,
                "status": "REAUTH_REQUIRED",
                "channel_slug": channel.slug,
                "error": str(exc)[:220],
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
