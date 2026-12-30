# Pipeline Explanation â€” Apache Airflow DAG

DAG File: `airflow/dags/cognistream_developer_activity_pipeline.py`
DAG ID: `cognistream_developer_activity_pipeline`
Schedule: `0 2 * * *` (daily at 02:00 UTC), `catchup=False`, `max_active_runs=1`

## Task Dependency Graph

```mermaid
flowchart LR
    T1["extract_developer_events"] --> T2["validate_and_normalize_events"]
    T2 --> T3["transform_events_with_polars"]
    T3 --> T4["load_raw_events_to_clickhouse"]
    T4 --> T5["calculate_flow_and_interruption_metrics"]
    T5 --> T6["verify_pipeline_execution"]
```

## Task-by-Task Breakdown

1. **`extract_developer_events`**
   Calls `extract_all_sources()` across the IDE, GitHub, Slack, Jira, and CI/CD synthetic adapters using the configured deterministic seed and date window. Writes raw records to `data/staging/<run_id>/01_extracted_events.json` and returns the file path and count via XCom.

2. **`validate_and_normalize_events`**
   Calls `validate_events()` to verify required fields, source/event-type compatibility, non-negative durations, JSON metadata validity, and UTC timestamp normalization. Malformed records are skipped and logged with structured rejection reasons. Writes clean dicts to `02_validated_events.json`.

3. **`transform_events_with_polars`**
   Calls `build_events_dataframe()` to construct a strongly typed Polars DataFrame, strip/lowercase categorical fields, deduplicate by `event_id` (keeping the latest `ingested_at`), sort canonically, and enrich with `event_date`, `event_hour`, and `duration_minutes`. Saves a Parquet file (`03_transformed_events.parquet`).

4. **`load_raw_events_to_clickhouse`**
   Calls `ensure_schema()` idempotently, loads the Parquet file with Polars, and inserts rows into `cognistream.raw_developer_events` (`ReplacingMergeTree(ingested_at)`).

5. **`calculate_flow_and_interruption_metrics`**
   Reads deduplicated raw events with `FINAL`, runs `compute_flow_and_interruptions()` using `FlowConfig`, and inserts results into `cognistream.flow_sessions` and `cognistream.interruption_episodes`.

6. **`verify_pipeline_execution`**
   Confirms `raw_developer_events` is non-empty and that `count()` equals `uniqExact(event_id)` under `FINAL`. Writes an execution summary row into `cognistream.pipeline_runs`.

## Reliability & Idempotency Features

- **Retries**: `retries=2` with `retry_delay=2 minutes`.
- **Timeout**: `execution_timeout=15 minutes`.
- **Failure callback**: Logs structured error context via `_log_failure`.
- **Idempotency**: Deterministic SHA-256 `event_id`, deterministic `session_id` / `episode_id`, and `ReplacingMergeTree` engines mean rerunning the DAG never multiplies row counts.

## Viewing the Airflow UI

1. Open `http://localhost:8080`.
2. Sign in with `airflow` / `airflow` (configurable via `.env`).
3. Locate `cognistream_developer_activity_pipeline`.
4. Click **Trigger DAG** to execute manually, or open the **Grid** view to inspect task durations, logs, and XCom outputs.
