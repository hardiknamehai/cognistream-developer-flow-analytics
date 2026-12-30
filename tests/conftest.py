"""Shared pytest fixtures for CogniStream tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from cognistream.models import FlowConfig


@pytest.fixture
def default_flow_config() -> FlowConfig:
    return FlowConfig(
        idle_gap_minutes=5.0,
        min_flow_block_minutes=90.0,
        burst_window_minutes=5.0,
        recovery_max_lookahead_minutes=120.0,
    )


def make_event(
    *,
    event_id: str,
    event_time: datetime,
    source: str,
    event_type: str,
    developer_id: str = "dev_001",
    team_id: str = "team_platform",
    duration_seconds: float = 0.0,
    is_interruptive: bool = False,
    ingested_at: datetime | None = None,
    session_id: str = "",
    metadata: str = "{}",
) -> dict[str, Any]:
    utc_time = event_time.astimezone(UTC) if event_time.tzinfo else event_time.replace(tzinfo=UTC)
    stamp = ingested_at or (utc_time + timedelta(minutes=1))
    return {
        "event_id": event_id,
        "event_time": utc_time,
        "ingested_at": stamp,
        "developer_id": developer_id,
        "team_id": team_id,
        "source": source,
        "event_type": event_type,
        "session_id": session_id,
        "duration_seconds": duration_seconds,
        "is_interruptive": is_interruptive,
        "metadata": metadata,
    }
