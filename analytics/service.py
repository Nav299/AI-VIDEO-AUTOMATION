"""Aggregates job metrics, cost ledger, daily publishing quotas, and license compliance."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.config import Settings
from backend.db_models import (
    AnalyticsEvent,
    AssetProvenance,
    ProductionJob,
    PublishRecord,
)


class AnalyticsService:
    """Computes operational summaries from SQLAlchemy persistence."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def get_summary(self, db: Session) -> Dict[str, Any]:
        total_jobs = db.query(func.count(ProductionJob.id)).scalar() or 0

        by_state = {
            state: count
            for state, count in db.query(
                ProductionJob.state, func.count(ProductionJob.id)
            )
            .group_by(ProductionJob.state)
            .all()
        }
        by_language = {
            lang: count
            for lang, count in db.query(
                ProductionJob.language, func.count(ProductionJob.id)
            )
            .group_by(ProductionJob.language)
            .all()
        }
        by_format = {
            fmt: count
            for fmt, count in db.query(
                ProductionJob.target_format, func.count(ProductionJob.id)
            )
            .group_by(ProductionJob.target_format)
            .all()
        }

        total_cost = db.query(func.coalesce(func.sum(AnalyticsEvent.cost_usd), 0.0)).scalar() or 0.0
        avg_duration = (
            db.query(func.coalesce(func.avg(AnalyticsEvent.duration_seconds), 0.0))
            .filter(AnalyticsEvent.event_type == "production_completed")
            .scalar()
            or 0.0
        )

        since = datetime.now(timezone.utc) - timedelta(hours=24)
        published_24h = (
            db.query(func.count(PublishRecord.id))
            .filter(PublishRecord.status == "published", PublishRecord.created_at >= since)
            .scalar()
            or 0
        )
        dry_runs_total = (
            db.query(func.count(PublishRecord.id))
            .filter(PublishRecord.status == "dry_run_validated")
            .scalar()
            or 0
        )

        total_assets = db.query(func.count(AssetProvenance.id)).scalar() or 0
        non_commercial_assets = (
            db.query(func.count(AssetProvenance.id))
            .filter(AssetProvenance.commercial_use_allowed.is_(False))
            .scalar()
            or 0
        )

        return {
            "total_jobs": total_jobs,
            "jobs_by_state": by_state,
            "jobs_by_language": by_language,
            "jobs_by_format": by_format,
            "total_api_cost_usd": round(float(total_cost), 4),
            "avg_production_seconds": round(float(avg_duration), 2),
            "publishing": {
                "auto_publish_enabled": self.settings.auto_publish_enabled,
                "daily_limit": self.settings.daily_publish_limit,
                "published_last_24h": published_24h,
                "remaining_daily_quota": max(0, self.settings.daily_publish_limit - published_24h),
                "dry_run_validations_total": dry_runs_total,
            },
            "provenance": {
                "total_tracked_assets": total_assets,
                "non_commercial_assets": non_commercial_assets,
                "all_clear_for_commercial": non_commercial_assets == 0,
            },
        }
