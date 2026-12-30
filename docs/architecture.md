# CogniStream System Architecture

CogniStream is a **scheduled batch** developer analytics platform designed to measure uninterrupted focus sessions and context-switching friction without relying on vanity metrics such as lines of code or ticket counts.

> **Important:** All default data is generated deterministically in Python as synthetic developer activity. It does not represent real employees or real engineering teams.

## High-Level Architecture Diagram

```mermaid
flowchart TB
    subgraph Sources["Synthetic Event Sources (Replaceable Adapters)"]
        IDE["IDE / ActivityWatch Adapter"]
        GH["GitHub Adapter"]
        SL["Slack Adapter"]
        JR["Jira Adapter"]
        CI["CI/CD Alert Adapter"]
    end

    subgraph Orchestration["Apache Airflow 2.10.5 (LocalExecutor + Postgres)"]
        T1["1. extract_developer_events"]
        T2["2. validate_and_normalize_events"]
        T3["3. transform_events_with_polars"]
        T4["4. load_raw_events_to_clickhouse"]
        T5["5. calculate_flow_and_interruption_metrics"]
        T6["6. verify_pipeline_execution"]
        T1 --> T2 --> T3 --> T4 --> T5 --> T6
    end

    subgraph Storage["ClickHouse 24.12 (OLAP Database)"]
        RAW[("raw_developer_events\nReplacingMergeTree")]
        FS[("flow_sessions\nReplacingMergeTree")]
        IE[("interruption_episodes\nReplacingMergeTree")]
        PR[("pipeline_runs\nReplacingMergeTree")]
    end

    subgraph Serving["Serving & Presentation Layer"]
        API["FastAPI Backend\nParameterized Queries + Pydantic"]
        UI["React 18 + TypeScript\nTailwind v3 + Tremor.js"]
    end

    IDE & GH & SL & JR & CI --> T1
    T4 --> RAW
    RAW --> T5
    T5 --> FS & IE
    T6 --> PR
    FS & IE & RAW --> API
    API --> UI
```

## Component Responsibilities

| Component | Path | Responsibility |
| --- | --- | --- |
| Configuration | `src/cognistream/config.py` | Centralized environment-driven settings (`pydantic-settings`) for ClickHouse, API, synthetic generation, and flow-state thresholds. |
| Canonical Models | `src/cognistream/models.py` | Event enums, source-to-event compatibility rules, default interruptive event list, and `FlowConfig`. |
| Synthetic Generator | `src/cognistream/ingestion/generator.py` | Seeded, reproducible multi-team/multi-developer event generator producing realistic working days, idle gaps, and notification bursts. |
| Source Adapters | `src/cognistream/ingestion/adapters.py` | Abstract `SourceAdapter` interface separating extraction from synthetic generators so real APIs can be plugged in later. |
| Validator | `src/cognistream/ingestion/validator.py` | Required-field checks, allowed source/type checks, UTC timestamp normalization, and malformed-record rejection logging. |
| Polars Transforms | `src/cognistream/processing/transform.py` | Typed DataFrame creation, `event_id` deduplication (keeping latest `ingested_at`), sorting, and date/hour enrichment. |
| Flow-State Engine | `src/cognistream/processing/flow_metrics.py` | Interval union, idle-gap session merging, burst clustering, interruption splitting, and observed recovery calculation. |
| ClickHouse Layer | `src/cognistream/storage/clickhouse.py` | Client creation, health checks, idempotent DDL execution, batch inserts, and `FINAL` reads. |
| Airflow DAG | `airflow/dags/cognistream_developer_activity_pipeline.py` | Daily scheduled 6-task batch DAG passing staging file paths via XCom. |
| FastAPI API | `src/cognistream/api/` | Parameterized ClickHouse query service, Pydantic response contracts, CORS, error handling, and REST endpoints. |
| React Dashboard | `frontend/src/` | Five-view executive analytics dashboard built with React 18, TypeScript, Tailwind CSS v3, and `@tremor/react@3.18.7`. |

## Batch Execution vs. Streaming

CogniStream uses **scheduled daily batch ingestion** (`0 2 * * *` UTC in Airflow) rather than Kafka/Flink streaming. For engineering-manager flow analytics (daily/weekly retrospectives on focus fragmentation), batch processing drastically lowers infrastructure complexity while preserving idempotency, reproducibility, and full auditability.

## Data Flow & Staging

Tasks communicate through staging files under `data/staging/<run_id>/`:
1. `01_extracted_events.json` (raw extracted dicts)
2. `02_validated_events.json` (validated UTC-normalized dicts)
3. `03_transformed_events.parquet` (deduplicated typed Polars Parquet file)

Only small metadata dicts (file paths and row counts) pass through Airflow XCom — keeping Postgres metadata small and fast.
