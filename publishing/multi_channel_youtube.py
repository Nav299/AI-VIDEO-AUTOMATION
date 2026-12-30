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
    "beyond_reality": ["@beyondrealitystudio-w5h", "@BeyondRealitySciFi", "@BeyondRealityWhatIf", "@NexusBeyondReality"],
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
        "description": job.description or "",
        "tags": json.loads(job.tags_json or "[]"),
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
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "updated_at": job.updated_at.isoformat() if job.updated_at else None,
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
        localizations: Optional[Dict[str, Dict[str, str]]] = None,
        caption_tracks: Optional[Dict[str, str]] = None,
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
                default_lang = str(channel.default_language or "en").strip() or "en"
                body = {
                    "snippet": {
                        "title": title[:98],
                        "description": full_description[:4800],
                        "tags": json.loads(channel.metadata_defaults_json or "{}").get("tags", []),
                        "categoryId": json.loads(channel.metadata_defaults_json or "{}").get("category_id", "22"),
                        "defaultLanguage": default_lang,
                        "defaultAudioLanguage": default_lang,
                    },
                    "status": {
                        "privacyStatus": "private",
                        "selfDeclaredMadeForKids": channel.made_for_kids_default,
                        "containsSyntheticMedia": True,
                    },
                }
                clean_locs = self._sanitize_localizations(localizations)
                insert_part = "snippet,status"
                if clean_locs:
                    body["localizations"] = clean_locs
                    insert_part = "snippet,status,localizations"
                media = MediaFileUpload(str(video_path), chunksize=-1, resumable=True)
                res = youtube.videos().insert(part=insert_part, body=body, media_body=media).execute()
                external_id = str(res["id"])
                status = "UPLOADED_PRIVATE"
                audit.append(
                    f"[{_now_iso()}] Verified channel {ident.get('actual_channel_id')} & uploaded privately: video_id={external_id}"
                )
                if clean_locs:
                    audit.append(f"[{_now_iso()}] Attached YouTube localized metadata for languages={sorted(clean_locs.keys())}.")
                if caption_tracks:
                    for cap_lang, srt_file in caption_tracks.items():
                        srt_p = Path(srt_file)
                        if srt_p.exists():
                            try:
                                cap_media = MediaFileUpload(str(srt_p), mimetype="application/x-subrip", resumable=False)
                                youtube.captions().insert(
                                    part="snippet",
                                    body={"snippet": {"videoId": external_id, "language": cap_lang, "name": f"{cap_lang.upper()} Subtitles", "isDraft": False}},
                                    media_body=cap_media,
                                ).execute()
                                audit.append(f"[{_now_iso()}] Uploaded YouTube caption track ({cap_lang}) for video_id={external_id}.")
                            except Exception as cap_exc:
                                audit.append(f"[{_now_iso()}] Caption upload warning ({cap_lang}): {str(cap_exc)[:160]}")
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

    def _resumable_sessions_path(self) -> Path:
        p = self.settings.storage_dir / "oauth_tokens" / "_resumable_sessions.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def _save_resumable_session(self, job_id: str, meta: Dict[str, Any]) -> None:
        p = self._resumable_sessions_path()
        try:
            cur = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        except Exception:
            cur = {}
        cur[job_id] = meta
        # Keep only the latest 100 session entries
        if len(cur) > 100:
            for k in list(cur.keys())[:-100]:
                cur.pop(k, None)
        p.write_text(json.dumps(cur, indent=2), encoding="utf-8")

    def _get_resumable_session(self, job_id: str) -> Optional[Dict[str, Any]]:
        p = self._resumable_sessions_path()
        if not p.exists():
            return None
        try:
            return json.loads(p.read_text(encoding="utf-8")).get(job_id)
        except Exception:
            return None

    def init_resumable_upload(
        self,
        db: Session,
        channel: ChannelProfile,
        target_channel_slug: str,
        title: str,
        description: str,
        tags: Optional[List[str]],
        category_id: str,
        playlist_name: str,
        scheduled_for: Optional[str],
        privacy_status: str,
        made_for_kids: bool,
        contains_synthetic_media: bool,
        file_name: str,
        file_size_bytes: int,
        content_type: str = "video/mp4",
        content_hash: str = "",
        human_approved: bool = False,
        licensing_cleared: bool = False,
        approved_by: str = "",
        browser_origin: Optional[str] = None,
        post_fn: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """Initiate an isolated approval-gated YouTube Data API v3 resumable upload session (no tokens exposed)."""
        import httpx

        audit = [f"[{_now_iso()}] Resumable init requested for channel={channel.slug} file={file_name} ({file_size_bytes} bytes)"]
        blockers: List[str] = []

        verified_match = channel.slug == target_channel_slug
        if not verified_match:
            blockers.append(f"CROSS_CHANNEL_MISMATCH: expected '{channel.slug}', received '{target_channel_slug}'.")
        if not channel.is_active:
            blockers.append(f"Channel '{channel.slug}' is paused/inactive.")
        if channel.emergency_stopped:
            blockers.append(f"Channel '{channel.slug}' emergency stop is ACTIVE.")
        if not human_approved:
            blockers.append("APPROVAL_ONLY_REQUIRED: Explicit human approval is mandatory before creating an upload session.")
        if not licensing_cleared:
            blockers.append("LICENSING_REQUIRED: Confirm commercial/attribution clearance before initiating upload.")
        if file_size_bytes <= 0:
            blockers.append("INVALID_VIDEO_FILE: Video file size must be > 0 bytes.")

        requested_privacy = (privacy_status or "private").strip().lower()
        if requested_privacy not in {"private", "unlisted", "public"}:
            blockers.append(f"Invalid privacy_status '{requested_privacy}'.")
        if requested_privacy == "public" and not self.settings.auto_publish_enabled:
            blockers.append("PUBLIC_PUBLISHING_DISABLED: Global NEXUS_AUTO_PUBLISH_ENABLED is False (approval-only private uploads).")
        if not self.settings.auto_publish_enabled and requested_privacy != "private":
            blockers.append("APPROVAL_ONLY_PRIVATE_GATE: Only 'private' uploads are allowed while auto-publishing is disabled.")

        if content_hash:
            dup = (
                db.query(ChannelPublishJob)
                .filter(
                    ChannelPublishJob.channel_id == channel.id,
                    ChannelPublishJob.content_hash == content_hash,
                    ChannelPublishJob.status.in_(["UPLOADED_PRIVATE", "PUBLISHED"]),
                )
                .first()
            )
            if dup is not None:
                blockers.append(f"DUPLICATE_UPLOAD_BLOCKED: content_hash '{content_hash[:12]}' already uploaded (video_id={dup.external_video_id}).")

        clean_tags = [str(t).strip()[:30] for t in (tags or []) if str(t).strip()][:25]
        effective_privacy = "private" if not self.settings.auto_publish_enabled else requested_privacy

        ident: Dict[str, Any] = {}
        loaded: Optional[Dict[str, Any]] = None
        if not blockers:
            loaded = self.oauth_wizard.ensure_valid_access_token(channel) or self.oauth_wizard.load_channel_credentials(channel)
            if not loaded or not loaded.get("access_token"):
                blockers.append(
                    f"Channel '{channel.slug}' Google OAuth is not authorized yet. Authorize channel '{channel.name}' first."
                )
            elif post_fn is None:
                ident = self.verify_channel_identity(channel)
                if not ident.get("identity_verified"):
                    blockers.append(
                        f"CHANNEL_IDENTITY_UNVERIFIED: {ident.get('status')} ({ident.get('error') or ident.get('expected_channel_ref')})"
                    )

        session_uri: Optional[str] = None
        status = "BLOCKED" if blockers else "RESUMABLE_SESSION_READY"
        if not blockers:
            assert loaded is not None
            snippet: Dict[str, Any] = {
                "title": (title or file_name or "Untitled Episode")[:98],
                "description": (description or "")[:4900],
                "categoryId": str(category_id or "22"),
            }
            if clean_tags:
                snippet["tags"] = clean_tags
            yt_status: Dict[str, Any] = {
                "privacyStatus": effective_privacy,
                "selfDeclaredMadeForKids": bool(made_for_kids),
                "containsSyntheticMedia": bool(contains_synthetic_media),
            }
            if scheduled_for and effective_privacy == "private":
                yt_status["publishAt"] = scheduled_for
            body = {"snippet": snippet, "status": yt_status}
            headers = {
                "Authorization": f"Bearer {loaded['access_token']}",
                "Content-Type": "application/json; charset=UTF-8",
                "X-Upload-Content-Length": str(int(file_size_bytes)),
                "X-Upload-Content-Type": content_type or "video/mp4",
            }
            if browser_origin:
                headers["Origin"] = browser_origin
            init_url = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"
            if post_fn is not None:
                resp_data = post_fn(init_url, headers=headers, json_body=body)
                session_uri = str(resp_data.get("location") or "")
            else:
                r = httpx.post(init_url, headers=headers, json=body, timeout=30.0)
                if r.status_code >= 400:
                    raise RuntimeError(f"YouTube resumable session init failed ({r.status_code}): {r.text[:260]}")
                session_uri = str(r.headers.get("location") or r.headers.get("Location") or "")
            if not session_uri:
                raise RuntimeError("YouTube Data API did not return a resumable upload Location URI.")
            audit.append(
                f"[{_now_iso()}] Resumable session initiated cleanly (approved_by={approved_by or 'Human Producer'}, privacy={effective_privacy}, verified_id={ident.get('actual_channel_id') or channel.youtube_channel_ref})."
            )
        else:
            audit.append(f"[{_now_iso()}] BLOCKED: {'; '.join(blockers)}")

        job = ChannelPublishJob(
            id=str(uuid.uuid4()),
            channel_id=channel.id,
            target_channel_slug=target_channel_slug,
            verified_channel_match=verified_match,
            privacy_status=effective_privacy,
            title=(title or file_name or "Untitled")[:140],
            description=(description or "")[:4900],
            tags_json=json.dumps(clean_tags),
            playlist_name=playlist_name or "Season 1",
            scheduled_for=scheduled_for,
            made_for_kids=bool(made_for_kids),
            contains_synthetic_media=bool(contains_synthetic_media),
            content_hash=content_hash or "",
            status=status,
            blocker_reason="; ".join(blockers) if blockers else None,
            audit_log_json=json.dumps(audit),
        )
        db.add(job)
        db.commit()
        db.refresh(job)

        if session_uri:
            self._save_resumable_session(
                job.id,
                {
                    "session_uri": session_uri,
                    "channel_id": channel.id,
                    "channel_slug": channel.slug,
                    "total_bytes": int(file_size_bytes),
                    "content_type": content_type or "video/mp4",
                },
            )
        return {
            "job": serialize_publish_job(job),
            "session_uri": session_uri,
            "verified_channel_id": ident.get("actual_channel_id") or channel.youtube_channel_ref,
            "verified_channel_title": ident.get("actual_channel_title") or channel.name,
        }

    def upload_resumable_chunk(
        self,
        db: Session,
        job: ChannelPublishJob,
        chunk_bytes: bytes,
        start_byte: int,
        total_bytes: int,
        put_fn: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """Forward a byte chunk over YouTube's resumable upload URI (server-relay fallback; zero secrets exposed)."""
        import httpx

        sess = self._get_resumable_session(job.id)
        if not sess or not sess.get("session_uri"):
            raise ValueError(f"Resumable upload session for job '{job.id}' not found or expired.")
        if len(chunk_bytes) == 0:
            raise ValueError("Chunk payload cannot be empty.")

        end_byte = start_byte + len(chunk_bytes) - 1
        headers = {
            "Content-Type": str(sess.get("content_type") or "video/mp4"),
            "Content-Length": str(len(chunk_bytes)),
            "Content-Range": f"bytes {start_byte}-{end_byte}/{total_bytes}",
        }
        uri = str(sess["session_uri"])
        if put_fn is not None:
            res_obj = put_fn(uri, headers=headers, content=chunk_bytes)
            status_code = int(res_obj.get("status_code", 200))
            body = res_obj.get("json") or {}
        else:
            r = httpx.put(uri, headers=headers, content=chunk_bytes, timeout=120.0)
            status_code = r.status_code
            try:
                body = r.json() if r.content else {}
            except Exception:
                body = {}
            if status_code not in {200, 201, 308}:
                raise RuntimeError(f"Chunk upload failed ({status_code}): {r.text[:240]}")

        completed = status_code in {200, 201} and bool(body.get("id"))
        if completed:
            vid_id = str(body["id"])
            job.external_video_id = vid_id
            job.status = "PUBLISHED" if (self.settings.auto_publish_enabled and job.privacy_status == "public") else "UPLOADED_PRIVATE"
            audit = json.loads(job.audit_log_json or "[]")
            audit.append(f"[{_now_iso()}] Resumable upload completed cleanly: video_id={vid_id} ({total_bytes} bytes)")
            job.audit_log_json = json.dumps(audit)
            db.commit()
            db.refresh(job)
        elif job.status != "UPLOADING":
            job.status = "UPLOADING"
            db.commit()
            db.refresh(job)

        return {
            "job": serialize_publish_job(job),
            "status_code": status_code,
            "completed": completed,
            "uploaded_through_byte": end_byte + 1,
            "progress_pct": round(((end_byte + 1) / float(max(1, total_bytes))) * 100.0, 2),
            "external_video_id": job.external_video_id,
        }

    def complete_resumable_upload(
        self,
        db: Session,
        job: ChannelPublishJob,
        external_video_id: str,
        notes: str = "",
    ) -> ChannelPublishJob:
        """Record completion after direct browser resumable PUT returns a YouTube video ID."""
        vid = (external_video_id or "").strip()
        if not vid:
            raise ValueError("external_video_id is required to mark upload complete.")
        job.external_video_id = vid
        job.status = "PUBLISHED" if (self.settings.auto_publish_enabled and job.privacy_status == "public") else "UPLOADED_PRIVATE"
        audit = json.loads(job.audit_log_json or "[]")
        audit.append(f"[{_now_iso()}] Upload finalized: video_id={vid} privacy={job.privacy_status} {notes}".strip())
        job.audit_log_json = json.dumps(audit)
        db.commit()
        db.refresh(job)
        return job

    @staticmethod
    def _sanitize_localizations(localizations: Optional[Dict[str, Dict[str, str]]]) -> Dict[str, Dict[str, str]]:
        out: Dict[str, Dict[str, str]] = {}
        for lg, payload in (localizations or {}).items():
            code = str(lg or "").strip()
            if not code or not isinstance(payload, dict):
                continue
            t = str(payload.get("title") or "").strip()[:100]
            d = str(payload.get("description") or "").strip()[:4900]
            if t:
                out[code] = {"title": t, "description": d}
        return out

    def upload_video_captions(
        self,
        db: Session,
        channel: ChannelProfile,
        job: ChannelPublishJob,
        language: str,
        srt_path: Path,
        name: Optional[str] = None,
        post_fn: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """Upload a pre-timed UTF-8 SRT subtitle track via YouTube Data API v3 `captions.insert`."""
        if not job.external_video_id:
            raise ValueError("Video must complete upload (external_video_id) before uploading captions.")
        if not srt_path.exists() or srt_path.stat().st_size == 0:
            raise ValueError(f"Subtitle file missing or empty: {srt_path}")
        lang_code = str(language or "en").strip()
        track_name = (name or f"{lang_code.upper()} Subtitles")[:150]
        if post_fn is not None:
            res = post_fn(
                "https://www.googleapis.com/upload/youtube/v3/captions?part=snippet",
                language=lang_code,
                video_id=job.external_video_id,
                name=track_name,
                srt_bytes=srt_path.read_bytes(),
            )
        else:
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build
            from googleapiclient.http import MediaFileUpload

            loaded = self.oauth_wizard.ensure_valid_access_token(channel) or self.oauth_wizard.load_channel_credentials(channel)
            if not loaded or not loaded.get("access_token"):
                raise ValueError(f"OAuth credentials missing/unconnected for channel '{channel.slug}'.")
            creds = Credentials(
                token=loaded.get("access_token"),
                refresh_token=loaded["refresh_token"],
                token_uri="https://oauth2.googleapis.com/token",
                client_id=loaded["client_id"],
                client_secret=loaded["client_secret"],
                scopes=[
                    "https://www.googleapis.com/auth/youtube.force-ssl",
                    "https://www.googleapis.com/auth/youtube.upload",
                ],
            )
            yt = build("youtube", "v3", credentials=creds)
            media = MediaFileUpload(str(srt_path), mimetype="application/x-subrip", resumable=False)
            res = yt.captions().insert(
                part="snippet",
                body={"snippet": {"videoId": job.external_video_id, "language": lang_code, "name": track_name, "isDraft": False}},
                media_body=media,
            ).execute()

        audit = json.loads(job.audit_log_json or "[]")
        audit.append(f"[{_now_iso()}] Uploaded YouTube caption track ({lang_code}) for video_id={job.external_video_id}.")
        job.audit_log_json = json.dumps(audit)
        db.commit()
        db.refresh(job)
        return {"ok": True, "video_id": job.external_video_id, "language": lang_code, "caption_response": res}

    def inspect_multilingual_capabilities(self, channel: ChannelProfile) -> Dict[str, Any]:
        """Verify live channel status & report exact YouTube Data API v3 vs YouTube Studio MLA capabilities."""
        ident = self.verify_channel_identity(channel)
        yt_status = ident.get("youtube_status") or {}
        return {
            "channel_slug": channel.slug,
            "channel_name": channel.name,
            "oauth_status": ident.get("status"),
            "identity_verified": bool(ident.get("identity_verified")),
            "youtube_channel_id": ident.get("actual_channel_id") or channel.youtube_channel_ref,
            "long_uploads_status": yt_status.get("longUploadsStatus"),
            "advanced_features_api_observable": False,
            "advanced_features_note": (
                "YouTube Data API v3 exposes longUploadsStatus (Intermediate features), but does not expose a direct "
                "multiLanguageAudioEligible flag; verify Advanced Features eligibility in YouTube Studio -> Settings -> Channel -> Feature eligibility."
            ),
            "api_supported_multilingual_delivery": {
                "videos_localizations": True,
                "captions_insert_srt": True,
                "audio_tracks_insert": False,
            },
            "youtube_studio_manual_step": (
                "Upload the exported 48kHz AAC `.m4a` tracks under YouTube Studio -> Subtitles/Languages -> Add Language -> Audio."
            ),
        }

    def set_video_thumbnail(
        self,
        db: Session,
        channel: ChannelProfile,
        job: ChannelPublishJob,
        image_bytes: bytes,
        content_type: str = "image/jpeg",
        post_fn: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """Upload custom thumbnail (<= 2 MB JPEG/PNG) for an uploaded video on the matching channel."""
        import httpx

        if not job.external_video_id:
            raise ValueError("Video must complete upload (external_video_id) before setting thumbnail.")
        if len(image_bytes) == 0 or len(image_bytes) > 2 * 1024 * 1024:
            raise ValueError("YouTube thumbnail must be >0 bytes and <= 2 MB.")
        if not (
            image_bytes.startswith(b"\xff\xd8")
            or image_bytes.startswith(b"\x89PNG\r\n\x1a\n")
            or image_bytes[:4] == b"RIFF"
        ):
            raise ValueError("Invalid thumbnail image bytes (expected JPEG, PNG, or WebP).")

        loaded = self.oauth_wizard.ensure_valid_access_token(channel) or self.oauth_wizard.load_channel_credentials(channel)
        if not loaded or not loaded.get("access_token"):
            raise ValueError(f"OAuth credentials missing/unconnected for channel '{channel.slug}'.")

        thumb_url = f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={job.external_video_id}&uploadType=media"
        headers = {
            "Authorization": f"Bearer {loaded['access_token']}",
            "Content-Type": content_type or "image/jpeg",
        }
        if post_fn is not None:
            res = post_fn(thumb_url, headers=headers, content=image_bytes)
        else:
            r = httpx.post(thumb_url, headers=headers, content=image_bytes, timeout=45.0)
            if r.status_code >= 400:
                raise RuntimeError(f"YouTube thumbnail upload failed ({r.status_code}): {r.text[:240]}")
            res = r.json()

        audit = json.loads(job.audit_log_json or "[]")
        audit.append(f"[{_now_iso()}] Custom thumbnail uploaded ({len(image_bytes)} bytes) for video_id={job.external_video_id}.")
        job.audit_log_json = json.dumps(audit)
        db.commit()
        db.refresh(job)
        return {"ok": True, "video_id": job.external_video_id, "bytes": len(image_bytes), "youtube_response": res}

    def update_publish_job_metadata(
        self,
        db: Session,
        channel: ChannelProfile,
        job: ChannelPublishJob,
        title: Optional[str] = None,
        description: Optional[str] = None,
        tags: Optional[List[str]] = None,
        category_id: Optional[str] = None,
        playlist_name: Optional[str] = None,
        scheduled_for: Optional[str] = None,
        made_for_kids: Optional[bool] = None,
        contains_synthetic_media: Optional[bool] = None,
        privacy_status: Optional[str] = None,
        sync_youtube: bool = False,
        put_fn: Optional[Any] = None,
    ) -> ChannelPublishJob:
        """Edit local & (optionally) live YouTube video metadata while enforcing the approval-only privacy lock."""
        if privacy_status is not None:
            req_priv = privacy_status.strip().lower()
            if req_priv not in {"private", "unlisted", "public"}:
                raise ValueError(f"Unsupported privacy_status '{req_priv}'.")
            if not self.settings.auto_publish_enabled and req_priv != "private":
                raise ValueError("PUBLIC_PUBLISHING_DISABLED: Cannot switch video out of 'private' while auto_publish_enabled is False.")
            job.privacy_status = req_priv
        if title is not None:
            job.title = title.strip()[:140]
        if description is not None:
            job.description = description.strip()[:4900]
        if tags is not None:
            job.tags_json = json.dumps([str(t).strip()[:30] for t in tags if str(t).strip()][:25])
        if playlist_name is not None:
            job.playlist_name = playlist_name.strip()[:120]
        if scheduled_for is not None:
            job.scheduled_for = scheduled_for.strip() or None
        if made_for_kids is not None:
            job.made_for_kids = bool(made_for_kids)
        if contains_synthetic_media is not None:
            job.contains_synthetic_media = bool(contains_synthetic_media)

        audit = json.loads(job.audit_log_json or "[]")
        if sync_youtube and job.external_video_id:
            import httpx

            loaded = self.oauth_wizard.ensure_valid_access_token(channel) or self.oauth_wizard.load_channel_credentials(channel)
            if not loaded or not loaded.get("access_token"):
                raise ValueError(f"OAuth credentials missing for live YouTube metadata sync on '{channel.slug}'.")
            body = {
                "id": job.external_video_id,
                "snippet": {
                    "title": job.title[:98],
                    "description": (job.description or "")[:4900],
                    "tags": json.loads(job.tags_json or "[]"),
                    "categoryId": str(category_id or json.loads(channel.metadata_defaults_json or "{}").get("category_id", "22")),
                },
                "status": {
                    "privacyStatus": job.privacy_status,
                    "selfDeclaredMadeForKids": bool(job.made_for_kids),
                    "containsSyntheticMedia": bool(job.contains_synthetic_media),
                },
            }
            upd_url = "https://www.googleapis.com/youtube/v3/videos?part=snippet,status"
            hdrs = {"Authorization": f"Bearer {loaded['access_token']}", "Content-Type": "application/json"}
            if put_fn is not None:
                put_fn(upd_url, headers=hdrs, json_body=body)
            else:
                r = httpx.put(upd_url, headers=hdrs, json=body, timeout=30.0)
                if r.status_code >= 400:
                    raise RuntimeError(f"YouTube videos.update failed ({r.status_code}): {r.text[:240]}")
            audit.append(f"[{_now_iso()}] Synced updated metadata to YouTube video_id={job.external_video_id}.")
        else:
            audit.append(f"[{_now_iso()}] Updated staged metadata locally.")
        job.audit_log_json = json.dumps(audit)
        db.commit()
        db.refresh(job)
        return job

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
