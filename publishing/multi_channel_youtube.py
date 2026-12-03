"""Multi-channel isolated YouTube Data API v3 upload queue & honest YouTube Analytics integration."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.config import Settings
from backend.db_models import (
    ChannelAnalyticsSnapshot,
    ChannelProfile,
    ChannelPublishJob,
    SeriesEpisode,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def serialize_publish_job(job: ChannelPublishJob) -> Dict[str, Any]:
    return {
        "id": job.id,
        "channel_id": job.channel_id,
        "episode_id": job.episode_id,
        "story_project_id": job.story_project_id,
        "target_channel_slug": job.target_channel_slug,
        "verified_channel_match": job.verified_channel_match,
        "privacy_status": job.privacy_status,
        "title": job.title,
        "playlist_name": job.playlist_name,
        "scheduled_for": job.scheduled_for,
        "made_for_kids": job.made_for_kids,
        "contains_synthetic_media": job.contains_synthetic_media,
        "content_hash": job.content_hash,
        "retry_count": job.retry_count,
        "status": job.status,
        "external_video_id": job.external_video_id,
        "blocker_reason": job.blocker_reason,
        "audit_log": json.loads(job.audit_log_json or "[]"),
    }


def serialize_analytics_snapshot(snap: ChannelAnalyticsSnapshot) -> Dict[str, Any]:
    return {
        "id": snap.id,
        "channel_id": snap.channel_id,
        "episode_id": snap.episode_id,
        "source": snap.source,
        "views": snap.views,
        "watch_time_minutes": snap.watch_time_minutes,
        "avg_view_duration_seconds": snap.avg_view_duration_seconds,
        "retention_pct": snap.retention_pct,
        "subscribers_gained": snap.subscribers_gained,
        "likes": snap.likes,
        "comments": snap.comments,
        "traffic_sources": json.loads(snap.traffic_sources_json or "{}"),
        "estimated_revenue_usd": snap.estimated_revenue_usd,
        "is_verified_live": snap.is_verified_live,
        "notes": snap.notes,
        "fetched_at": snap.fetched_at.isoformat() if snap.fetched_at else None,
    }


class MultiChannelYouTubeService:
    """Enforces cross-channel credential isolation, private-only test uploads, duplicate guards & honest analytics."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @staticmethod
    def channel_credentials_status(channel: ChannelProfile) -> Dict[str, Any]:
        prefix = channel.credential_env_prefix.strip().upper()
        cid = bool(os.getenv(f"{prefix}_CLIENT_ID", "").strip())
        csec = bool(os.getenv(f"{prefix}_CLIENT_SECRET", "").strip())
        rtok = bool(os.getenv(f"{prefix}_REFRESH_TOKEN", "").strip())
        return {
            "channel_slug": channel.slug,
            "credential_env_prefix": prefix,
            "oauth_configured": bool(cid and csec and rtok),
            "youtube_channel_ref": channel.youtube_channel_ref,
        }

    def enqueue_channel_upload(
        self,
        db: Session,
        channel: ChannelProfile,
        target_channel_slug: str,
        title: str,
        description: str,
        content_hash: str,
        video_path: Optional[str],
        episode_id: Optional[str] = None,
        story_project_id: Optional[str] = None,
        playlist_name: str = "Season 1",
        scheduled_for: Optional[str] = None,
        privacy_status: str = "private",
        execute_live_private_test: bool = False,
        licensing_cleared: bool = False,
        human_approved: bool = False,
    ) -> ChannelPublishJob:
        """Create a channel-isolated YouTube publish job with cross-channel & kill-switch guards."""
        audit = [f"[{_now_iso()}] Queued for channel={channel.slug} target_slug={target_channel_slug} privacy={privacy_status}"]
        blockers: List[str] = []

        verified_match = (channel.slug == target_channel_slug)
        if not verified_match:
            blockers.append(f"CROSS_CHANNEL_MISMATCH: expected '{channel.slug}', received '{target_channel_slug}'.")
        if channel.emergency_stopped:
            blockers.append(f"Channel '{channel.slug}' emergency stop is ACTIVE.")
        if privacy_status == "public" and not self.settings.auto_publish_enabled:
            blockers.append("PUBLIC_PUBLISHING_DISABLED: global NEXUS_AUTO_PUBLISH_ENABLED kill switch is False (private/dry-run only).")
        if not human_approved:
            blockers.append("Human approval required before upload.")
        if not licensing_cleared:
            blockers.append("Licensing audit failed or incomplete — publishing blocked when rights are uncertain.")
        if not video_path or not Path(video_path).exists():
            blockers.append("Rendered episode video file does not exist on disk.")

        dup = (
            db.query(ChannelPublishJob)
            .filter(
                ChannelPublishJob.channel_id == channel.id,
                ChannelPublishJob.content_hash == content_hash,
                ChannelPublishJob.status.in_(["UPLOADED_PRIVATE", "PUBLISHED"]),
            )
            .first()
        )
        if content_hash and dup is not None:
            blockers.append(f"Duplicate content_hash '{content_hash[:12]}' already uploaded for this channel.")

        cred = self.channel_credentials_status(channel)
        if execute_live_private_test and not cred["oauth_configured"]:
            blockers.append(
                f"Channel '{channel.slug}' OAuth credentials ({cred['credential_env_prefix']}_CLIENT_ID/SECRET/REFRESH_TOKEN) not configured in environment."
            )

        status = "BLOCKED" if blockers else "DRY_RUN_VALIDATED"
        external_id: Optional[str] = None

        if not blockers and execute_live_private_test:
            # Official YouTube Data API v3 upload forced strictly to privacyStatus='private' unless kill-switch explicitly lifted
            prefix = cred["credential_env_prefix"]
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build
            from googleapiclient.http import MediaFileUpload

            creds = Credentials(
                token=None,
                refresh_token=os.environ[f"{prefix}_REFRESH_TOKEN"],
                token_uri="https://oauth2.googleapis.com/token",
                client_id=os.environ[f"{prefix}_CLIENT_ID"],
                client_secret=os.environ[f"{prefix}_CLIENT_SECRET"],
                scopes=["https://www.googleapis.com/auth/youtube.upload"],
            )
            youtube = build("youtube", "v3", credentials=creds)
            body = {
                "snippet": {
                    "title": title[:98],
                    "description": description[:4500],
                    "tags": json.loads(channel.metadata_defaults_json or "{}").get("tags", []),
                    "categoryId": json.loads(channel.metadata_defaults_json or "{}").get("category_id", "22"),
                },
                "status": {
                    "privacyStatus": "private" if not self.settings.auto_publish_enabled else privacy_status,
                    "selfDeclaredMadeForKids": channel.made_for_kids_default,
                    "containsSyntheticMedia": True,
                },
            }
            media = MediaFileUpload(str(video_path), chunksize=-1, resumable=True)
            res = youtube.videos().insert(part="snippet,status", body=body, media_body=media).execute()
            external_id = str(res["id"])
            status = "UPLOADED_PRIVATE"
            audit.append(f"[{_now_iso()}] Uploaded privately via YouTube Data API v3: video_id={external_id}")
        elif not blockers:
            audit.append(f"[{_now_iso()}] Dry-run validated cleanly (privacyStatus=private, kill-switch respected).")

        if blockers:
            audit.append(f"[{_now_iso()}] BLOCKED: {'; '.join(blockers)}")

        job = ChannelPublishJob(
            id=str(uuid.uuid4()),
            channel_id=channel.id,
            episode_id=episode_id,
            story_project_id=story_project_id,
            target_channel_slug=target_channel_slug,
            verified_channel_match=verified_match,
            privacy_status="private" if not self.settings.auto_publish_enabled else privacy_status,
            title=title[:140],
            description=description,
            tags_json=json.dumps(json.loads(channel.metadata_defaults_json or "{}").get("tags", [])),
            playlist_name=playlist_name,
            scheduled_for=scheduled_for,
            made_for_kids=channel.made_for_kids_default,
            contains_synthetic_media=True,
            content_hash=content_hash,
            status=status,
            external_video_id=external_id,
            blocker_reason="; ".join(blockers) if blockers else None,
            audit_log_json=json.dumps(audit),
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        return job

    def fetch_channel_analytics(self, db: Session, channel: ChannelProfile) -> ChannelAnalyticsSnapshot:
        """Fetch real YouTube Analytics API data when authorized; NEVER fabricate views, retention, or revenue."""
        cred = self.channel_credentials_status(channel)
        if not cred["oauth_configured"]:
            snap = ChannelAnalyticsSnapshot(
                id=str(uuid.uuid4()),
                channel_id=channel.id,
                source="not_connected",
                views=None,
                watch_time_minutes=None,
                avg_view_duration_seconds=None,
                retention_pct=None,
                subscribers_gained=None,
                likes=None,
                comments=None,
                traffic_sources_json="{}",
                estimated_revenue_usd=None,
                is_verified_live=False,
                notes=(
                    f"YouTube Analytics API credentials ({cred['credential_env_prefix']}_CLIENT_ID/SECRET/REFRESH_TOKEN) "
                    "are not connected. Displaying null/unconnected rather than fabricated analytics."
                ),
            )
            db.add(snap)
            db.commit()
            db.refresh(snap)
            return snap

        # Official YouTube Analytics API v2 path when OAuth is supplied
        prefix = cred["credential_env_prefix"]
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        creds = Credentials(
            token=None,
            refresh_token=os.environ[f"{prefix}_REFRESH_TOKEN"],
            token_uri="https://oauth2.googleapis.com/token",
            client_id=os.environ[f"{prefix}_CLIENT_ID"],
            client_secret=os.environ[f"{prefix}_CLIENT_SECRET"],
            scopes=["https://www.googleapis.com/auth/yt-analytics.readonly"],
        )
        yta = build("youtubeAnalytics", "v2", credentials=creds)
        end_d = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        rep = yta.reports().query(
            ids="channel==MINE",
            startDate="2026-01-01",
            endDate=end_d,
            metrics="views,estimatedMinutesWatched,averageViewDuration,subscribersGained,likes,comments",
        ).execute()
        rows = rep.get("rows") or [[0, 0.0, 0.0, 0, 0, 0]]
        r0 = rows[0]
        snap = ChannelAnalyticsSnapshot(
            id=str(uuid.uuid4()),
            channel_id=channel.id,
            source="youtube_analytics_api",
            views=int(r0[0]),
            watch_time_minutes=float(r0[1]),
            avg_view_duration_seconds=float(r0[2]),
            retention_pct=None,
            subscribers_gained=int(r0[3]),
            likes=int(r0[4]),
            comments=int(r0[5]),
            traffic_sources_json="{}",
            estimated_revenue_usd=None,
            is_verified_live=True,
            notes="Verified live query from YouTube Analytics API v2 (channel==MINE).",
        )
        db.add(snap)
        db.commit()
        db.refresh(snap)
        return snap
