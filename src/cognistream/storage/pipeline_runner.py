"""Composable batch pipeline tasks shared by Airflow DAG and CLI demo runner."""

from __future__ import annotations

import json
import logging
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import polars as pl

from cognistream.config import Settings
from cognistream.ingestion.adapters import extract_all_sources
from cognistream.ingestion.validator import validate_events
from cognistream.models import FlowConfig
from cognistream.processing.flow_metrics import compute_flow_and_interruptions, summarize_metrics
from cognistream.processing.transform import build_events_dataframe
from cognistream.storage.clickhouse import (
    create_clickhouse_client,
    ensure_schema,
    insert_flow_sessions,
    insert_interruption_episodes,
    insert_pipeline_run,
    insert_raw_events,
    read_raw_events_frame,
)

logger = logging.getLogger(__name__)


def _stage_dir(settings: Settings, run_id: str) -> Path:
    safe_run_id = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in run_id)
    path = Path(settings.cognistream_data_dir) / "staging" / safe_run_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def task_extract_events(
    settings: Settings,
    run_id: str,
    *,
    start_date: date | None = None,
    num_days: int | None = None,
    seed: int | None = None,
    ingested_at: datetime | None = None,
) -> dict[str, Any]:
    """Task 1: Extract raw multi-source events to a staging JSON file."""
    target_start = start_date or settings.cognistream_start_date
    target_days = num_days or settings.cognistream_num_days
    target_seed = seed if seed is not None else settings.cognistream_seed
    stamp = (ingested_at or datetime.now(UTC)).astimezone(UTC)

    raw_events = extract_all_sources(
        start_date=target_start,
        num_days=target_days,
        seed=target_seed,
        ingested_at=stamp,
    )

    out_path = _stage_dir(settings, run_id) / "01_extracted_events.json"
    out_path.write_text(json.dumps(raw_events), encoding="utf-8")
    logger.info("Extracted %d events to %s", len(raw_events), out_path)
    return {
        "extracted_path": str(out_path),
        "extracted_count": len(raw_events),
        "ingested_at": stamp.isoformat(),
    }


def task_validate_and_normalize(
    settings: Settings,
    run_id: str,
    extracted_path: str,
) -> dict[str, Any]:
    """Task 2: Validate required fields, schemas, and normalize timestamps to UTC."""
    raw_events = json.loads(Path(extracted_path).read_text(encoding="utf-8"))
    valid_events, report = validate_events(raw_events)

    serializable = [
        {
            **ev,
            "event_time": ev["event_time"].isoformat(),
            "ingested_at": ev["ingested_at"].isoformat(),
        }
        for ev in valid_events
    ]
    out_path = _stage_dir(settings, run_id) / "02_validated_events.json"
    out_path.write_text(json.dumps(serializable), encoding="utf-8")
    return {
        "validated_path": str(out_path),
        "total_records": report.total_records,
        "valid_count": report.valid_records,
        "rejected_count": report.rejected_records,
        "rejection_reasons": report.rejection_reasons,
    }


def task_transform_with_polars(
    settings: Settings,
    run_id: str,
    validated_path: str,
) -> dict[str, Any]:
    """Task 3: Clean, deduplicate, and enrich validated events with Polars."""
    validated_events = json.loads(Path(validated_path).read_text(encoding="utf-8"))
    events_df, deduplicated_count = build_events_dataframe(validated_events)

    out_path = _stage_dir(settings, run_id) / "03_transformed_events.parquet"
    events_df.write_parquet(out_path)
    logger.info(
        "Transformed %d unique events (deduplicated=%d) to %s",
        events_df.height,
        deduplicated_count,
        out_path,
    )
    return {
        "transformed_path": str(out_path),
        "transformed_count": events_df.height,
        "deduplicated_count": deduplicated_count,
    }


def task_load_raw_events_to_clickhouse(
    settings: Settings,
    transformed_path: str,
) -> dict[str, Any]:
    """Task 4: Ensure ClickHouse schema exists and load normalized raw events."""
    ensure_schema(settings)
    events_df = pl.read_parquet(transformed_path)

    client = create_clickhouse_client(settings)
    try:
        loaded_count = insert_raw_events(client, events_df, settings.clickhouse_database)
    finally:
        client.close()

    logger.info("Loaded %d raw events into ClickHouse", loaded_count)
    return {"loaded_raw_count": loaded_count}


def task_calculate_flow_metrics(
    settings: Settings,
    run_id: str,
    *,
    computed_at: datetime | None = None,
) -> dict[str, Any]:
    """Task 5: Read deduplicated events, compute flow/interruption tables, and load them."""
    flow_cfg = FlowConfig(
        idle_gap_minutes=settings.flow_idle_gap_minutes,
        min_flow_block_minutes=settings.flow_min_block_minutes,
        burst_window_minutes=settings.interruption_burst_window_minutes,
        recovery_max_lookahead_minutes=settings.recovery_max_lookahead_minutes,
    )

    client = create_clickhouse_client(settings)
    try:
        events_df = read_raw_events_frame(client, settings.clickhouse_database)
        sessions_df, episodes_df = compute_flow_and_interruptions(
            events_df,
            config=flow_cfg,
            computed_at=computed_at or datetime.now(UTC),
        )
        sessions_loaded = insert_flow_sessions(client, sessions_df, settings.clickhouse_database)
        episodes_loaded = insert_interruption_episodes(
            client, episodes_df, settings.clickhouse_database
        )
    finally:
        client.close()

    summary = summarize_metrics(sessions_df, episodes_df)
    logger.info(
        "Calculated metrics: sessions=%d episodes=%d flow_blocks=%d flow_ratio=%.2f%%",
        sessions_loaded,
        episodes_loaded,
        summary["qualifying_flow_blocks"],
        summary["flow_ratio_pct"],
    )
    return {
        "flow_sessions_count": sessions_loaded,
        "episodes_count": episodes_loaded,
        "summary": summary,
    }


def task_verify_and_record_run(
    settings: Settings,
    run_id: str,
    *,
    dag_id: str,
    started_at: datetime,
    extracted_count: int,
    valid_count: int,
    rejected_count: int,
    deduplicated_count: int,
    flow_sessions_count: int,
    episodes_count: int,
) -> dict[str, Any]:
    """Task 6: Verify ClickHouse row counts after FINAL and log pipeline audit stats."""
    db = settings.clickhouse_database
    client = create_clickhouse_client(settings)
    try:
        raw_total = int(
            client.query(f"SELECT count() FROM `{db}`.raw_developer_events FINAL").first_item()
        )
        unique_ids = int(
            client.query(
                f"SELECT uniqExact(event_id) FROM `{db}`.raw_developer_events FINAL"
            ).first_item()
        )
        sess_total = int(
            client.query(f"SELECT count() FROM `{db}`.flow_sessions FINAL").first_item()
        )
        ep_total = int(
            client.query(f"SELECT count() FROM `{db}`.interruption_episodes FINAL").first_item()
        )

        if raw_total != unique_ids:
            raise RuntimeError(
                f"Duplicate event_ids detected after FINAL: rows={raw_total}, unique={unique_ids}"
            )
        if raw_total == 0:
            raise RuntimeError("Data quality check failed: raw_developer_events is empty")

        finished_at = datetime.now(UTC)
        notes = (
            f"verified raw_rows={raw_total} unique_ids={unique_ids} "
            f"sessions={sess_total} episodes={ep_total}"
        )
        insert_pipeline_run(
            client,
            {
                "run_id": run_id,
                "dag_id": dag_id,
                "status": "success",
                "started_at": started_at.astimezone(UTC),
                "finished_at": finished_at,
                "extracted_count": int(extracted_count),
                "valid_count": int(valid_count),
                "rejected_count": int(rejected_count),
                "deduplicated_count": int(deduplicated_count),
                "flow_sessions_count": int(flow_sessions_count),
                "episodes_count": int(episodes_count),
                "notes": notes,
            },
            db,
        )
    finally:
        client.close()

    logger.info("Pipeline verification passed: %s", notes)
    return {
        "status": "success",
        "raw_total": raw_total,
        "unique_ids": unique_ids,
        "sessions_total": sess_total,
        "episodes_total": ep_total,
    }


def run_full_pipeline(
    settings: Settings,
    *,
    run_id: str | None = None,
    dag_id: str = "cli_demo_runner",
) -> dict[str, Any]:
    """Execute all 6 pipeline tasks sequentially (used by local CLI demo script)."""
    started_at = datetime.now(UTC)
    effective_run_id = run_id or f"demo_{started_at.strftime('%Y%m%dT%H%M%SZ')}"

    ext = task_extract_events(settings, effective_run_id)
    val = task_validate_and_normalize(settings, effective_run_id, ext["extracted_path"])
    trf = task_transform_with_polars(settings, effective_run_id, val["validated_path"])
    task_load_raw_events_to_clickhouse(settings, trf["transformed_path"])
    met = task_calculate_flow_metrics(settings, effective_run_id)
    ver = task_verify_and_record_run(
        settings,
        effective_run_id,
        dag_id=dag_id,
        started_at=started_at,
        extracted_count=ext["extracted_count"],
        valid_count=val["valid_count"],
        rejected_count=val["rejected_count"],
        deduplicated_count=trf["deduplicated_count"],
        flow_sessions_count=met["flow_sessions_count"],
        episodes_count=met["episodes_count"],
    )
    return {
        "run_id": effective_run_id,
        "extract": ext,
        "validate": val,
        "transform": trf,
        "metrics": met,
        "verification": ver,
    }
