"""Tests for event validation, UTC normalization, and Polars deduplication."""

from __future__ import annotations

from datetime import UTC, datetime

from cognistream.ingestion.validator import validate_and_normalize_event, validate_events
from cognistream.processing.transform import build_events_dataframe


def test_validate_normalizes_timezone_offset_to_utc() -> None:
    raw = {
        "event_id": "evt_tz_1",
        "event_time": "2026-12-01T15:30:00+05:30",
        "developer_id": "dev_001",
        "team_id": "TEAM_PLATFORM",
        "source": "IDE",
        "event_type": "IDE_ACTIVE",
        "duration_seconds": 300,
    }
    normalized, err = validate_and_normalize_event(raw)
    assert err is None
    assert normalized is not None
    assert normalized["event_time"] == datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
    assert normalized["team_id"] == "team_platform"
    assert normalized["source"] == "ide"
    assert normalized["event_type"] == "ide_active"


def test_validate_rejects_malformed_records_gracefully() -> None:
    bad_records = [
        {
            "developer_id": "dev_001",
            "team_id": "team_a",
            "source": "ide",
            "event_type": "ide_active",
        },
        {
            "event_id": "e2",
            "event_time": "not-a-timestamp",
            "developer_id": "dev_001",
            "team_id": "team_a",
            "source": "ide",
            "event_type": "ide_active",
        },
        {
            "event_id": "e3",
            "event_time": "2026-12-01T10:00:00Z",
            "developer_id": "dev_001",
            "team_id": "team_a",
            "source": "slack",
            "event_type": "ide_active",
        },
        {
            "event_id": "e4",
            "event_time": "2026-12-01T10:00:00Z",
            "developer_id": "dev_001",
            "team_id": "team_a",
            "source": "ide",
            "event_type": "ide_active",
            "duration_seconds": -10,
        },
    ]
    valid, report = validate_events(bad_records)
    assert valid == []
    assert report.rejected_records == 4
    assert report.rejection_reasons["missing_event_id"] == 1
    assert report.rejection_reasons["invalid_event_time"] == 1
    assert report.rejection_reasons["source_event_type_mismatch"] == 1
    assert report.rejection_reasons["negative_duration"] == 1


def test_polars_deduplication_keeps_latest_ingested_version() -> None:
    events = [
        {
            "event_id": "dup_1",
            "event_time": "2026-12-01T10:00:00+00:00",
            "ingested_at": "2026-12-01T10:05:00+00:00",
            "developer_id": "dev_001",
            "team_id": "team_platform",
            "source": "ide",
            "event_type": "ide_active",
            "session_id": "s1",
            "duration_seconds": 120.0,
            "is_interruptive": False,
            "metadata": "{}",
        },
        {
            "event_id": "dup_1",
            "event_time": "2026-12-01T10:00:00+00:00",
            "ingested_at": "2026-12-01T10:15:00+00:00",
            "developer_id": "dev_001",
            "team_id": "team_platform",
            "source": "ide",
            "event_type": "ide_active",
            "session_id": "s1",
            "duration_seconds": 300.0,
            "is_interruptive": False,
            "metadata": "{}",
        },
    ]
    df, dedup_count = build_events_dataframe(events)
    assert df.height == 1
    assert dedup_count == 1
    assert df.get_column("duration_seconds").item() == 300.0
