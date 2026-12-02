"""Publishing safety gates: human approval, daily limits, duplicate guard, Made-for-Kids & AI disclosures."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import List

from sqlalchemy.orm import Session

from backend.config import Settings
from backend.db_models import AssetProvenance, ProductionJob, PublishRecord


@dataclass
class GateCheckResult:
    allowed: bool
    block_code: str | None
    reasons: List[str]


class PublishingComplianceGuard:
    """Enforces approval, auto-publish kill switch, daily limit, duplicate upload, and provenance checks."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def check_gates(
        self,
        db: Session,
        job: ProductionJob,
        platform: str,
        execute_live_api: bool,
        made_for_kids: bool,
        synthetic_media_disclosed: bool,
    ) -> GateCheckResult:
        reasons: List[str] = []

        if not job.output_video_path or not job.content_hash:
            return GateCheckResult(
                allowed=False,
                block_code="blocked_missing_artifact",
                reasons=["Job has no rendered output video or content_hash yet."],
            )

        # 1. Human approval gate
        if self.settings.require_human_approval and job.approval_status != "approved":
            return GateCheckResult(
                allowed=False,
                block_code="blocked_approval",
                reasons=["Human approval is required before publishing (job.approval_status != 'approved')."],
            )

        # 2. Global automatic public publishing kill switch
        if execute_live_api and not self.settings.auto_publish_enabled:
            return GateCheckResult(
                allowed=False,
                block_code="blocked_auto_publish_disabled",
                reasons=[
                    "Public live publishing is disabled by default (NEXUS_AUTO_PUBLISH_ENABLED=false). "
                    "Use dry-run validation or explicitly enable live publishing."
                ],
            )

        # 3. Made-for-Kids & AI synthetic media disclosures
        if not made_for_kids:
            reasons.append("Children's story jobs require made_for_kids=true for COPPA compliance.")
            return GateCheckResult(allowed=False, block_code="blocked_coppa_kids_flag", reasons=reasons)

        if not synthetic_media_disclosed:
            reasons.append("AI / synthetic media disclosure must be enabled.")
            return GateCheckResult(allowed=False, block_code="blocked_ai_disclosure", reasons=reasons)

        # 4. Asset provenance commercial license verification
        non_commercial = (
            db.query(AssetProvenance)
            .filter(
                AssetProvenance.job_id == job.id,
                AssetProvenance.commercial_use_allowed.is_(False),
            )
            .count()
        )
        if non_commercial > 0:
            return GateCheckResult(
                allowed=False,
                block_code="blocked_non_commercial_asset",
                reasons=[f"{non_commercial} asset(s) lack commercial-use clearance."],
            )

        # 5. Duplicate upload prevention (same content_hash + platform already published)
        dup_exists = (
            db.query(PublishRecord)
            .filter(
                PublishRecord.platform == platform,
                PublishRecord.content_hash == job.content_hash,
                PublishRecord.status.in_(["published", "dry_run_validated"]),
            )
            .first()
        )
        if dup_exists is not None:
            return GateCheckResult(
                allowed=False,
                block_code="blocked_duplicate",
                reasons=[
                    f"Duplicate upload prevented: content_hash {job.content_hash[:12]}... already recorded for {platform}."
                ],
            )

        # 6. Daily publishing limit across active/published records in past 24h
        since = datetime.now(timezone.utc) - timedelta(hours=24)
        today_count = (
            db.query(PublishRecord)
            .filter(
                PublishRecord.status == "published",
                PublishRecord.created_at >= since,
            )
            .count()
        )
        if execute_live_api and today_count >= self.settings.daily_publish_limit:
            return GateCheckResult(
                allowed=False,
                block_code="blocked_daily_limit",
                reasons=[
                    f"Daily publish limit reached ({today_count}/{self.settings.daily_publish_limit} in last 24h)."
                ],
            )

        return GateCheckResult(allowed=True, block_code=None, reasons=["All publishing gates passed."])
