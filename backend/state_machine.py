"""Production job state machine with explicit transition validation and audit trail."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, Set

from backend.db_models import ProductionJob


class JobState(str, Enum):
    CREATED = "CREATED"
    TOPIC_SELECTED = "TOPIC_SELECTED"
    STORY_GENERATED = "STORY_GENERATED"
    SAFETY_PASSED = "SAFETY_PASSED"
    SAFETY_REJECTED = "SAFETY_REJECTED"
    ASSETS_GENERATING = "ASSETS_GENERATING"
    RENDERING = "RENDERING"
    READY_FOR_REVIEW = "READY_FOR_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    PUBLISHING = "PUBLISHING"
    PUBLISHED = "PUBLISHED"
    FAILED = "FAILED"
    ARCHIVED = "ARCHIVED"


ALLOWED_TRANSITIONS: Dict[JobState, Set[JobState]] = {
    JobState.CREATED: {JobState.TOPIC_SELECTED, JobState.STORY_GENERATED, JobState.FAILED},
    JobState.TOPIC_SELECTED: {JobState.STORY_GENERATED, JobState.FAILED},
    JobState.STORY_GENERATED: {JobState.SAFETY_PASSED, JobState.SAFETY_REJECTED, JobState.FAILED},
    JobState.SAFETY_PASSED: {JobState.ASSETS_GENERATING, JobState.FAILED},
    JobState.SAFETY_REJECTED: {JobState.ARCHIVED},
    JobState.ASSETS_GENERATING: {JobState.RENDERING, JobState.FAILED},
    JobState.RENDERING: {JobState.READY_FOR_REVIEW, JobState.FAILED},
    JobState.READY_FOR_REVIEW: {JobState.APPROVED, JobState.REJECTED, JobState.FAILED},
    JobState.APPROVED: {JobState.PUBLISHING, JobState.ARCHIVED},
    JobState.REJECTED: {JobState.ARCHIVED},
    JobState.PUBLISHING: {JobState.PUBLISHED, JobState.APPROVED, JobState.FAILED},
    JobState.PUBLISHED: {JobState.ARCHIVED},
    JobState.FAILED: {JobState.CREATED, JobState.ARCHIVED},
    JobState.ARCHIVED: set(),
}


class InvalidStateTransitionError(ValueError):
    """Raised when an invalid job state transition is requested."""


class JobStateMachine:
    """Enforces valid transitions and appends structured state audit history."""

    @staticmethod
    def transition(job: ProductionJob, next_state: JobState, note: str = "") -> None:
        current = JobState(job.state or JobState.CREATED.value)
        if next_state not in ALLOWED_TRANSITIONS[current]:
            raise InvalidStateTransitionError(
                f"Transition {current.value} -> {next_state.value} is not allowed."
            )
        history = json.loads(job.state_history_json or "[]")
        history.append(
            {
                "from": current.value,
                "to": next_state.value,
                "note": note,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
        job.state = next_state.value
        job.state_history_json = json.dumps(history)
        job.updated_at = datetime.now(timezone.utc)
