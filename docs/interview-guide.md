# Interview Guide — CogniStream

## 60-Second Project Introduction

> "I built **CogniStream**, an end-to-end developer flow-state and cognitive load analytics platform. Instead of judging productivity by lines of code or tickets closed, it analyzes how Slack notifications, CI/CD alerts, PR reviews, and Jira updates fragment uninterrupted deep-work sessions.
>
> The pipeline simulates multi-source developer telemetry with deterministic Python adapters, orchestrates a 6-task idempotent batch DAG in **Apache Airflow**, validates and transforms data with **Polars**, stores raw and analytical tables in **ClickHouse** using `ReplacingMergeTree`, exposes parameterized analytical endpoints through **FastAPI**, and renders an interactive dark-mode dashboard using **React, TypeScript, Tailwind CSS, and Tremor.js**."

## Why Each Technology Was Chosen

| Technology | Why It Fits |
| --- | --- |
| **Apache Airflow** | Industry-standard DAG orchestration with explicit task dependencies, retries, logging, XCom metadata passing, and scheduled daily runs. |
| **Polars** | Fast, Rust-backed columnar DataFrame library with strict typing — clean alternative to pandas for batch cleaning, deduplication, and transformations. |
| **ClickHouse** | Columnar OLAP database built for fast time-series aggregations (`sum`, `countIf`, `avgIf`, `quantileIf`), monthly partitioning, and `ReplacingMergeTree` idempotency. |
| **FastAPI** | Lightweight, type-safe REST framework with automatic Pydantic response validation and OpenAPI docs (`/docs`). |
| **React + Tremor.js** | React 18 + TypeScript + `@tremor/react` provides clean, composable executive KPI cards, area/bar/donut charts, and tables. |

## Simple Explanation of Every Major Module

1. `ingestion/generator.py` — Generates deterministic synthetic workdays for 12 fictional developers across 4 teams (including realistic idle breaks and notification bursts).
2. `ingestion/adapters.py` — Defines the `SourceAdapter` interface so mock data can be swapped for real API webhooks/exports without rewriting downstream code.
3. `ingestion/validator.py` — Rejects malformed rows, checks source/event-type compatibility, and normalizes all timestamps to UTC.
4. `processing/transform.py` — Builds a typed Polars DataFrame and deduplicates `event_id` keeping the newest `ingested_at`.
5. `processing/flow_metrics.py` — Merges IDE active intervals (unioning overlaps), groups notification bursts, splits focus sessions on interruptions, flags 90+ minute flow blocks, and computes observed post-interruption recovery.
6. `storage/clickhouse.py` — Manages ClickHouse connections, schema DDL bootstrap, batch inserts, and `FINAL` reads.
7. `airflow/dags/cognistream_developer_activity_pipeline.py` — Orchestrates the 6 tasks daily at 02:00 UTC.
8. `api/service.py` — Executes parameterized `{name:Type}` ClickHouse queries and maps results to Pydantic models.
9. `frontend/src/` — Renders 5 views (Overview, Flow-State, Context Switching, Teams, Developer Activity) backed strictly by live API responses.

## Worked Flow-State Example

Suppose a developer works:
- `09:00–09:45` IDE active (45 min)
- `09:45–09:50` brief 5-min pause (`<= 5 min` idle gap threshold → stays same session)
- `09:50–10:35` IDE active (45 min)
- **Result**: `wall_span_minutes = 95`, `active_minutes = 90` (we only count observed active coding time!), `is_flow_block = 1`, `flow_minutes = 90`, `flow_ratio_pct = 100%`.

Now suppose 3 Slack DMs arrive at `10:00`, `10:01`, `10:03`:
- Burst window is 5 min → grouped into **1 interruption episode** (`alert_count = 3`).
- Session splits into `09:00–09:45` (45m) + `09:50–10:00` (10m) = 55m before the interruption, and `10:00–10:35` (35m) after.
- Neither uninterrupted segment reaches 90m → `is_interrupted = 1`, `is_flow_block = 0`, `flow_minutes = 0`.

## 20 Likely Interview Questions & Concise Answers

1. **Is this real-time streaming?** No — it is a scheduled daily batch pipeline (`0 2 * * *` UTC). Batch fits retrospective team analytics better and avoids Kafka/Flink overhead.
2. **How do you prevent duplicate data on Airflow reruns?** Every event gets a deterministic SHA-256 `event_id`. Polars deduplicates within each batch, and ClickHouse uses `ReplacingMergeTree(ingested_at)` queried with `FINAL`.
3. **Why use `FINAL` in ClickHouse queries?** `ReplacingMergeTree` deduplicates asynchronously during background merges. `FINAL` guarantees exact deduplicated reads immediately after a rerun at our batch dataset scale.
4. **Why not just subtract `session_end - session_start` for focus time?** That would count idle pauses inside the 5-minute threshold as coding time. We union active intervals and sum only observed active durations.
5. **What if two IDE intervals overlap?** `_merge_overlapping_intervals()` unions them before summing, so `[0, 60]` and `[30, 90]` count as 90 minutes, not 120.
6. **Why group notification bursts?** Three Slack messages in two minutes represent one context switch, not three independent interruptions. Grouping prevents alert inflation.
7. **How do you handle an interruption with no return to the IDE?** We store `NULL` (`None`) for `recovery_minutes` and `has_observed_recovery = 0`, excluding it from averages rather than inventing a duration.
8. **Is recovery time equal to lost productivity?** No — a developer may step away for lunch or solve a real incident. It is a proxy for friction, not proof of wasted time.
9. **How do you prevent SQL injection in FastAPI?** Every user filter is passed via ClickHouse native `{name:Type}` placeholders in the `parameters` dict, and the database name is regex-validated server-side.
10. **Why pass file paths in Airflow XCom instead of event lists?** XCom lives in Airflow's metadata Postgres database. Passing small staging paths (JSON/Parquet) avoids bloating Postgres memory and serializing huge payloads.
11. **Why Polars instead of pandas?** Polars has strict typing, cleaner expression syntax, Rust-backed speed, and built-in Parquet I/O with smaller memory footprint.
12. **How do you handle timezone differences?** Validation normalizes every ISO-8601 timestamp (including offsets like `+05:30`) to timezone-aware UTC.
13. **Why no employee leaderboard on the dashboard?** Individual productivity leaderboards encourage surveillance and gaming metrics. CogniStream defaults to team-level aggregates to uncover systemic alert friction.
14. **Why React 18 + Tailwind v3 instead of React 19 + Tailwind v4?** `@tremor/react@3.18.7` officially targets React 18 and Tailwind CSS v3.4 (`tailwind.config.js`). Pinning prevents peer dependency and styling failures.
15. **What happens in the UI if the FastAPI backend goes down?** It renders an explicit error state with a retry button — it never displays fake hardcoded fallback numbers.
16. **How would you connect real Slack or GitHub data?** Implement new subclasses of `SourceAdapter` in `src/cognistream/ingestion/adapters.py` calling real APIs with secrets from env vars; downstream layers remain unchanged.
17. **What are the biggest performance bottlenecks at 100x scale?** Reading with `FINAL` at very large row counts gets expensive. At scale, I would use materialized views, incremental daily partitions, or pre-aggregated rollup tables.
18. **Why `LocalExecutor` in Airflow instead of `CeleryExecutor`?** `LocalExecutor` runs tasks in parallel inside Postgres-backed containers without needing Redis or extra Celery worker containers — ideal for a single-node stack.
19. **How do you validate malformed events?** `validator.py` checks required fields, allowed sources, source/event-type compatibility, valid timestamps, non-negative durations, and JSON metadata, logging rejection reasons per row.
20. **What improvements would you make next?** Add incremental watermarked extraction, automated data-quality alerts (Great Expectations / Soda), configurable per-team focus thresholds in the UI, and role-based auth.
