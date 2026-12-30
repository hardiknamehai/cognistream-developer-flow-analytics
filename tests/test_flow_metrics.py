"""Comprehensive unit tests for flow-state and interruption calculations."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from cognistream.models import FlowConfig
from cognistream.processing.flow_metrics import compute_flow_and_interruptions, summarize_metrics
from cognistream.processing.transform import build_events_dataframe
from conftest import make_event


def test_exact_90_minute_uninterrupted_session_qualifies(default_flow_config: FlowConfig) -> None:
    t0 = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
    events = [
        make_event(
            event_id="e1",
            event_time=t0,
            source="ide",
            event_type="ide_active",
            duration_seconds=90 * 60,
        )
    ]
    df, _ = build_events_dataframe(events)
    sessions, episodes = compute_flow_and_interruptions(df, config=default_flow_config)
    summary = summarize_metrics(sessions, episodes)

    assert sessions.height == 1
    assert episodes.is_empty()
    assert sessions.get_column("is_flow_block").item() == 1
    assert sessions.get_column("flow_block_count").item() == 1
    assert sessions.get_column("flow_minutes").item() == 90.0
    assert summary["flow_ratio_pct"] == 100.0


def test_session_shorter_than_90_minutes_does_not_qualify(default_flow_config: FlowConfig) -> None:
    t0 = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
    events = [
        make_event(
            event_id="e1",
            event_time=t0,
            source="ide",
            event_type="ide_active",
            duration_seconds=89 * 60,
        )
    ]
    df, _ = build_events_dataframe(events)
    sessions, _ = compute_flow_and_interruptions(df, config=default_flow_config)

    assert sessions.get_column("is_flow_block").item() == 0
    assert sessions.get_column("flow_minutes").item() == 0.0
    assert sessions.get_column("active_minutes").item() == 89.0


def test_qualifying_interruption_breaks_flow_block(default_flow_config: FlowConfig) -> None:
    t0 = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
    events = [
        make_event(
            event_id="ide_1",
            event_time=t0,
            source="ide",
            event_type="ide_active",
            duration_seconds=110 * 60,
        ),
        make_event(
            event_id="slack_1",
            event_time=t0 + timedelta(minutes=55),
            source="slack",
            event_type="slack_mention",
            is_interruptive=True,
        ),
    ]
    df, _ = build_events_dataframe(events)
    sessions, episodes = compute_flow_and_interruptions(df, config=default_flow_config)

    assert sessions.height == 1
    assert sessions.get_column("is_interrupted").item() == 1
    assert sessions.get_column("is_flow_block").item() == 0
    assert sessions.get_column("flow_minutes").item() == 0.0
    assert sessions.get_column("longest_uninterrupted_minutes").item() == 55.0
    assert episodes.get_column("occurred_during_focus").item() == 1


def test_idle_gap_exceeding_threshold_splits_sessions(default_flow_config: FlowConfig) -> None:
    t0 = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
    events = [
        make_event(
            event_id="ide_1",
            event_time=t0,
            source="ide",
            event_type="ide_active",
            duration_seconds=50 * 60,
        ),
        # 6-minute gap (> 5-minute threshold)
        make_event(
            event_id="ide_2",
            event_time=t0 + timedelta(minutes=56),
            source="ide",
            event_type="ide_active",
            duration_seconds=50 * 60,
        ),
    ]
    df, _ = build_events_dataframe(events)
    sessions, _ = compute_flow_and_interruptions(df, config=default_flow_config)

    assert sessions.height == 2
    assert sessions.get_column("is_flow_block").sum() == 0
    assert sessions.get_column("active_minutes").sum() == 100.0


def test_idle_gap_at_exact_boundary_stays_merged(default_flow_config: FlowConfig) -> None:
    t0 = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
    events = [
        make_event(
            event_id="ide_1",
            event_time=t0,
            source="ide",
            event_type="ide_active",
            duration_seconds=45 * 60,
        ),
        # Exactly 5-minute gap stays merged; active time = 90m (not 95m wall span).
        make_event(
            event_id="ide_2",
            event_time=t0 + timedelta(minutes=50),
            source="ide",
            event_type="ide_active",
            duration_seconds=45 * 60,
        ),
    ]
    df, _ = build_events_dataframe(events)
    sessions, _ = compute_flow_and_interruptions(df, config=default_flow_config)

    assert sessions.height == 1
    assert sessions.get_column("active_minutes").item() == 90.0
    assert sessions.get_column("wall_span_minutes").item() == 95.0
    assert sessions.get_column("is_flow_block").item() == 1


def test_overlapping_ide_intervals_do_not_double_count(default_flow_config: FlowConfig) -> None:
    t0 = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
    events = [
        make_event(
            event_id="ide_1",
            event_time=t0,
            source="ide",
            event_type="ide_active",
            duration_seconds=60 * 60,
        ),
        make_event(
            event_id="ide_2",
            event_time=t0 + timedelta(minutes=30),
            source="ide",
            event_type="ide_active",
            duration_seconds=60 * 60,
        ),
    ]
    df, _ = build_events_dataframe(events)
    sessions, _ = compute_flow_and_interruptions(df, config=default_flow_config)
    # Union of [0,60] and [30,90] is exactly 90 active minutes, not 120.
    assert sessions.get_column("active_minutes").item() == 90.0


def test_notification_burst_grouped_into_single_episode(default_flow_config: FlowConfig) -> None:
    t0 = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
    events = [
        make_event(
            event_id="s1",
            event_time=t0,
            source="slack",
            event_type="slack_dm",
            is_interruptive=True,
        ),
        make_event(
            event_id="s2",
            event_time=t0 + timedelta(minutes=1),
            source="slack",
            event_type="slack_dm",
            is_interruptive=True,
        ),
        make_event(
            event_id="s3",
            event_time=t0 + timedelta(minutes=3),
            source="slack",
            event_type="slack_mention",
            is_interruptive=True,
        ),
        # Return to IDE 6 minutes after final alert in burst
        make_event(
            event_id="ide_return",
            event_time=t0 + timedelta(minutes=9),
            source="ide",
            event_type="ide_active",
            duration_seconds=600,
        ),
    ]
    df, _ = build_events_dataframe(events)
    _, episodes = compute_flow_and_interruptions(df, config=default_flow_config)

    assert episodes.height == 1
    assert episodes.get_column("alert_count").item() == 3
    assert episodes.get_column("recovery_minutes").item() == 6.0
    assert episodes.get_column("has_observed_recovery").item() == 1


def test_no_observed_return_leaves_recovery_null(default_flow_config: FlowConfig) -> None:
    t0 = datetime(2026, 12, 1, 17, 0, tzinfo=UTC)
    events = [
        make_event(
            event_id="late_alert",
            event_time=t0,
            source="cicd",
            event_type="cicd_build_failed",
            is_interruptive=True,
        )
    ]
    df, _ = build_events_dataframe(events)
    sessions, episodes = compute_flow_and_interruptions(df, config=default_flow_config)
    summary = summarize_metrics(sessions, episodes)

    assert episodes.height == 1
    assert episodes.get_column("recovery_minutes").item() is None
    assert episodes.get_column("has_observed_recovery").item() == 0
    assert summary["avg_recovery_minutes"] is None
    assert summary["unobserved_recovery_count"] == 1


def test_duplicate_events_do_not_inflate_metrics(default_flow_config: FlowConfig) -> None:
    t0 = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
    ev = make_event(
        event_id="same_id",
        event_time=t0,
        source="ide",
        event_type="ide_active",
        duration_seconds=50 * 60,
    )
    df, dedup_count = build_events_dataframe([ev, ev])
    sessions, _ = compute_flow_and_interruptions(df, config=default_flow_config)

    assert dedup_count == 1
    assert sessions.get_column("active_minutes").item() == 50.0


def test_empty_dataset_handles_zero_denominators(default_flow_config: FlowConfig) -> None:
    df, dedup_count = build_events_dataframe([])
    sessions, episodes = compute_flow_and_interruptions(df, config=default_flow_config)
    summary = summarize_metrics(sessions, episodes)

    assert dedup_count == 0
    assert sessions.is_empty()
    assert episodes.is_empty()
    assert summary["flow_ratio_pct"] == 0.0
    assert summary["interruptions_per_focus_hour"] == 0.0
    assert summary["avg_recovery_minutes"] is None
