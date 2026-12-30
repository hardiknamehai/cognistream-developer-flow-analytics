"""Validation and UTC normalization for raw incoming developer events."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from cognistream.models import (
    ALLOWED_EVENT_TYPES,
    ALLOWED_SOURCES,
    INTERRUPTIVE_EVENT_TYPES,
    SOURCE_EVENT_TYPES,
)

logger = logging.getLogger(__name__)

REQUIRED_FIELDS: tuple[str, ...] = (
    "event_id",
    "event_time",
    "developer_id",
    "team_id",
    "source",
    "event_type",
)


@dataclass
class ValidationReport:
    """Summary of a validation pass over raw incoming records."""

    total_records: int = 0
    valid_records: int = 0
    rejected_records: int = 0
    rejection_reasons: dict[str, int] = field(default_factory=dict)

    def record_rejection(self, reason: str) -> None:
        self.rejected_records += 1
        self.rejection_reasons[reason] = self.rejection_reasons.get(reason, 0) + 1


def parse_utc_timestamp(value: Any) -> datetime:
    """Parse an ISO-8601 string or datetime into a timezone-aware UTC datetime."""
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str) and value.strip():
        normalized = value.strip()
        if normalized.endswith("Z"):
            normalized = normalized[:-1] + "+00:00"
        parsed = datetime.fromisoformat(normalized)
    else:
        raise ValueError("missing or non-string timestamp")

    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def validate_and_normalize_event(
    raw: dict[str, Any],
    *,
    default_ingested_at: datetime | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    """Validate one raw event dictionary and return ``(normalized_event, error_reason)``."""
    if not isinstance(raw, dict):
        return None, "record_not_dict"

    for field_name in REQUIRED_FIELDS:
        val = raw.get(field_name)
        if val is None or (isinstance(val, str) and not val.strip()):
            return None, f"missing_{field_name}"

    source = str(raw["source"]).strip().lower()
    if source not in ALLOWED_SOURCES:
        return None, "invalid_source"

    event_type = str(raw["event_type"]).strip().lower()
    if event_type not in ALLOWED_EVENT_TYPES:
        return None, "invalid_event_type"

    if event_type not in SOURCE_EVENT_TYPES[source]:
        return None, "source_event_type_mismatch"

    try:
        event_time = parse_utc_timestamp(raw["event_time"])
    except (ValueError, TypeError):
        return None, "invalid_event_time"

    try:
        if raw.get("ingested_at") is not None:
            ingested_at = parse_utc_timestamp(raw["ingested_at"])
        else:
            ingested_at = (default_ingested_at or datetime.now(UTC)).astimezone(UTC)
    except (ValueError, TypeError):
        return None, "invalid_ingested_at"

    raw_duration = raw.get("duration_seconds", 0.0)
    try:
        duration_seconds = float(0.0 if raw_duration is None else raw_duration)
    except (ValueError, TypeError):
        return None, "invalid_duration"
    if duration_seconds < 0:
        return None, "negative_duration"

    raw_metadata = raw.get("metadata", {})
    if isinstance(raw_metadata, str):
        try:
            metadata_json = json.dumps(json.loads(raw_metadata), sort_keys=True)
        except json.JSONDecodeError:
            return None, "invalid_metadata_json"
    elif isinstance(raw_metadata, dict):
        metadata_json = json.dumps(raw_metadata, sort_keys=True)
    else:
        return None, "invalid_metadata_type"

    raw_interruptive = raw.get("is_interruptive")
    if isinstance(raw_interruptive, bool):
        is_interruptive = raw_interruptive
    else:
        is_interruptive = event_type in INTERRUPTIVE_EVENT_TYPES

    normalized = {
        "event_id": str(raw["event_id"]).strip(),
        "event_time": event_time,
        "ingested_at": ingested_at,
        "developer_id": str(raw["developer_id"]).strip(),
        "team_id": str(raw["team_id"]).strip().lower(),
        "source": source,
        "event_type": event_type,
        "session_id": str(raw.get("session_id") or "").strip(),
        "duration_seconds": round(duration_seconds, 2),
        "is_interruptive": bool(is_interruptive),
        "metadata": metadata_json,
    }
    return normalized, None


def validate_events(
    raw_events: list[dict[str, Any]],
    *,
    default_ingested_at: datetime | None = None,
) -> tuple[list[dict[str, Any]], ValidationReport]:
    """Validate a batch of events, skipping malformed rows and recording stats."""
    report = ValidationReport(total_records=len(raw_events))
    valid_events: list[dict[str, Any]] = []
    stamp = (default_ingested_at or datetime.now(UTC)).astimezone(UTC)

    for idx, raw in enumerate(raw_events):
        normalized, error = validate_and_normalize_event(raw, default_ingested_at=stamp)
        if error is not None or normalized is None:
            reason = error or "unknown_error"
            report.record_rejection(reason)
            logger.warning("Rejected event at index %d: reason=%s", idx, reason)
            continue
        valid_events.append(normalized)
        report.valid_records += 1

    logger.info(
        "Validation finished: total=%d valid=%d rejected=%d",
        report.total_records,
        report.valid_records,
        report.rejected_records,
    )
    return valid_events, report
