"""Local request authentication & CSRF/Origin guard for sensitive NEXUS API endpoints."""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from typing import Set
from urllib.parse import urlparse

from fastapi import HTTPException, Request

from backend.config import Settings


ALLOWED_LOOPBACK_IPS: Set[str] = {"127.0.0.1", "::1", "localhost", "testclient"}
ALLOWED_LOCAL_ORIGINS: Set[str] = {
    "http://127.0.0.1:3000",
    "http://localhost:3000",
    "http://127.0.0.1:8000",
    "http://localhost:8000",
    "http://testserver",
}


def get_or_create_studio_admin_token(settings: Settings) -> str:
    """Load/generate machine-local Studio admin token stored safely outside Git."""
    env_tok = os.getenv("NEXUS_STUDIO_ADMIN_TOKEN", "").strip()
    if env_tok:
        return env_tok
    tok_path: Path = settings.storage_dir / ".studio_admin_token"
    if tok_path.exists():
        val = tok_path.read_text(encoding="utf-8").strip()
        if len(val) >= 24:
            return val
    tok_path.parent.mkdir(parents=True, exist_ok=True)
    val = secrets.token_urlsafe(32)
    tok_path.write_text(val, encoding="utf-8")
    try:
        os.chmod(tok_path, 0o600)
    except OSError:
        pass
    return val


def _extract_host_without_port(host_header: str) -> str:
    raw = host_header.strip().lower()
    if raw.startswith("["):
        end_idx = raw.find("]")
        return raw[: end_idx + 1] if end_idx != -1 else raw
    return raw.split(":", 1)[0]


def validate_trusted_local_origin(request: Request) -> None:
    """Reject non-loopback IPs, DNS-rebinding Host headers, forwarded proxies & cross-origin CSRF."""
    client_host = (request.client.host if request.client else "127.0.0.1") or ""
    if client_host not in ALLOWED_LOOPBACK_IPS:
        raise HTTPException(status_code=403, detail="Blocked non-loopback client host.")

    # Block reverse-proxy forwarding headers on local admin endpoints
    for fwd_hdr in ("x-forwarded-for", "x-forwarded-host", "forwarded"):
        if request.headers.get(fwd_hdr, "").strip():
            raise HTTPException(status_code=403, detail=f"Blocked forwarded proxy request header '{fwd_hdr}'.")

    # Block DNS rebinding via Host header inspection
    host_hdr = request.headers.get("host", "").strip()
    if host_hdr:
        host_only = _extract_host_without_port(host_hdr)
        if host_only not in {"127.0.0.1", "localhost", "::1", "[::1]", "testserver"}:
            raise HTTPException(
                status_code=403,
                detail=f"Blocked potential DNS rebinding Host '{host_only}'.",
            )

    # Block cross-site browser requests via Sec-Fetch-Site when present
    sec_fetch = request.headers.get("sec-fetch-site", "").strip().lower()
    if sec_fetch == "cross-site":
        raise HTTPException(status_code=403, detail="Blocked cross-site browser request.")

    for hdr in ("origin", "referer"):
        raw = request.headers.get(hdr, "").strip()
        if not raw:
            continue
        parsed = urlparse(raw)
        origin = f"{parsed.scheme}://{parsed.netloc}".lower()
        if origin not in ALLOWED_LOCAL_ORIGINS:
            raise HTTPException(
                status_code=403,
                detail=f"Blocked untrusted {hdr} '{origin}' on sensitive NEXUS endpoint.",
            )


def require_studio_admin(request: Request) -> None:
    """Enforce loopback origin + X-Nexus-Admin-Token on publishing, scheduler & OAuth mutations."""
    validate_trusted_local_origin(request)
    expected = get_or_create_studio_admin_token(request.app.state.settings)
    supplied = request.headers.get("x-nexus-admin-token", "").strip()
    if not supplied:
        auth = request.headers.get("authorization", "").strip()
        if auth.lower().startswith("bearer "):
            supplied = auth[7:].strip()
    if not supplied or not secrets.compare_digest(supplied, expected):
        raise HTTPException(
            status_code=401,
            detail="Missing or invalid X-Nexus-Admin-Token for sensitive studio operation.",
        )
