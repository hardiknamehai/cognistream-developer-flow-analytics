"""Pydantic response schemas for CogniStream API endpoints."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    clickhouse_connected: bool
    database: str
    timestamp: datetime


class AppliedFilters(BaseModel):
    start_date: date | None = None
    end_date: date | None = None
    team_id: str | None = None
    developer_id: str | None = None
    source: str | None = None


class ThresholdConfig(BaseModel):
    idle_gap_minutes: float
    min_flow_block_minutes: float
    burst_window_minutes: float
    recovery_max_lookahead_minutes: float


class OverviewResponse(BaseModel):
    filters: AppliedFilters
    thresholds: ThresholdConfig
    total_focus_hours: float
    total_active_minutes: float
    flow_minutes: float
    qualifying_flow_blocks: int
    total_sessions: int
    interrupted_sessions: int
    uninterrupted_sessions: int
    flow_ratio_pct: float
    interruption_episodes: int
    raw_alert_count: int
    interruptions_per_focus_hour: float
    avg_recovery_minutes: float | None = None
    median_recovery_minutes: float | None = None
    observed_recovery_count: int
    unobserved_recovery_count: int
    synthetic_data_notice: str = (
        "All metrics reflect deterministic synthetic data and do not represent real employees."
    )


class FlowSessionItem(BaseModel):
    session_id: str
    developer_id: str
    team_id: str
    session_date: date
    session_start: datetime
    session_end: datetime
    active_minutes: float
    wall_span_minutes: float
    event_count: int
    interruption_count: int
    is_interrupted: bool
    is_flow_block: bool
    flow_block_count: int
    flow_minutes: float
    longest_uninterrupted_minutes: float
    segment_count: int


class FlowSessionsResponse(BaseModel):
    filters: AppliedFilters
    page: int
    page_size: int
    total: int
    items: list[FlowSessionItem]


class InterruptionEpisodeItem(BaseModel):
    episode_id: str
    developer_id: str
    team_id: str
    episode_date: date
    episode_hour: int
    primary_source: str
    primary_event_type: str
    episode_start: datetime
    episode_end: datetime
    alert_count: int
    interrupted_session_id: str
    occurred_during_focus: bool
    next_ide_event_time: datetime | None = None
    recovery_minutes: float | None = None
    has_observed_recovery: bool


class SourceBreakdownItem(BaseModel):
    source: str
    episode_count: int
    raw_alert_count: int
    during_focus_count: int
    avg_recovery_minutes: float | None = None
    median_recovery_minutes: float | None = None


class InterruptionsResponse(BaseModel):
    filters: AppliedFilters
    page: int
    page_size: int
    total: int
    by_source: list[SourceBreakdownItem]
    items: list[InterruptionEpisodeItem]


class DailyTrendItem(BaseModel):
    day: date
    focus_hours: float
    flow_hours: float
    flow_ratio_pct: float
    total_sessions: int
    uninterrupted_sessions: int
    interrupted_sessions: int
    qualifying_flow_blocks: int
    interruption_episodes: int
    slack_episodes: int
    cicd_episodes: int
    other_episodes: int


class DurationBucketItem(BaseModel):
    bucket: str
    session_count: int
    flow_block_count: int


class HourlyInterruptionItem(BaseModel):
    hour: int = Field(..., ge=0, le=23)
    label: str
    total_episodes: int
    slack_episodes: int
    cicd_episodes: int
    other_episodes: int


class TrendsResponse(BaseModel):
    filters: AppliedFilters
    daily: list[DailyTrendItem]
    duration_distribution: list[DurationBucketItem]
    hourly_interruptions: list[HourlyInterruptionItem]


class TeamMetricsItem(BaseModel):
    team_id: str
    developer_count: int
    total_focus_hours: float
    flow_minutes: float
    qualifying_flow_blocks: int
    total_sessions: int
    interrupted_sessions: int
    uninterrupted_sessions: int
    flow_ratio_pct: float
    interruption_episodes: int
    interruptions_per_focus_hour: float
    avg_recovery_minutes: float | None = None


class TeamsResponse(BaseModel):
    filters: AppliedFilters
    teams: list[TeamMetricsItem]


class DeveloperOption(BaseModel):
    developer_id: str
    team_id: str
    total_focus_hours: float
    total_sessions: int
    qualifying_flow_blocks: int
    interruption_episodes: int


class DevelopersResponse(BaseModel):
    developers: list[DeveloperOption]


class TimelineEventItem(BaseModel):
    event_id: str
    event_time: datetime
    source: str
    event_type: str
    duration_seconds: float
    is_interruptive: bool
    metadata: str


class DeveloperTimelineResponse(BaseModel):
    developer_id: str
    team_id: str | None = None
    filters: AppliedFilters
    sessions: list[FlowSessionItem]
    episodes: list[InterruptionEpisodeItem]
    events: list[TimelineEventItem]
