"""Official publishing API adapters (YouTube Data API v3, Meta Instagram/Facebook Reels)."""

from __future__ import annotations

import json
from typing import Any, Dict

from sqlalchemy.orm import Session

from backend.config import Settings
from backend.db_models import ProductionJob, PublishRecord
from backend.state_machine import JobState, JobStateMachine
from publishing.compliance import PublishingComplianceGuard


class PublishingOrchestrator:
    """Validates compliance gates and builds/executes official platform publishing requests."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.guard = PublishingComplianceGuard(settings)

    def publish(
        self,
        db: Session,
        job: ProductionJob,
        platform: str,
        execute_live_api: bool = False,
        made_for_kids: bool = True,
        synthetic_media_disclosed: bool = True,
    ) -> PublishRecord:
        gate = self.guard.check_gates(
            db=db,
            job=job,
            platform=platform,
            execute_live_api=execute_live_api,
            made_for_kids=made_for_kids,
            synthetic_media_disclosed=synthetic_media_disclosed,
        )

        story_plan = json.loads(job.story_plan_json or "{}")
        payload = self._build_platform_payload(
            job=job,
            story_plan=story_plan,
            platform=platform,
            made_for_kids=made_for_kids,
            synthetic_media_disclosed=synthetic_media_disclosed,
        )

        if not gate.allowed:
            record = PublishRecord(
                job_id=job.id,
                platform=platform,
                format_type=job.target_format,
                status=gate.block_code or "blocked",
                content_hash=job.content_hash or "",
                made_for_kids=made_for_kids,
                synthetic_media_disclosed=synthetic_media_disclosed,
                metadata_json=json.dumps(payload, ensure_ascii=False),
                error_message="; ".join(gate.reasons),
            )
            db.add(record)
            db.flush()
            return record

        if not execute_live_api:
            record = PublishRecord(
                job_id=job.id,
                platform=platform,
                format_type=job.target_format,
                status="dry_run_validated",
                content_hash=job.content_hash or "",
                external_post_id=f"dryrun_{platform}_{job.id[:8]}",
                made_for_kids=made_for_kids,
                synthetic_media_disclosed=synthetic_media_disclosed,
                metadata_json=json.dumps(payload, ensure_ascii=False),
            )
            db.add(record)
            db.flush()
            return record

        # Live official API verification (requires real OAuth tokens in env)
        if platform == "youtube":
            if not (
                self.settings.youtube_client_id
                and self.settings.youtube_client_secret
                and self.settings.youtube_refresh_token
            ):
                raise RuntimeError(
                    "YouTube OAuth credentials (YOUTUBE_CLIENT_ID/SECRET/REFRESH_TOKEN) are not set in environment."
                )
            external_id = self._upload_youtube_official(job, payload)
        elif platform in {"instagram", "facebook"}:
            if not self.settings.meta_access_token:
                raise RuntimeError("META_ACCESS_TOKEN is not set in environment.")
            external_id = self._upload_meta_official(platform, job, payload)
        else:
            raise ValueError(f"Unsupported platform: {platform}")

        JobStateMachine.transition(job, JobState.PUBLISHING, f"Publishing to {platform}")
        record = PublishRecord(
            job_id=job.id,
            platform=platform,
            format_type=job.target_format,
            status="published",
            content_hash=job.content_hash or "",
            external_post_id=external_id,
            made_for_kids=made_for_kids,
            synthetic_media_disclosed=synthetic_media_disclosed,
            metadata_json=json.dumps(payload, ensure_ascii=False),
        )
        db.add(record)
        JobStateMachine.transition(job, JobState.PUBLISHED, f"Published to {platform}: {external_id}")
        db.flush()
        return record

    @staticmethod
    def _build_platform_payload(
        job: ProductionJob,
        story_plan: Dict[str, Any],
        platform: str,
        made_for_kids: bool,
        synthetic_media_disclosed: bool,
    ) -> Dict[str, Any]:
        disclosure = story_plan.get(
            "ai_disclosure_text",
            "Created with AI-assisted storytelling and synthetic audio/visual tools.",
        )
        moral = story_plan.get("moral_lesson", "")
        title = job.title[:95]
        if job.target_format == "youtube_short" and "#Shorts" not in title:
            title = f"{title[:87]} #Shorts"
        description = f"{story_plan.get('logline', '')}\n\nMoral: {moral}\n\nDisclosure: {disclosure}".strip()

        if platform == "youtube":
            return {
                "api": "YouTube Data API v3 (youtube.videos.insert)",
                "snippet": {
                    "title": title,
                    "description": description,
                    "tags": story_plan.get("tags", ["kids", "story"]),
                    "categoryId": "1",
                    "defaultLanguage": job.language,
                },
                "status": {
                    "privacyStatus": "private",
                    "selfDeclaredMadeForKids": made_for_kids,
                    "containsSyntheticMedia": synthetic_media_disclosed,
                },
            }
        return {
            "api": f"Meta Graph API v21.0 ({platform}_reels)",
            "caption": f"{job.title}\n\n{moral}\n\n#KidsStories #{disclosure}",
            "is_made_for_kids": made_for_kids,
            "contains_ai_generated_media": synthetic_media_disclosed,
        }

    def _upload_youtube_official(self, job: ProductionJob, payload: Dict[str, Any]) -> str:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload

        creds = Credentials(
            token=None,
            refresh_token=self.settings.youtube_refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=self.settings.youtube_client_id,
            client_secret=self.settings.youtube_client_secret,
            scopes=["https://www.googleapis.com/auth/youtube.upload"],
        )
        youtube = build("youtube", "v3", credentials=creds)
        media = MediaFileUpload(job.output_video_path, chunksize=-1, resumable=True)
        request = youtube.videos().insert(
            part="snippet,status",
            body={"snippet": payload["snippet"], "status": payload["status"]},
            media_body=media,
        )
        response = request.execute()
        return str(response["id"])

    def _upload_meta_official(
        self, platform: str, job: ProductionJob, payload: Dict[str, Any]
    ) -> str:
        raise RuntimeError(
            f"Live Meta Graph API upload for {platform} requires a publicly reachable video_url or resumable upload session configured in production."
        )
