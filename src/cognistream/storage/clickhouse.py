"""Parameterized ClickHouse client helpers and idempotent batch loaders."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import clickhouse_connect
import polars as pl
from clickhouse_connect.driver.client import Client

from cognistream.config import Settings

logger = logging.getLogger(__name__)

RAW_EVENTS_COLUMNS: list[str] = [
    "event_id",
    "event_time",
    "ingested_at",
    "developer_id",
    "team_id",
    "source",
    "event_type",
    "session_id",
    "duration_seconds",
    "is_interruptive",
    "metadata",
]

FLOW_SESSIONS_COLUMNS: list[str] = [
    "session_id",
    "developer_id",
    "team_id",
    "session_date",
    "session_start",
    "session_end",
    "active_seconds",
    "active_minutes",
    "wall_span_minutes",
    "event_count",
    "interruption_count",
    "is_interrupted",
    "is_flow_block",
    "flow_block_count",
    "flow_minutes",
    "longest_uninterrupted_minutes",
    "segment_count",
    "idle_gap_threshold_min",
    "flow_min_block_min",
    "computed_at",
]

INTERRUPTION_EPISODES_COLUMNS: list[str] = [
    "episode_id",
    "developer_id",
    "team_id",
    "episode_date",
    "episode_hour",
    "primary_source",
    "primary_event_type",
    "episode_start",
    "episode_end",
    "alert_count",
    "interrupted_session_id",
    "occurred_during_focus",
    "next_ide_event_time",
    "recovery_seconds",
    "recovery_minutes",
    "has_observed_recovery",
    "burst_window_min",
    "computed_at",
]

PIPELINE_RUNS_COLUMNS: list[str] = [
    "run_id",
    "dag_id",
    "status",
    "started_at",
    "finished_at",
    "extracted_count",
    "valid_count",
    "rejected_count",
    "deduplicated_count",
    "flow_sessions_count",
    "episodes_count",
    "notes",
]


def create_clickhouse_client(settings: Settings, *, database: str | None = None) -> Client:
    """Create a ClickHouse HTTP client using centralized settings."""
    return clickhouse_connect.get_client(
        host=settings.clickhouse_host,
        port=settings.clickhouse_port,
        username=settings.clickhouse_user,
        password=settings.clickhouse_password,
        database=database if database is not None else settings.clickhouse_database,
        connect_timeout=settings.clickhouse_connect_timeout,
        send_receive_timeout=settings.clickhouse_send_receive_timeout,
    )


def check_clickhouse_health(client: Client) -> bool:
    """Verify ClickHouse connectivity with a lightweight ping query."""
    try:
        result = client.query("SELECT 1")
        return bool(result.result_rows and result.result_rows[0][0] == 1)
    except Exception as exc:
        logger.warning("ClickHouse health check failed: %s", exc)
        return False


def ensure_schema(settings: Settings, schema_path: Path | None = None) -> None:
    """Execute DDL statements from the schema initialization script idempotently."""
    sql_file = schema_path or (
        Path(__file__).resolve().parents[3] / "clickhouse" / "init" / "01_init_schema.sql"
    )
    if not sql_file.exists():
        raise FileNotFoundError(f"ClickHouse schema file not found: {sql_file}")

    sql_text = sql_file.read_text(encoding="utf-8")
    # Remove single-line SQL comments before splitting on semicolons.
    lines = [line for line in sql_text.splitlines() if not line.strip().startswith("--")]
    cleaned = "\n".join(lines)
    statements = [stmt.strip() for stmt in cleaned.split(";") if stmt.strip()]

    client = create_clickhouse_client(settings, database="default")
    try:
        for statement in statements:
            client.command(statement)
    finally:
        client.close()


def _dataframe_to_rows(df: pl.DataFrame, columns: list[str]) -> list[list[Any]]:
    return [list(row) for row in df.select(columns).iter_rows()]


def insert_raw_events(client: Client, events_df: pl.DataFrame, database: str) -> int:
    """Insert normalized events into ``raw_developer_events`` (ReplacingMergeTree)."""
    if events_df.is_empty():
        return 0
    prepared = events_df.with_columns(pl.col("is_interruptive").cast(pl.UInt8))
    rows = _dataframe_to_rows(prepared, RAW_EVENTS_COLUMNS)
    client.insert(
        table="raw_developer_events",
        data=rows,
        column_names=RAW_EVENTS_COLUMNS,
        database=database,
    )
    return len(rows)


def insert_flow_sessions(client: Client, sessions_df: pl.DataFrame, database: str) -> int:
    """Insert computed focus sessions into ``flow_sessions`` (ReplacingMergeTree)."""
    if sessions_df.is_empty():
        return 0
    rows = _dataframe_to_rows(sessions_df, FLOW_SESSIONS_COLUMNS)
    client.insert(
        table="flow_sessions",
        data=rows,
        column_names=FLOW_SESSIONS_COLUMNS,
        database=database,
    )
    return len(rows)


def insert_interruption_episodes(client: Client, episodes_df: pl.DataFrame, database: str) -> int:
    """Insert grouped interruption episodes into ``interruption_episodes``."""
    if episodes_df.is_empty():
        return 0
    rows = _dataframe_to_rows(episodes_df, INTERRUPTION_EPISODES_COLUMNS)
    client.insert(
        table="interruption_episodes",
        data=rows,
        column_names=INTERRUPTION_EPISODES_COLUMNS,
        database=database,
    )
    return len(rows)


def insert_pipeline_run(client: Client, run_record: dict[str, Any], database: str) -> None:
    """Persist one pipeline execution summary into ``pipeline_runs``."""
    row = [[run_record[col] for col in PIPELINE_RUNS_COLUMNS]]
    client.insert(
        table="pipeline_runs",
        data=row,
        column_names=PIPELINE_RUNS_COLUMNS,
        database=database,
    )


def read_raw_events_frame(client: Client, database: str) -> pl.DataFrame:
    """Read deduplicated raw events from ClickHouse into a Polars DataFrame."""
    query = (
        f"SELECT {', '.join(RAW_EVENTS_COLUMNS)} "
        f"FROM `{database}`.raw_developer_events FINAL "
        "ORDER BY developer_id, event_time, event_id"
    )
    result = client.query(query)
    if not result.result_rows:
        from cognistream.processing.transform import empty_events_frame

        return empty_events_frame()

    records = [dict(zip(RAW_EVENTS_COLUMNS, row, strict=True)) for row in result.result_rows]
    from cognistream.processing.transform import build_events_dataframe

    df, _ = build_events_dataframe(records)
    return df
