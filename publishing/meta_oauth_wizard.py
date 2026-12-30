"""Secure per-channel local Meta (Facebook Pages & Instagram Professional) OAuth 2.0 Wizard.

Reuses the existing Windows DPAPI / 0600 vault protection and cross-process replay lock from
YouTubeOAuthWizard without sharing tokens across channels or exposing secrets in API responses.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import urlencode, urlparse

import httpx
from sqlalchemy.orm import Session

from backend.config import Settings
from backend.db_models import ChannelProfile
from publishing.youtube_oauth_wizard import (
    _atomic_write_json,
    _cross_process_lock,
    _dpapi_protect,
    _dpapi_unprotect,
)


META_OAUTH_SCOPES = [
    "pages_show_list",
    "pages_read_engagement",
    "pages_manage_posts",
    "instagram_basic",
    "instagram_content_publish",
]


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _b64url_decode(segment: str) -> bytes:
    pad = "=" * ((4 - len(segment) % 4) % 4)
    return base64.urlsafe_b64decode(segment + pad)


class MetaOAuthWizard:
    """Isolated per-channel Meta Business OAuth wizard, DPAPI token vault, discovery & deletion handler."""

    _SECRET_KEYS = ("app_secret", "user_access_token", "page_access_token")

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.vault_dir = settings.storage_dir / "oauth_tokens"
        self.pending_path = self.vault_dir / "_meta_pending_states.json"
        self.state_lock_path = self.vault_dir / ".meta_oauth_state.lock"
        self.deletions_path = self.vault_dir / "_meta_deletions.json"
        self.graph_version = os.getenv("META_GRAPH_API_VERSION", "v22.0").strip() or "v22.0"

    @staticmethod
    def _safe_slug(slug: str) -> str:
        return "".join(c for c in slug if c.isalnum() or c in {"_", "-"})

    @staticmethod
    def channel_meta_env_prefix(channel: ChannelProfile) -> str:
        yt_pref = (channel.credential_env_prefix or "").strip().upper()
        if yt_pref.startswith("YT_"):
            return "META_" + yt_pref[3:]
        return f"META_{MetaOAuthWizard._safe_slug(channel.slug).upper()}"

    def _channel_vault_path(self, channel_slug: str) -> Path:
        return self.vault_dir / f"meta_{self._safe_slug(channel_slug)}.json"

    def _read_vault(self, channel_slug: str) -> Dict[str, Any]:
        p = self._channel_vault_path(channel_slug)
        if not p.exists():
            return {}
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            for sk in self._SECRET_KEYS:
                if isinstance(raw.get(sk), str) and raw[sk]:
                    raw[sk] = _dpapi_unprotect(raw[sk])
            raw_ptoks = raw.get("discovered_page_tokens")
            if isinstance(raw_ptoks, dict):
                raw["discovered_page_tokens"] = {
                    str(k): _dpapi_unprotect(str(v)) if isinstance(v, str) and v else ""
                    for k, v in raw_ptoks.items()
                }
            return raw
        except Exception:
            return {}

    def _write_vault(self, channel_slug: str, data: Dict[str, Any]) -> None:
        payload = dict(data)
        for sk in self._SECRET_KEYS:
            if isinstance(payload.get(sk), str) and payload[sk]:
                payload[sk] = _dpapi_protect(payload[sk])
        raw_ptoks = payload.get("discovered_page_tokens")
        if isinstance(raw_ptoks, dict):
            payload["discovered_page_tokens"] = {
                str(k): _dpapi_protect(str(v)) if isinstance(v, str) and v else ""
                for k, v in raw_ptoks.items()
            }
        payload["protection_mode"] = "windows_dpapi_current_user" if sys.platform == "win32" else "chmod_0600_posix"
        _atomic_write_json(self._channel_vault_path(channel_slug), payload)

    def _load_pending(self) -> Dict[str, Any]:
        if self.pending_path.exists():
            try:
                return json.loads(self.pending_path.read_text(encoding="utf-8"))
            except Exception:
                return {}
        return {}

    def _resolve_app_credentials(
        self,
        channel: ChannelProfile,
        app_id: Optional[str] = None,
        app_secret: Optional[str] = None,
        config_id: Optional[str] = None,
    ) -> Dict[str, str]:
        vault = self._read_vault(channel.slug)
        prefix = self.channel_meta_env_prefix(channel)
        resolved_id = (
            (app_id or "").strip()
            or str(vault.get("app_id") or "").strip()
            or os.getenv(f"{prefix}_APP_ID", "").strip()
            or (self.settings.meta_app_id or "").strip()
        )
        resolved_secret = (
            (app_secret or "").strip()
            or str(vault.get("app_secret") or "").strip()
            or os.getenv(f"{prefix}_APP_SECRET", "").strip()
            or (self.settings.meta_app_secret or "").strip()
        )
        resolved_cfg = (
            (config_id or "").strip()
            or str(vault.get("config_id") or "").strip()
            or os.getenv(f"{prefix}_LOGIN_CONFIG_ID", "").strip()
            or os.getenv("META_LOGIN_CONFIG_ID", "").strip()
        )
        return {"app_id": resolved_id, "app_secret": resolved_secret, "config_id": resolved_cfg}

    def load_channel_credentials(self, channel: ChannelProfile) -> Optional[Dict[str, Any]]:
        """Load isolated Meta credentials strictly for the target channel (never cross-channel fallback)."""
        vault = self._read_vault(channel.slug)
        prefix = self.channel_meta_env_prefix(channel)
        if vault.get("app_id") and vault.get("app_secret") and (vault.get("page_access_token") or vault.get("user_access_token")):
            return {
                "app_id": vault["app_id"],
                "app_secret": vault["app_secret"],
                "user_access_token": vault.get("user_access_token"),
                "page_access_token": vault.get("page_access_token"),
                "bound_page_id": vault.get("bound_page_id"),
                "bound_page_name": vault.get("bound_page_name"),
                "bound_ig_user_id": vault.get("bound_ig_user_id"),
                "bound_ig_username": vault.get("bound_ig_username"),
                "expires_at": vault.get("expires_at"),
                "source": "local_meta_token_vault",
            }
        # Isolated per-channel env vars only (do NOT fall back to global single-account tokens for multi-channel)
        app_id = os.getenv(f"{prefix}_APP_ID", "").strip() or (self.settings.meta_app_id or "").strip()
        app_secret = os.getenv(f"{prefix}_APP_SECRET", "").strip() or (self.settings.meta_app_secret or "").strip()
        page_token = os.getenv(f"{prefix}_PAGE_ACCESS_TOKEN", "").strip()
        page_id = os.getenv(f"{prefix}_PAGE_ID", "").strip()
        ig_id = os.getenv(f"{prefix}_IG_USER_ID", "").strip()
        if app_id and app_secret and page_token and (page_id or ig_id):
            return {
                "app_id": app_id,
                "app_secret": app_secret,
                "user_access_token": os.getenv(f"{prefix}_USER_ACCESS_TOKEN", "").strip() or None,
                "page_access_token": page_token,
                "bound_page_id": page_id or None,
                "bound_page_name": os.getenv(f"{prefix}_PAGE_NAME", "").strip() or None,
                "bound_ig_user_id": ig_id or None,
                "bound_ig_username": os.getenv(f"{prefix}_IG_USERNAME", "").strip() or None,
                "expires_at": None,
                "source": "channel_env_vars",
            }
        return None

    def connection_status(self, channel: ChannelProfile) -> Dict[str, Any]:
        """Return safe non-secret Meta connection & asset status for one NEXUS channel."""
        vault = self._read_vault(channel.slug)
        creds = self.load_channel_credentials(channel)
        resolved = self._resolve_app_credentials(channel)
        prefix = self.channel_meta_env_prefix(channel)
        return {
            "channel_id": channel.id,
            "channel_slug": channel.slug,
            "channel_name": channel.name,
            "credential_env_prefix": prefix,
            "app_configured": bool(resolved["app_id"] and resolved["app_secret"]),
            "has_config_id": bool(resolved["config_id"]),
            "oauth_configured": creds is not None,
            "credential_source": creds["source"] if creds else "none",
            "page_connected": bool(creds and creds.get("bound_page_id") and creds.get("page_access_token")),
            "instagram_connected": bool(creds and creds.get("bound_ig_user_id") and creds.get("page_access_token")),
            "bound_page_id": (creds or {}).get("bound_page_id") or vault.get("bound_page_id"),
            "bound_page_name": (creds or {}).get("bound_page_name") or vault.get("bound_page_name"),
            "bound_ig_user_id": (creds or {}).get("bound_ig_user_id") or vault.get("bound_ig_user_id"),
            "bound_ig_username": (creds or {}).get("bound_ig_username") or vault.get("bound_ig_username"),
            "discovered_accounts_count": len(vault.get("discovered_accounts") or []),
            "discovered_accounts": vault.get("discovered_accounts") or [],
            "connected_at": vault.get("connected_at"),
            "expires_at": vault.get("expires_at"),
            "scopes": vault.get("scopes") or (META_OAUTH_SCOPES if creds else []),
            "last_error": vault.get("last_error"),
            "graph_api_version": self.graph_version,
            "vault_file": f"storage/oauth_tokens/meta_{self._safe_slug(channel.slug)}.json",
            "isolation_guarantee": f"Isolated per-channel Meta vault (meta_{channel.slug}.json) and {prefix}_* env vars only.",
        }

    def start_authorization(
        self,
        channel: ChannelProfile,
        app_id: Optional[str] = None,
        app_secret: Optional[str] = None,
        config_id: Optional[str] = None,
        redirect_uri: str = "http://127.0.0.1:8000/api/meta/oauth/callback",
    ) -> Dict[str, Any]:
        """Configure channel Meta App credentials locally and return Facebook Login for Business OAuth URL."""
        parsed = urlparse(redirect_uri)
        if parsed.scheme not in {"http", "https"}:
            raise ValueError("Redirect URI must use http or https.")
        if parsed.scheme == "http" and parsed.hostname not in {"127.0.0.1", "localhost"}:
            raise ValueError("HTTP redirect URI is restricted to loopback hosts (127.0.0.1 / localhost).")

        resolved = self._resolve_app_credentials(channel, app_id=app_id, app_secret=app_secret, config_id=config_id)
        prefix = self.channel_meta_env_prefix(channel)
        if not resolved["app_id"] or not resolved["app_secret"]:
            raise ValueError(
                f"Provide Meta Business App ID & App Secret for '{channel.slug}', or set {prefix}_APP_ID / {prefix}_APP_SECRET (or META_APP_ID / META_APP_SECRET)."
            )

        vault = self._read_vault(channel.slug)
        vault["app_id"] = resolved["app_id"]
        vault["app_secret"] = resolved["app_secret"]
        if resolved["config_id"]:
            vault["config_id"] = resolved["config_id"]
        vault["last_error"] = None
        self._write_vault(channel.slug, vault)

        state = secrets.token_urlsafe(24)
        with _cross_process_lock(self.state_lock_path):
            pending = self._load_pending()
            cutoff = (_utc_now() - timedelta(minutes=15)).isoformat()
            pending = {k: v for k, v in pending.items() if str(v.get("created_at", "")) >= cutoff}
            pending[state] = {
                "channel_id": channel.id,
                "channel_slug": channel.slug,
                "redirect_uri": redirect_uri,
                "created_at": _utc_now().isoformat(),
            }
            _atomic_write_json(self.pending_path, pending)

        params: Dict[str, str] = {
            "client_id": resolved["app_id"],
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "state": state,
        }
        if resolved["config_id"]:
            # Facebook Login for Business Configuration ID encapsulates permissions + Page/IG asset selection
            params["config_id"] = resolved["config_id"]
        else:
            params["scope"] = ",".join(META_OAUTH_SCOPES)

        auth_url = f"https://www.facebook.com/{self.graph_version}/dialog/oauth?{urlencode(params)}"
        return {
            "channel_id": channel.id,
            "channel_slug": channel.slug,
            "redirect_uri": redirect_uri,
            "state": state,
            "authorize_url": auth_url,
            "uses_business_config_id": bool(resolved["config_id"]),
            "app_configured": True,
        }

    @staticmethod
    def _normalize_discovered_pages(pages_payload: Dict[str, Any]) -> tuple[List[Dict[str, Any]], Dict[str, str]]:
        """Extract safe Page/IG account summaries plus an internal Page ID -> token map."""
        summaries: List[Dict[str, Any]] = []
        token_map: Dict[str, str] = {}
        for item in pages_payload.get("data") or []:
            pid = str(item.get("id") or "").strip()
            if not pid:
                continue
            pname = str(item.get("name") or "").strip()
            ptok = str(item.get("access_token") or "").strip()
            tasks = [str(t) for t in (item.get("tasks") or [])]
            ig_obj = item.get("instagram_business_account") or {}
            ig_id = str(ig_obj.get("id") or "").strip() or None
            ig_username = str(ig_obj.get("username") or "").strip() or None
            ig_name = str(ig_obj.get("name") or "").strip() or None
            if ptok:
                token_map[pid] = ptok
            summaries.append({
                "page_id": pid,
                "page_name": pname,
                "can_create_content": ("CREATE_CONTENT" in tasks) if tasks else True,
                "tasks": tasks,
                "ig_user_id": ig_id,
                "ig_username": ig_username,
                "ig_name": ig_name,
                "has_page_token": bool(ptok),
            })
        return summaries, token_map

    def complete_callback(
        self,
        db: Session,
        code: str,
        state: str,
        graph_get_fn: Optional[Callable[[str, Dict[str, Any]], Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Exchange Meta auth code, obtain long-lived token, discover Facebook Pages & IG accounts, and store DPAPI vault."""
        with _cross_process_lock(self.state_lock_path):
            pending = self._load_pending()
            entry = pending.pop(state, None)
            _atomic_write_json(self.pending_path, pending)
        if not entry:
            raise ValueError("Invalid, replayed, or expired Meta OAuth state. Restart authorization.")
        cutoff = (_utc_now() - timedelta(minutes=15)).isoformat()
        if str(entry.get("created_at", "")) < cutoff:
            raise ValueError("Meta OAuth state expired (>15m). Restart authorization.")

        ch = db.get(ChannelProfile, entry["channel_id"])
        if not ch or ch.slug != entry["channel_slug"]:
            raise ValueError("Target channel no longer matches pending Meta OAuth state.")

        vault = self._read_vault(ch.slug)
        app_id = str(vault.get("app_id") or "").strip()
        app_secret = str(vault.get("app_secret") or "").strip()
        if not app_id or not app_secret:
            raise ValueError(f"Meta App credentials missing in vault for '{ch.slug}'.")

        def _get(path: str, params: Dict[str, Any]) -> Dict[str, Any]:
            if graph_get_fn is not None:
                return graph_get_fn(path, params)
            url = path if path.startswith("http") else f"https://graph.facebook.com/{self.graph_version}/{path.lstrip('/')}"
            r = httpx.get(url, params=params, timeout=20.0)
            r.raise_for_status()
            return r.json()

        # 1. Exchange code -> User Access Token
        tok1 = _get(
            "oauth/access_token",
            {
                "client_id": app_id,
                "client_secret": app_secret,
                "redirect_uri": entry["redirect_uri"],
                "code": code,
            },
        )
        short_tok = str(tok1.get("access_token") or "").strip()
        if not short_tok:
            raise ValueError("Meta OAuth token exchange did not return an access_token.")

        # 2. Exchange short-lived user token -> 60-day long-lived user token when applicable
        long_tok = short_tok
        expires_in = int(tok1.get("expires_in") or 5184000)
        try:
            tok2 = _get(
                "oauth/access_token",
                {
                    "grant_type": "fb_exchange_token",
                    "client_id": app_id,
                    "client_secret": app_secret,
                    "fb_exchange_token": short_tok,
                },
            )
            if tok2.get("access_token"):
                long_tok = str(tok2["access_token"]).strip()
                if tok2.get("expires_in"):
                    expires_in = int(tok2["expires_in"])
        except Exception:
            # Business Integration System User tokens do not expire via fb_exchange_token
            pass

        # 3. Fetch app-scoped user ID (for deletion callbacks) + Facebook Pages & linked Instagram Professional accounts
        me_info = _get("me", {"fields": "id,name", "access_token": long_tok})
        meta_user_id = str(me_info.get("id") or "").strip()
        pages_raw = _get(
            "me/accounts",
            {
                "fields": "id,name,access_token,tasks,instagram_business_account{id,username,name}",
                "access_token": long_tok,
            },
        )
        summaries, token_map = self._normalize_discovered_pages(pages_raw)

        vault.update(
            {
                "user_access_token": long_tok,
                "meta_user_id": meta_user_id or None,
                "meta_user_name": str(me_info.get("name") or "").strip() or None,
                "expires_at": (_utc_now() + timedelta(seconds=expires_in)).isoformat(),
                "scopes": META_OAUTH_SCOPES,
                "discovered_accounts": summaries,
                "discovered_page_tokens": token_map,
                "connected_at": _utc_now().isoformat(),
                "last_error": None,
            }
        )
        self._write_vault(ch.slug, vault)

        # Auto-bind only when a single Page is granted and is not owned by another NEXUS channel
        selection_required = len(summaries) != 1
        auto_bound: Optional[Dict[str, Any]] = None
        if len(summaries) == 1:
            single = summaries[0]
            try:
                auto_bound = self.select_bound_assets(
                    db=db,
                    channel=ch,
                    page_id=single["page_id"],
                    ig_user_id=single.get("ig_user_id"),
                )
            except ValueError:
                selection_required = True

        return {
            "connected": True,
            "channel_slug": ch.slug,
            "discovered_accounts": summaries,
            "selection_required": selection_required,
            "bound": auto_bound,
            "expires_at": vault["expires_at"],
        }

    def discover_accounts(
        self,
        channel: ChannelProfile,
        graph_get_fn: Optional[Callable[[str, Dict[str, Any]], Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Discover Facebook Pages & linked Instagram Professional accounts for an authorized channel (no tokens returned)."""
        vault = self._read_vault(channel.slug)
        user_tok = str(vault.get("user_access_token") or "").strip()
        if not user_tok:
            return {
                "channel_slug": channel.slug,
                "oauth_configured": False,
                "accounts": [],
                "message": "Authorize Meta Business Login first to discover Facebook Pages and Instagram Professional accounts.",
            }
        if graph_get_fn is not None:
            pages_raw = graph_get_fn(
                "me/accounts",
                {
                    "fields": "id,name,access_token,tasks,instagram_business_account{id,username,name}",
                    "access_token": user_tok,
                },
            )
        else:
            r = httpx.get(
                f"https://graph.facebook.com/{self.graph_version}/me/accounts",
                params={
                    "fields": "id,name,access_token,tasks,instagram_business_account{id,username,name}",
                    "access_token": user_tok,
                },
                timeout=20.0,
            )
            r.raise_for_status()
            pages_raw = r.json()

        summaries, token_map = self._normalize_discovered_pages(pages_raw)
        vault["discovered_accounts"] = summaries
        vault["discovered_page_tokens"] = token_map
        self._write_vault(channel.slug, vault)
        return {
            "channel_slug": channel.slug,
            "oauth_configured": True,
            "accounts": summaries,
        }

    def select_bound_assets(
        self,
        db: Session,
        channel: ChannelProfile,
        page_id: str,
        ig_user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Bind a specific discovered Facebook Page & optional Instagram Professional account strictly to one NEXUS channel."""
        pid = (page_id or "").strip()
        igid = (ig_user_id or "").strip() or None
        if not pid:
            raise ValueError("page_id is required to bind Meta assets.")

        vault = self._read_vault(channel.slug)
        accounts = vault.get("discovered_accounts") or []
        token_map = vault.get("discovered_page_tokens") or {}
        chosen = next((a for a in accounts if str(a.get("page_id")) == pid), None)
        if not chosen:
            raise ValueError(f"Page ID '{pid}' was not discovered under '{channel.slug}' OAuth session.")
        if not chosen.get("can_create_content", True):
            raise ValueError(f"Facebook Page '{chosen.get('page_name')}' lacks CREATE_CONTENT publishing permission.")

        # Enforce zero cross-channel duplicate Facebook Page or Instagram bindings across all 5 channels
        for other in db.query(ChannelProfile).filter(ChannelProfile.id != channel.id).all():
            ov = self._read_vault(other.slug)
            if ov.get("bound_page_id") == pid:
                raise ValueError(
                    f"CROSS_CHANNEL_META_PAGE_BLOCKED: Facebook Page '{pid}' is already bound to '{other.name}' ({other.slug})."
                )
            target_ig = igid or chosen.get("ig_user_id")
            if target_ig and ov.get("bound_ig_user_id") == target_ig:
                raise ValueError(
                    f"CROSS_CHANNEL_INSTAGRAM_BLOCKED: Instagram account '{target_ig}' is already bound to '{other.name}' ({other.slug})."
                )

        resolved_ig = igid or chosen.get("ig_user_id")
        if resolved_ig and chosen.get("ig_user_id") and resolved_ig != chosen.get("ig_user_id"):
            raise ValueError(f"Instagram account '{resolved_ig}' is not linked to Facebook Page '{pid}'.")

        ptok = str(token_map.get(pid) or "").strip()
        if not ptok:
            raise ValueError(f"No Page Access Token was returned for Page '{pid}'.")

        vault.update(
            {
                "bound_page_id": pid,
                "bound_page_name": chosen.get("page_name"),
                "bound_ig_user_id": resolved_ig,
                "bound_ig_username": chosen.get("ig_username"),
                "page_access_token": ptok,
                "last_error": None,
            }
        )
        self._write_vault(channel.slug, vault)
        return {
            "channel_slug": channel.slug,
            "bound_page_id": pid,
            "bound_page_name": chosen.get("page_name"),
            "bound_ig_user_id": resolved_ig,
            "bound_ig_username": chosen.get("ig_username"),
        }

    def handle_data_deletion_callback(
        self,
        signed_request: str,
        app_secret: Optional[str] = None,
        base_url: str = "http://127.0.0.1:8000",
    ) -> Dict[str, Any]:
        """Parse and verify Meta signed_request HMAC-SHA256 payload and purge matching user tokens."""
        parts = (signed_request or "").split(".", 1)
        if len(parts) != 2:
            raise ValueError("Invalid Meta signed_request format.")
        enc_sig, enc_payload = parts
        sig = _b64url_decode(enc_sig)
        data = json.loads(_b64url_decode(enc_payload).decode("utf-8"))

        secret = (app_secret or "").strip() or (self.settings.meta_app_secret or "").strip()
        if not secret:
            # Look across channel vaults if global META_APP_SECRET is unset
            for p in self.vault_dir.glob("meta_*.json"):
                v = self._read_vault(p.stem.replace("meta_", "", 1))
                if v.get("app_secret"):
                    secret = str(v["app_secret"])
                    break
        if not secret:
            raise ValueError("Meta App Secret not configured to verify signed_request signature.")

        expected_sig = hmac.new(secret.encode("utf-8"), enc_payload.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(sig, expected_sig):
            raise ValueError("Invalid signed_request HMAC signature.")

        user_id = str(data.get("user_id") or "").strip()
        purged_channels: List[str] = []
        if user_id:
            for p in self.vault_dir.glob("meta_*.json"):
                slug = p.stem.replace("meta_", "", 1)
                v = self._read_vault(slug)
                if str(v.get("meta_user_id") or "") == user_id:
                    p.unlink(missing_ok=True)
                    purged_channels.append(slug)

        conf_code = f"nexus_del_{secrets.token_hex(8)}"
        existing = {}
        if self.deletions_path.exists():
            try:
                existing = json.loads(self.deletions_path.read_text(encoding="utf-8"))
            except Exception:
                existing = {}
        existing[conf_code] = {
            "user_id_hash": hashlib.sha256(user_id.encode("utf-8")).hexdigest()[:16] if user_id else "anonymous",
            "purged_channels": purged_channels,
            "requested_at": _utc_now().isoformat(),
            "status": "deleted",
        }
        _atomic_write_json(self.deletions_path, existing)
        return {
            "url": f"{base_url.rstrip('/')}/api/meta/deletion-status?code={conf_code}",
            "confirmation_code": conf_code,
            "purged_channels": purged_channels,
        }

    def disconnect_channel(self, channel: ChannelProfile) -> Dict[str, Any]:
        p = self._channel_vault_path(channel.slug)
        removed = False
        if p.exists():
            p.unlink()
            removed = True
        return {"disconnected": True, "channel_slug": channel.slug, "vault_removed": removed}
