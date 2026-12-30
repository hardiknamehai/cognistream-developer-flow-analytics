"""Polars data cleaning, deduplication, and enrichment for developer events."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import polars as pl

EVENTS_SCHEMA: dict[str, pl.DataType] = {
    "event_id": pl.Utf8,
    "event_time": pl.Datetime("ms", time_zone="UTC"),
    "ingested_at": pl.Datetime("ms", time_zone="UTC"),
    "developer_id": pl.Utf8,
    "team_id": pl.Utf8,
    "source": pl.Utf8,
    "event_type": pl.Utf8,
    "session_id": pl.Utf8,
    "duration_seconds": pl.Float64,
    "is_interruptive": pl.Boolean,
    "metadata": pl.Utf8,
}


def empty_events_frame() -> pl.DataFrame:
    """Return an empty Polars DataFrame matching the canonical event schema."""
    return pl.DataFrame(schema=EVENTS_SCHEMA).with_columns(
        pl.col("event_time").dt.date().alias("event_date"),
        pl.col("event_time").dt.hour().cast(pl.UInt8).alias("event_hour"),
        (pl.col("duration_seconds") / 60.0).alias("duration_minutes"),
    )


def _to_utc_ms(value: Any) -> datetime:
    if isinstance(value, datetime):
        dt = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
        return dt.astimezone(UTC)
    if isinstance(value, str):
        normalized = value.strip()
        if normalized.endswith("Z"):
            normalized = normalized[:-1] + "+00:00"
        dt = datetime.fromisoformat(normalized)
        dt = dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)
        return dt.astimezone(UTC)
    raise ValueError(f"Unsupported timestamp value: {value!r}")


def build_events_dataframe(events: list[dict[str, Any]]) -> tuple[pl.DataFrame, int]:
    """Convert validated event dicts into a deduplicated, normalized Polars DataFrame.

    Returns ``(dataframe, deduplicated_count)`` where ``deduplicated_count`` is the
    number of duplicate ``event_id`` rows removed (keeping the latest ``ingested_at``).
    """
    if not events:
        return empty_events_frame(), 0

    rows = [
        {
            "event_id": str(ev["event_id"]).strip(),
            "event_time": _to_utc_ms(ev["event_time"]),
            "ingested_at": _to_utc_ms(ev["ingested_at"]),
            "developer_id": str(ev["developer_id"]).strip(),
            "team_id": str(ev["team_id"]).strip().lower(),
            "source": str(ev["source"]).strip().lower(),
            "event_type": str(ev["event_type"]).strip().lower(),
            "session_id": str(ev.get("session_id") or "").strip(),
            "duration_seconds": float(ev.get("duration_seconds") or 0.0),
            "is_interruptive": bool(ev.get("is_interruptive", False)),
            "metadata": str(ev.get("metadata") or "{}"),
        }
        for ev in events
    ]

    raw_df = pl.DataFrame(rows, schema=EVENTS_SCHEMA)
    before_count = raw_df.height

    cleaned_df = (
        raw_df.with_columns(
            pl.col("event_id").str.strip_chars(),
            pl.col("developer_id").str.strip_chars(),
            pl.col("team_id").str.strip_chars().str.to_lowercase(),
            pl.col("source").str.strip_chars().str.to_lowercase(),
            pl.col("event_type").str.strip_chars().str.to_lowercase(),
            pl.col("duration_seconds").clip(lower_bound=0.0),
        )
        # Keep the newest ingestion version when the same event_id arrives twice.
        .sort(["event_id", "ingested_at"], descending=[False, True])
        .unique(subset=["event_id"], keep="first")
        .sort(["developer_id", "event_time", "event_id"])
        .with_columns(
            pl.col("event_time").dt.date().alias("event_date"),
            pl.col("event_time").dt.hour().cast(pl.UInt8).alias("event_hour"),
            (pl.col("duration_seconds") / 60.0).alias("duration_minutes"),
        )
    )

    deduplicated_count = before_count - cleaned_df.height
    return cleaned_df, deduplicated_count
