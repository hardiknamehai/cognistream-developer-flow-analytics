"""Canonical domain models, constants, and analytics configuration."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class EventSource(StrEnum):
    """Supported developer activity telemetry sources."""

    IDE = "ide"
    GITHUB = "github"
    SLACK = "slack"
    JIRA = "jira"
    CICD = "cicd"


class EventType(StrEnum):
    """Canonical normalized event types across sources."""

    IDE_ACTIVE = "ide_active"
    IDE_IDLE = "ide_idle"
    GITHUB_COMMIT = "github_commit"
    GITHUB_PR_OPENED = "github_pr_opened"
    GITHUB_PR_REVIEW_REQUESTED = "github_pr_review_requested"
    SLACK_MENTION = "slack_mention"
    SLACK_DM = "slack_dm"
    SLACK_CHANNEL_MESSAGE = "slack_channel_message"
    JIRA_ISSUE_UPDATED = "jira_issue_updated"
    JIRA_TICKET_ASSIGNED = "jira_ticket_assigned"
    CICD_BUILD_FAILED = "cicd_build_failed"
    CICD_DEPLOY_ALERT = "cicd_deploy_alert"
    CICD_BUILD_PASSED = "cicd_build_passed"


ALLOWED_SOURCES: frozenset[str] = frozenset(item.value for item in EventSource)
ALLOWED_EVENT_TYPES: frozenset[str] = frozenset(item.value for item in EventType)

SOURCE_EVENT_TYPES: dict[str, frozenset[str]] = {
    EventSource.IDE.value: frozenset({EventType.IDE_ACTIVE.value, EventType.IDE_IDLE.value}),
    EventSource.GITHUB.value: frozenset(
        {
            EventType.GITHUB_COMMIT.value,
            EventType.GITHUB_PR_OPENED.value,
            EventType.GITHUB_PR_REVIEW_REQUESTED.value,
        }
    ),
    EventSource.SLACK.value: frozenset(
        {
            EventType.SLACK_MENTION.value,
            EventType.SLACK_DM.value,
            EventType.SLACK_CHANNEL_MESSAGE.value,
        }
    ),
    EventSource.JIRA.value: frozenset(
        {
            EventType.JIRA_ISSUE_UPDATED.value,
            EventType.JIRA_TICKET_ASSIGNED.value,
        }
    ),
    EventSource.CICD.value: frozenset(
        {
            EventType.CICD_BUILD_FAILED.value,
            EventType.CICD_DEPLOY_ALERT.value,
            EventType.CICD_BUILD_PASSED.value,
        }
    ),
}

# Default qualifying interruption types: active alerts/messages likely to break coding focus.
INTERRUPTIVE_EVENT_TYPES: frozenset[str] = frozenset(
    {
        EventType.SLACK_MENTION.value,
        EventType.SLACK_DM.value,
        EventType.CICD_BUILD_FAILED.value,
        EventType.CICD_DEPLOY_ALERT.value,
        EventType.GITHUB_PR_REVIEW_REQUESTED.value,
        EventType.JIRA_TICKET_ASSIGNED.value,
    }
)


class DeveloperEvent(BaseModel):
    """Canonical validated developer activity event."""

    model_config = ConfigDict(extra="ignore")

    event_id: str = Field(..., min_length=1)
    event_time: datetime
    ingested_at: datetime
    developer_id: str = Field(..., min_length=1)
    team_id: str = Field(..., min_length=1)
    source: str
    event_type: str
    session_id: str = ""
    duration_seconds: float = Field(default=0.0, ge=0.0)
    is_interruptive: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


@dataclass(frozen=True)
class FlowConfig:
    """Configurable thresholds driving flow-state and interruption calculations."""

    idle_gap_minutes: float = 5.0
    min_flow_block_minutes: float = 90.0
    burst_window_minutes: float = 5.0
    recovery_max_lookahead_minutes: float = 120.0

    def __post_init__(self) -> None:
        if self.idle_gap_minutes <= 0:
            raise ValueError("idle_gap_minutes must be > 0")
        if self.min_flow_block_minutes <= 0:
            raise ValueError("min_flow_block_minutes must be > 0")
        if self.burst_window_minutes < 0:
            raise ValueError("burst_window_minutes must be >= 0")
        if self.recovery_max_lookahead_minutes <= 0:
            raise ValueError("recovery_max_lookahead_minutes must be > 0")
