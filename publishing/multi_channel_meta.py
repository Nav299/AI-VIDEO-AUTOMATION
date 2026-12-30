"""Channel-isolated, approval-only Meta Graph API (Facebook Pages & Instagram Reels) publisher."""

from __future__ import annotations

import json
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import httpx
from sqlalchemy.orm import Session

from backend.config import Settings
from backend.db_models import ChannelProfile, PublishRecord
from publishing.meta_oauth_wizard import MetaOAuthWizard


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class MultiChannelMetaService:
    """Enforces approval-only publishing, music rights checks, and channel-isolated Meta Graph uploads."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.oauth_wizard = MetaOAuthWizard(settings)
        self.graph_version = os.getenv("META_GRAPH_API_VERSION", "v22.0").strip() or "v22.0"

    @staticmethod
    def inspect_meta_multilingual_capabilities() -> Dict[str, Any]:
        """Report exact Facebook/Instagram Graph API multilingual audio & caption capabilities honestly."""
        return {
            "meta_graph_api_multilingual_audio_tracks": False,
            "meta_graph_api_ig_reels_srt_upload": False,
            "in_app_meta_ai_voice_translation_available": True,
            "recommended_no_duplicate_workflow": (
                "Publish one clean watermark-free 9:16 Reel per channel/episode (no duplicate identical Reel spam); "
                "use localized Reel captions/burned-in primary subtitles or enable Meta AI voice translation natively inside Instagram/Facebook Studio."
            ),
        }

    def stage_or_publish_reel(
        self,
        db: Session,
        channel: ChannelProfile,
        target_channel_slug: str,
        platform: str,
        caption: str,
        video_path: Optional[str],
        content_hash: str,
        thumb_offset_ms: int = 1000,
        share_to_feed: bool = True,
        track_restriction: str = "any_platform",
        human_approved: bool = False,
        licensing_cleared: bool = False,
        execute_live_publish: bool = False,
        post_fn: Optional[Callable[..., Dict[str, Any]]] = None,
        get_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Validate & stage/execute Meta Reels upload while keeping public publishing strictly approval-only."""
        plat = platform.strip().lower()
        if plat not in {"facebook", "instagram"}:
            raise ValueError("platform must be 'facebook' or 'instagram'.")

        blockers: List[str] = []
        if channel.slug != target_channel_slug:
            blockers.append(f"CROSS_CHANNEL_MISMATCH: expected '{channel.slug}', got '{target_channel_slug}'.")
        if not channel.is_active:
            blockers.append(f"Channel '{channel.slug}' is inactive/paused.")
        if channel.emergency_stopped:
            blockers.append(f"Channel '{channel.slug}' emergency stop is ACTIVE.")
        if not human_approved:
            blockers.append("APPROVAL_ONLY_REQUIRED: Explicit human approval is required.")
        if not licensing_cleared:
            blockers.append("LICENSING_REQUIRED: Confirm music/video commercial clearance.")
        if track_restriction == "youtube_shorts_native_only":
            blockers.append("MUSIC_RIGHTS_BLOCKED: YouTube Shorts native-only audio cannot cross-post to Meta.")
        if not video_path or not Path(video_path).exists():
            blockers.append("Local MP4 video file not found.")
        if execute_live_publish and not self.settings.auto_publish_enabled:
            blockers.append(
                "PUBLIC_PUBLISHING_DISABLED: NEXUS_AUTO_PUBLISH_ENABLED=false blocks live Meta posting (dry-run/staging only)."
            )

        if content_hash:
            dup = (
                db.query(PublishRecord)
                .filter(
                    PublishRecord.platform == plat,
                    PublishRecord.content_hash == f"{plat}:{channel.slug}:{content_hash[:24]}",
                    PublishRecord.status == "published",
                )
                .first()
            )
            if dup is not None:
                blockers.append(f"DUPLICATE_POST_BLOCKED: content_hash already published to {plat} for '{channel.slug}'.")

        creds = self.oauth_wizard.load_channel_credentials(channel)
        if execute_live_publish and not creds:
            blockers.append(f"Meta OAuth credentials not connected for '{channel.slug}'.")
        if execute_live_publish and plat == "facebook" and not (creds or {}).get("bound_page_id"):
            blockers.append(f"No Facebook Page bound for '{channel.slug}'.")
        if execute_live_publish and plat == "instagram" and not (creds or {}).get("bound_ig_user_id"):
            blockers.append(f"No Instagram Professional account bound for '{channel.slug}'.")

        external_id: Optional[str] = None
        if blockers:
            status = "blocked"
        elif not execute_live_publish:
            status = "dry_run_validated"
        else:
            assert creds is not None
            if plat == "facebook":
                external_id = self._upload_facebook_reel_resumable(
                    page_id=str(creds["bound_page_id"]),
                    page_token=str(creds["page_access_token"]),
                    video_path=Path(video_path),  # type: ignore[arg-type]
                    description=caption,
                    thumb_offset_ms=thumb_offset_ms,
                    video_state="DRAFT" if not self.settings.auto_publish_enabled else "PUBLISHED",
                    post_fn=post_fn,
                )
                status = "published"
            else:
                external_id = self._upload_instagram_reel_resumable(
                    ig_user_id=str(creds["bound_ig_user_id"]),
                    access_token=str(creds["page_access_token"]),
                    video_path=Path(video_path),  # type: ignore[arg-type]
                    caption=caption,
                    thumb_offset_ms=thumb_offset_ms,
                    share_to_feed=share_to_feed,
                    post_fn=post_fn,
                    get_fn=get_fn,
                )
                status = "published"

        meta_payload = {
            "channel_slug": channel.slug,
            "platform": plat,
            "caption": caption[:2200],
            "thumb_offset_ms": thumb_offset_ms,
            "share_to_feed": share_to_feed,
            "bound_page_id": (creds or {}).get("bound_page_id"),
            "bound_ig_user_id": (creds or {}).get("bound_ig_user_id"),
            "recorded_at": _now_iso(),
        }
        rec = PublishRecord(
            id=str(uuid.uuid4()),
            job_id=f"meta:{channel.slug}:{uuid.uuid4().hex[:8]}",
            platform=plat,
            format_type=f"{plat}_reel",
            status=status,
            content_hash=f"{plat}:{channel.slug}:{content_hash[:24]}",
            external_post_id=external_id,
            made_for_kids=channel.made_for_kids_default,
            synthetic_media_disclosed=True,
            error_message="; ".join(blockers) if blockers else None,
            metadata_json=json.dumps(meta_payload),
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return {
            "publish_record_id": rec.id,
            "channel_slug": channel.slug,
            "platform": plat,
            "status": status,
            "external_post_id": external_id,
            "blockers": blockers,
            "metadata": meta_payload,
        }

    def _upload_facebook_reel_resumable(
        self,
        page_id: str,
        page_token: str,
        video_path: Path,
        description: str,
        thumb_offset_ms: int,
        video_state: str = "DRAFT",
        post_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    ) -> str:
        """Execute Meta Page Reels 3-phase resumable upload (start -> rupload -> finish)."""
        raw_bytes = video_path.read_bytes()

        def _post(url: str, **kwargs: Any) -> Dict[str, Any]:
            if post_fn is not None:
                return post_fn(url, **kwargs)
            r = httpx.post(url, timeout=60.0, **kwargs)
            r.raise_for_status()
            return r.json()

        base = f"https://graph.facebook.com/{self.graph_version}/{page_id}/video_reels"
        start_res = _post(base, data={"access_token": page_token, "upload_phase": "start"})
        vid_id = str(start_res["video_id"])
        upload_url = str(start_res.get("upload_url") or f"https://rupload.facebook.com/video-upload/{self.graph_version}/{vid_id}")

        _post(
            upload_url,
            headers={
                "Authorization": f"OAuth {page_token}",
                "offset": "0",
                "file_size": str(len(raw_bytes)),
            },
            content=raw_bytes,
        )
        _post(
            base,
            data={
                "access_token": page_token,
                "video_id": vid_id,
                "upload_phase": "finish",
                "video_state": video_state,
                "description": description[:2200],
                "thumb_offset": str(thumb_offset_ms),
            },
        )
        return vid_id

    def _upload_instagram_reel_resumable(
        self,
        ig_user_id: str,
        access_token: str,
        video_path: Path,
        caption: str,
        thumb_offset_ms: int,
        share_to_feed: bool,
        post_fn: Optional[Callable[..., Dict[str, Any]]] = None,
        get_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    ) -> str:
        """Execute Instagram Professional resumable Reels container upload (Facebook Login for Business host)."""
        raw_bytes = video_path.read_bytes()

        def _post(url: str, **kwargs: Any) -> Dict[str, Any]:
            if post_fn is not None:
                return post_fn(url, **kwargs)
            r = httpx.post(url, timeout=60.0, **kwargs)
            r.raise_for_status()
            return r.json()

        def _get(url: str, **kwargs: Any) -> Dict[str, Any]:
            if get_fn is not None:
                return get_fn(url, **kwargs)
            r = httpx.get(url, timeout=20.0, **kwargs)
            r.raise_for_status()
            return r.json()

        c_res = _post(
            f"https://graph.facebook.com/{self.graph_version}/{ig_user_id}/media",
            data={
                "access_token": access_token,
                "media_type": "REELS",
                "upload_type": "resumable",
                "caption": caption[:2200],
                "thumb_offset": str(thumb_offset_ms),
                "share_to_feed": "true" if share_to_feed else "false",
            },
        )
        container_id = str(c_res["id"])
        rupload_uri = str(c_res.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{self.graph_version}/{container_id}")

        _post(
            rupload_uri,
            headers={
                "Authorization": f"OAuth {access_token}",
                "offset": "0",
                "file_size": str(len(raw_bytes)),
            },
            content=raw_bytes,
        )
        st = _get(
            f"https://graph.facebook.com/{self.graph_version}/{container_id}",
            params={"fields": "status_code,status", "access_token": access_token},
        )
        status_code = str(st.get("status_code") or "").upper()
        if get_fn is None and status_code == "IN_PROGRESS":
            for _ in range(5):
                time.sleep(2.0)
                st = _get(
                    f"https://graph.facebook.com/{self.graph_version}/{container_id}",
                    params={"fields": "status_code,status", "access_token": access_token},
                )
                status_code = str(st.get("status_code") or "").upper()
                if status_code != "IN_PROGRESS":
                    break
        if status_code in {"ERROR", "EXPIRED"}:
            raise RuntimeError(f"Instagram Reel container processing error: {st}")
        if get_fn is None and status_code == "IN_PROGRESS":
            raise RuntimeError(f"Instagram Reel container still processing after polling: {st}")

        pub = _post(
            f"https://graph.facebook.com/{self.graph_version}/{ig_user_id}/media_publish",
            data={"access_token": access_token, "creation_id": container_id},
        )
        return str(pub["id"])
