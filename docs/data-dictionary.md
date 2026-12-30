# Data Dictionary & ClickHouse Schemas

Database: `cognistream` (initialized via `clickhouse/init/01_init_schema.sql`).
All timestamps are stored in UTC using `DateTime64(3, 'UTC')`.

## Table Engine Strategy

All four tables use `ReplacingMergeTree(<version_col>)`:
- Re-running the Airflow DAG or demo seed script writes rows with the same `ORDER BY` key and a newer version timestamp (`ingested_at`, `computed_at`, or `finished_at`).
- Analytical queries read with `FINAL` so duplicates are always collapsed at query time without waiting for asynchronous background merges.
- Tables are partitioned monthly (`PARTITION BY toYYYYMM(...)`) for fast date-range pruning.

---

## 1. `cognistream.raw_developer_events`

`ENGINE = ReplacingMergeTree(ingested_at)`
`PARTITION BY toYYYYMM(event_time)`
`ORDER BY (team_id, developer_id, event_time, event_id)`
Secondary skip index: `idx_source source TYPE set(10) GRANULARITY 4`

| Column | Type | Description |
| --- | --- | --- |
| `event_id` | `String` | Deterministic SHA-256 based ID (`evt_<source>_<20hex>`). |
| `event_time` | `DateTime64(3, 'UTC')` | Event occurrence timestamp in UTC. |
| `event_date` | `Date MATERIALIZED` | Derived date `toDate(event_time)` for pruning/filters. |
| `ingested_at` | `DateTime64(3, 'UTC')` | Batch ingestion timestamp (merge version column). |
| `developer_id` | `LowCardinality(String)` | Synthetic developer ID (`dev_001`â€“`dev_012`). |
| `team_id` | `LowCardinality(String)` | Synthetic team (`team_platform`, `team_data`, `team_product`, `team_infra`). |
| `source` | `LowCardinality(String)` | `ide`, `github`, `slack`, `jira`, or `cicd`. |
| `event_type` | `LowCardinality(String)` | Canonical event type (validated against source). |
| `session_id` | `String` | Optional source-assigned raw session identifier. |
| `duration_seconds` | `Float64` | Observed interval duration (`>= 0`). |
| `is_interruptive` | `UInt8` | `1` if qualifying interruptive event, else `0`. |
| `metadata` | `String` | JSON-serialized event metadata (repo, channel, issue key, etc.). |

Example row:
```json
{
  "event_id": "evt_ide_8a2f9b1c4d7e3f01ab12",
  "event_time": "2026-12-01T09:12:00.000Z",
  "ingested_at": "2026-12-15T00:00:00.000Z",
  "developer_id": "dev_001",
  "team_id": "team_platform",
  "source": "ide",
  "event_type": "ide_active",
  "session_id": "raw_dev_001_2026-12-01_01",
  "duration_seconds": 185.4,
  "is_interruptive": 0,
  "metadata": "{\"editor\": \"vscode\", \"project\": \"core-api\", \"synthetic\": true}"
}
```

---

## 2. `cognistream.flow_sessions`

`ENGINE = ReplacingMergeTree(computed_at)`
`PARTITION BY toYYYYMM(session_start)`
`ORDER BY (team_id, developer_id, session_start, session_id)`

| Column | Type | Description |
| --- | --- | --- |
| `session_id` | `String` | Deterministic session ID (`fs_<16hex>`). |
| `developer_id` | `LowCardinality(String)` | Synthetic developer ID. |
| `team_id` | `LowCardinality(String)` | Synthetic team ID. |
| `session_date` | `Date` | UTC date of `session_start`. |
| `session_start` | `DateTime64(3, 'UTC')` | Start of first active interval in session. |
| `session_end` | `DateTime64(3, 'UTC')` | End of last active interval in session. |
| `active_seconds` | `Float64` | Sum of non-overlapping observed `ide_active` seconds. |
| `active_minutes` | `Float64` | `active_seconds / 60`. |
| `wall_span_minutes` | `Float64` | Total elapsed minutes from `session_start` to `session_end`. |
| `event_count` | `UInt32` | Number of `ide_active` events merged into this session. |
| `interruption_count` | `UInt32` | Number of interruption episodes inside `(session_start, session_end)`. |
| `is_interrupted` | `UInt8` | `1` if `interruption_count > 0`, else `0`. |
| `is_flow_block` | `UInt8` | `1` if at least one uninterrupted segment `>= flow_min_block_min`. |
| `flow_block_count` | `UInt32` | Count of qualifying uninterrupted segments in this session. |
| `flow_minutes` | `Float64` | Sum of active minutes across qualifying uninterrupted segments. |
| `longest_uninterrupted_minutes` | `Float64` | Duration of longest uninterrupted active segment. |
| `segment_count` | `UInt32` | Total uninterrupted segments (`interruption_count + 1`). |
| `idle_gap_threshold_min` | `Float64` | Threshold used during computation. |
| `flow_min_block_min` | `Float64` | Minimum flow-block threshold used during computation. |
| `computed_at` | `DateTime64(3, 'UTC')` | Computation timestamp (version column). |

---

## 3. `cognistream.interruption_episodes`

`ENGINE = ReplacingMergeTree(computed_at)`
`PARTITION BY toYYYYMM(episode_start)`
`ORDER BY (team_id, primary_source, developer_id, episode_start, episode_id)`

| Column | Type | Description |
| --- | --- | --- |
| `episode_id` | `String` | Deterministic episode ID (`ep_<16hex>`). |
| `developer_id` | `LowCardinality(String)` | Synthetic developer ID. |
| `team_id` | `LowCardinality(String)` | Synthetic team ID. |
| `episode_date` | `Date` | UTC date of `episode_start`. |
| `episode_hour` | `UInt8` | UTC hour (0â€“23) of `episode_start`. |
| `primary_source` | `LowCardinality(String)` | Source of first alert in the burst. |
| `primary_event_type` | `LowCardinality(String)` | Event type of first alert in the burst. |
| `episode_start` | `DateTime64(3, 'UTC')` | Timestamp of first alert in the burst. |
| `episode_end` | `DateTime64(3, 'UTC')` | Timestamp of final alert in the burst. |
| `alert_count` | `UInt32` | Raw interruptive alerts consolidated into this episode. |
| `interrupted_session_id` | `String` | Matching `flow_sessions.session_id`, or `""` if outside focus. |
| `occurred_during_focus` | `UInt8` | `1` if episode started strictly inside a focus session. |
| `next_ide_event_time` | `Nullable(DateTime64(3, 'UTC'))` | Next observed `ide_active` event start, or `NULL`. |
| `recovery_seconds` | `Nullable(Float64)` | Seconds from `episode_end` to `next_ide_event_time`, or `NULL`. |
| `recovery_minutes` | `Nullable(Float64)` | `recovery_seconds / 60`, or `NULL`. |
| `has_observed_recovery` | `UInt8` | `1` if return observed inside lookahead window, else `0`. |
| `burst_window_min` | `Float64` | Burst grouping window used during computation. |
| `computed_at` | `DateTime64(3, 'UTC')` | Computation timestamp (version column). |

---

## 4. `cognistream.pipeline_runs`

Audit table recording `run_id`, `dag_id`, `status`, timestamps, and row counts (`extracted_count`, `valid_count`, `rejected_count`, `deduplicated_count`, `flow_sessions_count`, `episodes_count`, `notes`) for every verified pipeline run.
