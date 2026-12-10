"""Multi-channel isolated YouTube Data API v3 upload queue & honest YouTube Analytics integration."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session
from PIL import Image, ImageDraw, ImageFont

from backend.config import ROOT_DIR, Settings
from backend.db_models import (
    ChannelAnalyticsSnapshot,
    ChannelProfile,
    ChannelPublishJob,
    SeriesBible,
    SeriesEpisode,
)


CATEGORY_LABELS = {
    "28": "Science & Technology",
    "1": "Film & Animation",
    "27": "Education",
    "15": "Pets & Animals",
    "22": "People & Blogs",
}

CHANNEL_HANDLE_SUGGESTIONS: Dict[str, List[str]] = {
    "knowledgestream_ai": ["@KnowledgeStreamAI"],
    "nexus_cinema": ["@NEXUSCinema-i4h"],
    "origins_uncovered": ["@OriginsUncovered-v9l"],
    "wildheart_stories": ["@WildHeartTales-f2j"],
    "beyond_reality": ["@BeyondRealitySciFi", "@BeyondRealityWhatIf", "@NexusBeyondReality"],
}

CHANNEL_PLAYLISTS: Dict[str, List[str]] = {
    "knowledgestream_ai": [
        "Season 1: Autonomous AI Architecture",
        "Local ONNX Voice & Audio Engineering",
        "Zero-Cost Open-Source GPU Workflows",
    ],
    "nexus_cinema": [
        "Season 1: Crossroad Letters",
        "60-Second Emotional Short Films",
        "Drama, Romance & Suspense Shorts",
    ],
    "origins_uncovered": [
        "Season 1: Sparks Before Empires",
        "Human Evolution & Prehistory",
        "Ancient Inventions & Science Milestones",
    ],
    "wildheart_stories": [
        "Season 1: Lanterns of Cedar Hollow",
        "Tiki & Leo Woodland Adventures",
        "Heartwarming Bedtime & Family Tales",
    ],
    "beyond_reality": [
        "Season 1: Threshold Hypotheses (Paused)",
        "What-If Physics Scenarios",
        "Speculative Space Horizons",
    ],
}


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
        from publishing.youtube_oauth_wizard import YouTubeOAuthWizard

        self.oauth_wizard = YouTubeOAuthWizard(settings)

    def channel_credentials_status(self, channel: ChannelProfile) -> Dict[str, Any]:
        return self.oauth_wizard.connection_status(channel)

    def verify_channel_identity(self, channel: ChannelProfile) -> Dict[str, Any]:
        """Verify live OAuth token strictly belongs to the target isolated channel without exposing secrets."""
        cred = self.channel_credentials_status(channel)
        loaded = self.oauth_wizard.ensure_valid_access_token(channel) or self.oauth_wizard.load_channel_credentials(channel)
        prefix = cred["credential_env_prefix"]
        expected_ref = (channel.youtube_channel_ref or "").strip()
        if not loaded:
            return {
                "channel_slug": channel.slug,
                "credential_env_prefix": prefix,
                "oauth_configured": False,
                "identity_verified": False,
                "status": "NOT_CONFIGURED",
                "expected_channel_ref": expected_ref,
                "actual_channel_id": None,
                "actual_channel_title": None,
                "isolation_check": f"Reads strictly {prefix}_CLIENT_ID / _SECRET / _REFRESH_TOKEN or storage/oauth_tokens/{channel.slug}.json only.",
            }
        try:
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build

            oauth_creds = Credentials(
                token=loaded.get("access_token"),
                refresh_token=loaded["refresh_token"],
                token_uri="https://oauth2.googleapis.com/token",
                client_id=loaded["client_id"],
                client_secret=loaded["client_secret"],
                scopes=["https://www.googleapis.com/auth/youtube.readonly"],
            )
            yt = build("youtube", "v3", credentials=oauth_creds)
            meta_defaults = json.loads(channel.metadata_defaults_json or "{}")
            expected_handle = str(meta_defaults.get("youtube_handle") or "").strip()
            yt_info = self.oauth_wizard.lookup_channel_identity(yt, expected_handle=expected_handle)
            actual_id = str(yt_info.get("actual_channel_id") or "")
            if not actual_id:
                return {
                    "channel_slug": channel.slug,
                    "credential_env_prefix": prefix,
                    "oauth_configured": True,
                    "identity_verified": False,
                    "status": "NO_YOUTUBE_CHANNEL_RETURNED",
                    "expected_channel_ref": expected_ref,
                    "actual_channel_id": None,
                    "actual_channel_title": None,
                }
            actual_title = str(yt_info.get("actual_channel_title") or "")
            actual_handle = str(yt_info.get("actual_channel_handle") or "")
            live_status = yt_info.get("status") or {}
            if self.oauth_wizard.is_blocked_personal_channel(actual_title, actual_handle):
                return {
                    "channel_slug": channel.slug,
                    "credential_env_prefix": prefix,
                    "credential_source": loaded["source"],
                    "oauth_configured": True,
                    "identity_verified": False,
                    "status": "PERSONAL_CHANNEL_BLOCKED",
                    "expected_channel_ref": expected_ref,
                    "actual_channel_id": actual_id,
                    "actual_channel_title": actual_title,
                    "actual_channel_handle": actual_handle or None,
                    "error": f"Personal channel '{actual_title}' is strictly blocked from connecting or uploading.",
                }
            ref_bound = bool(expected_ref and not expected_ref.startswith("UNBOUND_"))
            handle_ok = (not expected_handle or not actual_handle or actual_handle.lower() == expected_handle.lower())
            matches = ((actual_id == expected_ref) if ref_bound else True) and handle_ok
            # Heal missing handle in vault (without re-requesting OAuth) when live ID resolves the @handle cleanly
            if matches and actual_handle and loaded["source"] == "local_token_vault":
                vault = self.oauth_wizard._read_vault(channel.slug)
                if vault.get("verified_channel_id") == actual_id and not vault.get("verified_channel_handle"):
                    vault["verified_channel_handle"] = actual_handle
                    self.oauth_wizard._write_vault(channel.slug, vault)
            return {
                "channel_slug": channel.slug,
                "credential_env_prefix": prefix,
                "credential_source": loaded["source"],
                "oauth_configured": True,
                "identity_verified": matches,
                "status": "VERIFIED" if matches else ("CHANNEL_HANDLE_MISMATCH" if not handle_ok else "CHANNEL_ID_MISMATCH"),
                "expected_channel_ref": expected_ref,
                "expected_handle": expected_handle or None,
                "actual_channel_id": actual_id,
                "actual_channel_title": actual_title,
                "actual_channel_handle": actual_handle or None,
                "youtube_status": live_status,
                "isolation_check": f"Strictly bound via {loaded['source']} ({channel.slug}).",
            }
        except Exception as exc:
            err_s = str(exc)[:220]
            testing_exp = "invalid_grant" in err_s.lower() or "expired or revoked" in err_s.lower()
            if testing_exp:
                vault = self.oauth_wizard._read_vault(channel.slug)
                vault["reauth_required"] = True
                vault["testing_mode_expired"] = True
                vault["last_error"] = err_s
                if vault.get("client_id"):
                    self.oauth_wizard._write_vault(channel.slug, vault)
            return {
                "channel_slug": channel.slug,
                "credential_env_prefix": prefix,
                "oauth_configured": True,
                "identity_verified": False,
                "testing_mode_expired": testing_exp,
                "status": "REAUTH_REQUIRED_TESTING_MODE_EXPIRED" if testing_exp else "OAUTH_VERIFY_ERROR",
                "error": err_s,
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
        attribution_footer: str = "",
    ) -> ChannelPublishJob:
        """Create a channel-isolated YouTube publish job with cross-channel & kill-switch guards."""
        full_description = description.strip()
        if attribution_footer.strip() and attribution_footer.strip() not in full_description:
            full_description = (f"{full_description}\n\n{attribution_footer.strip()}").strip()

        audit = [f"[{_now_iso()}] Queued for channel={channel.slug} target_slug={target_channel_slug} privacy={privacy_status}"]
        if attribution_footer.strip():
            audit.append(f"[{_now_iso()}] Appended required attribution footer ({len(attribution_footer.strip())} chars).")
        blockers: List[str] = []

        verified_match = (channel.slug == target_channel_slug)
        if not verified_match:
            blockers.append(f"CROSS_CHANNEL_MISMATCH: expected '{channel.slug}', received '{target_channel_slug}'.")
        if not channel.is_active:
            blockers.append(f"Channel '{channel.slug}' scheduling/publishing is temporarily disabled.")
        if channel.emergency_stopped:
            blockers.append(f"Channel '{channel.slug}' emergency stop is ACTIVE.")
        if privacy_status == "public" and not self.settings.auto_publish_enabled:
            blockers.append("PUBLIC_PUBLISHING_DISABLED: global NEXUS_AUTO_PUBLISH_ENABLED kill switch is False (private/dry-run only).")
        if execute_live_private_test and privacy_status != "private":
            blockers.append(
                f"PRIVATE_VISIBILITY_REQUIRED: Test uploads must explicitly specify privacy_status='private' (got '{privacy_status}')."
            )
        if not human_approved:
            blockers.append("Human approval required before upload.")
        if not licensing_cleared:
            blockers.append("Licensing audit failed or incomplete — publishing blocked when rights are uncertain.")
        if not video_path or not Path(video_path).exists():
            blockers.append("Rendered episode video file does not exist on disk.")
        if episode_id:
            ep_row = db.get(SeriesEpisode, episode_id)
            if ep_row is not None:
                if ep_row.channel_id != channel.id:
                    blockers.append(
                        f"CROSS_CHANNEL_EPISODE_BLOCKED: Episode '{episode_id}' belongs to channel '{ep_row.channel_id}', cannot publish on '{channel.slug}'."
                    )
                if ep_row.approval_status != "approved":
                    blockers.append(
                        f"APPROVAL_BYPASS_BLOCKED: Episode in database is '{ep_row.approval_status}', must be 'approved' before upload."
                    )
                else:
                    from agents.channel_series_engine import compute_episode_media_checksums

                    m_checks = compute_episode_media_checksums(ep_row)
                    if m_checks["invalidation_reasons"] or (content_hash and m_checks["current_video_sha256"] and content_hash != m_checks["current_video_sha256"]):
                        blockers.append(
                            f"CHECKSUM_MISMATCH_APPROVAL_INVALIDATED: Video/audio revision changed since approval ({'; '.join(m_checks['invalidation_reasons']) or 'content_hash mismatch'})."
                        )
                qr = json.loads(ep_row.quality_report_json or "{}")
                if ep_row.status == "NEEDS_REPAIR":
                    blockers.append("DEFECTIVE_EPISODE_BLOCKED: Episode status is NEEDS_REPAIR and cannot be published.")
                if qr and qr.get("public_publish_cleared") is False and privacy_status == "public":
                    blockers.append(
                        "PUBLIC_ORIGINALITY_BLOCKED: Generic fallback or failed quality/repetition/visual-diversity episode cannot be published publicly."
                    )
                if qr and qr.get("checks", {}).get("semantic_repetition", {}).get("passed") is False:
                    blockers.append("SEMANTIC_REPETITION_BLOCKED: Episode dialogue/visual repetition failed originality gate.")
                if qr and qr.get("checks", {}).get("visual_diversity", {}).get("passed") is False:
                    blockers.append("VISUAL_DIVERSITY_BLOCKED: Episode repeated static visuals failed diversity gate.")

            ep_dup = (
                db.query(ChannelPublishJob)
                .filter(
                    ChannelPublishJob.episode_id == episode_id,
                    ChannelPublishJob.status.in_(["UPLOADED_PRIVATE", "PUBLISHED"]),
                )
                .first()
            )
            if ep_dup is not None:
                blockers.append(
                    f"DUPLICATE_EPISODE_UPLOAD_BLOCKED: Episode '{episode_id}' already uploaded (video_id={ep_dup.external_video_id})."
                )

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

        if content_hash:
            cross_dup = (
                db.query(ChannelPublishJob)
                .filter(
                    ChannelPublishJob.channel_id != channel.id,
                    ChannelPublishJob.content_hash == content_hash,
                    ChannelPublishJob.status.in_(["UPLOADED_PRIVATE", "PUBLISHED"]),
                )
                .first()
            )
            if cross_dup is not None:
                blockers.append(
                    f"CROSS_CHANNEL_DUPLICATE_CONTENT_HASH: Media hash '{content_hash[:12]}' already uploaded on '{cross_dup.target_channel_slug}'."
                )

        loaded = self.oauth_wizard.load_channel_credentials(channel)
        cred = self.channel_credentials_status(channel)
        if execute_live_private_test and loaded is None:
            blockers.append(
                f"Channel '{channel.slug}' OAuth credentials ({cred['credential_env_prefix']}_* or local OAuth wizard vault) not configured."
            )

        status = "BLOCKED" if blockers else "DRY_RUN_VALIDATED"
        external_id: Optional[str] = None

        if not blockers and execute_live_private_test:
            # Refresh token cleanly if near expiry & verify live OAuth channel identity strictly BEFORE upload
            loaded = self.oauth_wizard.ensure_valid_access_token(channel) or loaded
            ident = self.verify_channel_identity(channel)
            if not ident.get("identity_verified"):
                blockers.append(
                    f"CHANNEL_IDENTITY_UNVERIFIED: {ident.get('status')} ({ident.get('error') or ident.get('expected_channel_ref')})"
                )
                status = "BLOCKED"
            else:
                # Enforce privacyStatus='private' strictly for test uploads
                assert loaded is not None
                from google.oauth2.credentials import Credentials
                from googleapiclient.discovery import build
                from googleapiclient.http import MediaFileUpload

                creds = Credentials(
                    token=loaded.get("access_token"),
                    refresh_token=loaded["refresh_token"],
                    token_uri="https://oauth2.googleapis.com/token",
                    client_id=loaded["client_id"],
                    client_secret=loaded["client_secret"],
                    scopes=[
                        "https://www.googleapis.com/auth/youtube.upload",
                        "https://www.googleapis.com/auth/youtube.readonly",
                    ],
                )
                youtube = build("youtube", "v3", credentials=creds)
                body = {
                    "snippet": {
                        "title": title[:98],
                        "description": full_description[:4800],
                        "tags": json.loads(channel.metadata_defaults_json or "{}").get("tags", []),
                        "categoryId": json.loads(channel.metadata_defaults_json or "{}").get("category_id", "22"),
                    },
                    "status": {
                        "privacyStatus": "private",
                        "selfDeclaredMadeForKids": channel.made_for_kids_default,
                        "containsSyntheticMedia": True,
                    },
                }
                media = MediaFileUpload(str(video_path), chunksize=-1, resumable=True)
                res = youtube.videos().insert(part="snippet,status", body=body, media_body=media).execute()
                external_id = str(res["id"])
                status = "UPLOADED_PRIVATE"
                audit.append(
                    f"[{_now_iso()}] Verified channel {ident.get('actual_channel_id')} & uploaded privately: video_id={external_id}"
                )
                try:
                    v_check = youtube.videos().list(part="status,processingDetails", id=external_id).execute()
                    v_items = v_check.get("items") or []
                    if v_items:
                        v_st = v_items[0].get("status") or {}
                        v_pr = v_items[0].get("processingDetails") or {}
                        audit.append(
                            f"[{_now_iso()}] Live video verification: id={external_id}, privacyStatus={v_st.get('privacyStatus')}, "
                            f"uploadStatus={v_st.get('uploadStatus')}, madeForKids={v_st.get('madeForKids')}, "
                            f"processingStatus={v_pr.get('processingStatus')}"
                        )
                except Exception as v_exc:
                    audit.append(f"[{_now_iso()}] Live post-upload verification warning: {str(v_exc)[:160]}")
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
            description=full_description,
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

    def fetch_channel_analytics(
        self,
        db: Session,
        channel: ChannelProfile,
        yta_client: Optional[Any] = None,
    ) -> ChannelAnalyticsSnapshot:
        """Fetch real YouTube Analytics API data (views, retention, episodes, revenue); NEVER fabricate metrics."""
        loaded = self.oauth_wizard.ensure_valid_access_token(channel) or self.oauth_wizard.load_channel_credentials(channel)
        cred = self.channel_credentials_status(channel)
        if loaded is None and yta_client is None:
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
                    f"YouTube Analytics API credentials ({cred['credential_env_prefix']}_* or local OAuth vault) "
                    "are not connected. Displaying null/unconnected rather than fabricated analytics."
                ),
            )
            db.add(snap)
            db.commit()
            db.refresh(snap)
            return snap

        # Official YouTube Analytics API v2 path when OAuth is supplied
        if yta_client is None:
            assert loaded is not None
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build

            creds = Credentials(
                token=loaded.get("access_token"),
                refresh_token=loaded["refresh_token"],
                token_uri="https://oauth2.googleapis.com/token",
                client_id=loaded["client_id"],
                client_secret=loaded["client_secret"],
                scopes=["https://www.googleapis.com/auth/yt-analytics.readonly"],
            )
            yta = build("youtubeAnalytics", "v2", credentials=creds)
        else:
            yta = yta_client

        end_d = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        rep = yta.reports().query(
            ids="channel==MINE",
            startDate="2026-01-01",
            endDate=end_d,
            metrics="views,estimatedMinutesWatched,averageViewDuration,subscribersGained,likes,comments",
        ).execute()
        rows = rep.get("rows") or [[0, 0.0, 0.0, 0, 0, 0]]
        r0 = rows[0]
        views_val = int(r0[0])
        watch_min = float(r0[1])
        avg_dur_s = float(r0[2])
        subs_gained = int(r0[3])
        likes_val = int(r0[4])
        comments_val = int(r0[5])

        # Episode / Video comparison breakdown
        ep_rows: List[Dict[str, Any]] = []
        try:
            vid_rep = yta.reports().query(
                ids="channel==MINE",
                startDate="2026-01-01",
                endDate=end_d,
                dimensions="video",
                metrics="views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,likes",
                sort="-views",
                maxResults=10,
            ).execute()
            for vr in vid_rep.get("rows") or []:
                ep_rows.append({
                    "video_id": vr[0],
                    "views": int(vr[1]),
                    "watch_time_minutes": float(vr[2]),
                    "avg_view_duration_seconds": float(vr[3]),
                    "retention_pct": float(vr[4]),
                    "likes": int(vr[5]) if len(vr) > 5 else None,
                })
        except Exception:
            pass

        avg_ret = (
            round(sum(r["retention_pct"] for r in ep_rows if r.get("retention_pct") is not None) / len(ep_rows), 2)
            if ep_rows
            else None
        )

        # Revenue query (only available when YPP monetization & monetary scope active)
        rev_usd: Optional[float] = None
        rev_note = "YPP revenue unavailable until monetized or monetary scope granted."
        try:
            rev_rep = yta.reports().query(
                ids="channel==MINE",
                startDate="2026-01-01",
                endDate=end_d,
                metrics="estimatedRevenue",
            ).execute()
            rrows = rev_rep.get("rows") or []
            if rrows and rrows[0] and rrows[0][0] is not None:
                rev_usd = round(float(rrows[0][0]), 2)
                rev_note = "Verified live YPP estimatedRevenue from YouTube Analytics API v2."
        except Exception:
            pass

        # Grounded original content recommendations computed from real observed metrics only
        perf_recs: List[str] = []
        if views_val == 0:
            perf_recs.append("Zero views recorded so far — publish approved Shorts/long-form pilots to unlock retention telemetry.")
        else:
            if avg_ret is not None and avg_ret < 55.0:
                perf_recs.append(f"Average retention {avg_ret}% is below 55% target: sharpen first 3-second hook and tighten transitions.")
            elif avg_ret is not None:
                perf_recs.append(f"Strong retention ({avg_ret}%): replicate winning hook pacing on upcoming Season 1 episodes.")
            if len(ep_rows) >= 2:
                top_v = max(ep_rows, key=lambda x: x["views"])
                perf_recs.append(f"Top video '{top_v['video_id']}' ({top_v['views']} views, {top_v['retention_pct']}% retention) outperforms peers — prioritize follow-up continuity.")

        breakdown = {
            "episode_comparisons": ep_rows,
            "revenue_status": rev_note,
            "data_driven_recommendations": perf_recs,
        }
        snap = ChannelAnalyticsSnapshot(
            id=str(uuid.uuid4()),
            channel_id=channel.id,
            source="youtube_analytics_api",
            views=views_val,
            watch_time_minutes=watch_min,
            avg_view_duration_seconds=avg_dur_s,
            retention_pct=avg_ret,
            subscribers_gained=subs_gained,
            likes=likes_val,
            comments=comments_val,
            traffic_sources_json=json.dumps(breakdown),
            estimated_revenue_usd=rev_usd,
            is_verified_live=True,
            notes="Verified live query from YouTube Analytics API v2 (channel==MINE).",
        )
        db.add(snap)
        db.commit()
        db.refresh(snap)
        return snap

    @staticmethod
    def _hex_to_rgb(hex_color: str, fallback: tuple[int, int, int] = (14, 165, 233)) -> tuple[int, int, int]:
        raw = hex_color.strip().lstrip("#")
        if len(raw) == 6:
            return (int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16))
        return fallback

    @staticmethod
    def _load_pil_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        for cand in [
            Path("C:/Windows/Fonts/arialbd.ttf"),
            Path("C:/Windows/Fonts/segoeui.ttf"),
            Path("C:/Windows/Fonts/arial.ttf"),
        ]:
            if cand.exists():
                return ImageFont.truetype(str(cand), size=size)
        return ImageFont.load_default()

    def generate_channel_branding_kit(self, db: Session, channel: ChannelProfile) -> Dict[str, Any]:
        """Generate crisp local PNG Logo (1024x1024), Banner (2560x1440), descriptions, keywords, playlists & handles."""
        branding = json.loads(channel.branding_json or "{}")
        meta_defaults = json.loads(channel.metadata_defaults_json or "{}")
        schedule = json.loads(channel.publishing_schedule_json or "{}")

        primary_rgb = self._hex_to_rgb(branding.get("primary_color", "#0EA5E9"))
        accent_rgb = self._hex_to_rgb(branding.get("accent_color", "#38BDF8"), fallback=(56, 189, 248))

        out_dir = ROOT_DIR / "assets" / "branding"
        out_dir.mkdir(parents=True, exist_ok=True)
        logo_path = out_dir / f"{channel.slug}_logo.png"
        banner_path = out_dir / f"{channel.slug}_banner.png"

        # 1. Square Logo PNG (1024x1024) with generous inner padding so text never touches rings
        logo_img = Image.new("RGB", (1024, 1024), (8, 12, 22))
        ld = ImageDraw.Draw(logo_img)
        for y in range(1024):
            blend = y / 1023.0
            row_col = tuple(int(8 + blend * primary_rgb[i] * 0.24) for i in range(3))
            ld.line([(0, y), (1024, y)], fill=row_col)
        # Subtle inner radial glow card
        ld.ellipse([84, 84, 940, 940], fill=(10, 16, 28), outline=primary_rgb, width=18)
        ld.ellipse([118, 118, 906, 906], outline=accent_rgb, width=6)
        # Top accent emblem bar inside safe circle
        ld.rounded_rectangle([392, 212, 632, 228], radius=8, fill=accent_rgb)

        initials = "".join(w[0].upper() for w in channel.name.split()[:2]) or "NX"
        font_big = self._load_pil_font(232)
        tb = ld.textbbox((0, 0), initials, font=font_big)
        ld.text(((1024 - (tb[2] - tb[0])) // 2, 278), initials, fill=(248, 250, 252), font=font_big)

        wm = str(branding.get("watermark") or channel.name.upper())[:24]
        font_sub = self._load_pil_font(44)
        for fsz in (44, 38, 34, 30):
            cand_f = self._load_pil_font(fsz)
            tw_box = ld.textbbox((0, 0), wm, font=cand_f)
            if (tw_box[2] - tw_box[0]) <= 640:
                font_sub = cand_f
                break
        tw = ld.textbbox((0, 0), wm, font=font_sub)
        ld.text(((1024 - (tw[2] - tw[0])) // 2, 592), wm, fill=accent_rgb, font=font_sub)

        handle_str = str(meta_defaults.get("youtube_handle") or (CHANNEL_HANDLE_SUGGESTIONS.get(channel.slug) or [""])[0])
        if handle_str:
            font_hdl = self._load_pil_font(28)
            th = ld.textbbox((0, 0), handle_str, font=font_hdl)
            ld.text(((1024 - (th[2] - th[0])) // 2, 676), handle_str, fill=(148, 163, 184), font=font_hdl)
        logo_tmp = logo_path.with_suffix(".tmp.png")
        logo_img.save(logo_tmp, format="PNG")
        os.replace(logo_tmp, logo_path)

        # 2. YouTube Channel Banner PNG (2560x1440, centered TV/desktop/mobile safe zone 1546x423 -> x:507..2053, y:508..931)
        banner_img = Image.new("RGB", (2560, 1440), (7, 11, 20))
        bd = ImageDraw.Draw(banner_img)
        for y in range(1440):
            blend = y / 1439.0
            row_col = tuple(int(7 + blend * primary_rgb[i] * 0.28) for i in range(3))
            bd.line([(0, y), (2560, y)], fill=row_col)
        # Ambient subtle geometric accents outside safe box (visible on TV/desktop)
        bd.rectangle([0, 0, 2560, 16], fill=primary_rgb)
        bd.rectangle([0, 1424, 2560, 1440], fill=accent_rgb)
        # Safe center frame (1546x423)
        bd.rounded_rectangle([507, 508, 2053, 931], radius=24, fill=(10, 16, 30), outline=primary_rgb, width=6)
        bd.rectangle([507, 508, 539, 931], fill=accent_rgb)
        font_btitle = self._load_pil_font(104)
        font_btag = self._load_pil_font(40)
        font_bmeta = self._load_pil_font(30)
        title_box = bd.textbbox((0, 0), channel.name, font=font_btitle)
        bd.text(((2560 - (title_box[2] - title_box[0])) // 2, 558), channel.name, fill=(255, 255, 255), font=font_btitle)
        tag_box = bd.textbbox((0, 0), channel.tagline[:76], font=font_btag)
        bd.text(((2560 - (tag_box[2] - tag_box[0])) // 2, 696), channel.tagline[:76], fill=accent_rgb, font=font_btag)
        meta_line = f"{handle_str}  •  {schedule.get('cadence', 'Weekly')}  •  {schedule.get('time_ist', '18:30')} IST"
        meta_box = bd.textbbox((0, 0), meta_line, font=font_bmeta)
        bd.text(((2560 - (meta_box[2] - meta_box[0])) // 2, 782), meta_line, fill=(203, 213, 225), font=font_bmeta)
        banner_tmp = banner_path.with_suffix(".tmp.png")
        banner_img.save(banner_tmp, format="PNG")
        os.replace(banner_tmp, banner_path)

        first_5 = (
            db.query(SeriesEpisode)
            .filter(SeriesEpisode.channel_id == channel.id)
            .order_by(SeriesEpisode.episode_number)
            .limit(5)
            .all()
        )
        cat_id = str(meta_defaults.get("category_id") or "22")
        disclosure = (
            "Fictional animated story generated with open-weight AI models (Apache-2.0)."
            if channel.slug in {"wildheart_stories", "nexus_cinema"}
            else (
                "Speculative scenario clearly distinguishes hypotheses from established scientific consensus."
                if channel.slug == "beyond_reality"
                else (
                    "Historical educational documentary; visual reconstructions accompany cited primary sources."
                    if channel.slug == "origins_uncovered"
                    else "Covers verified workflows and documented NEXUS AI Studio engineering capabilities."
                )
            )
        )
        custom_desc = str(meta_defaults.get("channel_description") or "").strip()
        editable_description = (
            custom_desc
            if custom_desc
            else (
                f"{channel.name} — {channel.tagline}\n\n"
                f"Focus: {channel.niche}\n"
                f"Cadence: {schedule.get('cadence', 'Weekly')} ({', '.join(schedule.get('days', []))} at {schedule.get('time_ist', '18:30')} IST)\n\n"
                f"Transparency Disclosure: {disclosure}\n"
                "Voice/Model Attributions (if applicable for episode): Auto-appended upon private upload.\n"
            )
        )
        keywords = list(meta_defaults.get("tags") or [])
        playlists = list(meta_defaults.get("playlists") or CHANNEL_PLAYLISTS.get(channel.slug, ["Season 1"]))
        verified_handle = bool(meta_defaults.get("handle_verified")) and bool(meta_defaults.get("youtube_handle"))
        return {
            "channel_id": channel.id,
            "slug": channel.slug,
            "name": channel.name,
            "logo_png": str(logo_path),
            "banner_png": str(banner_path),
            "logo_size": "1024x1024",
            "banner_size": "2560x1440 (safe center 1546x423)",
            "youtube_handle": meta_defaults.get("youtube_handle"),
            "suggested_handles": CHANNEL_HANDLE_SUGGESTIONS.get(channel.slug, [f"@{channel.slug}"]),
            "handle_availability_verified": verified_handle,
            "handle_availability_note": (
                f"Verified created YouTube channel handle: {meta_defaults.get('youtube_handle')}"
                if verified_handle
                else "Unverified suggestions — check handle availability manually inside YouTube Studio before creating the channel."
            ),
            "keywords": keywords,
            "audience_setting": {
                "classification": channel.audience_classification,
                "made_for_kids_default": channel.made_for_kids_default,
            },
            "youtube_category": {
                "id": cat_id,
                "label": CATEGORY_LABELS.get(cat_id, "Entertainment"),
            },
            "playlists": playlists,
            "first_5_episode_titles": [
                {"episode_number": ep.episode_number, "title": ep.title, "status": ep.status}
                for ep in first_5
            ],
            "thumbnail_design_guidelines": {
                "template": branding.get("thumbnail_template", "cinematic_framed"),
                "primary_color": branding.get("primary_color"),
                "accent_color": branding.get("accent_color"),
                "typography": branding.get("font_style"),
                "rules": "2-4 word high-contrast hook (>=48px header, bottom-left safe zone clear of Shorts UI overlays, sharp subject contrast).",
            },
            "publishing_schedule": schedule,
            "editable_description_template": editable_description,
            "oauth_credentials": self.channel_credentials_status(channel),
            "oauth_setup_guide_path": str(ROOT_DIR / "documentation" / "YOUTUBE_OAUTH_SETUP.md"),
        }
