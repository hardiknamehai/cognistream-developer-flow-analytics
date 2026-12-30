# CogniStream — Developer Flow-State & Cognitive Load Analytics

[![CogniStream CI](https://github.com/hardiknamehai/cognistream-developer-flow-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/hardiknamehai/cognistream-developer-flow-analytics/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Polars](https://img.shields.io/badge/Polars-1.21-CD792C?logo=polars&logoColor=white)
![Apache Airflow](https://img.shields.io/badge/Apache%20Airflow-2.10.5-017CEE?logo=apacheairflow&logoColor=white)
![ClickHouse](https://img.shields.io/badge/ClickHouse-24.12-FFCC01?logo=clickhouse&logoColor=black)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![React 18](https://img.shields.io/badge/React-18.3-61DAFB?logo=react&logoColor=black)
![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)

An end-to-end **batch developer analytics platform** built with **Apache Airflow, Polars, ClickHouse, FastAPI, React 18, TypeScript, Tailwind CSS v3, and Tremor.js** to measure uninterrupted focus sessions, interruption bursts, and post-interruption recovery across synthetic engineering teams.

> **Synthetic Data Notice:** All default records are generated deterministically using a seeded Python generator (`dev_001`–`dev_012` across four fictional teams). No real employee activity or private API credentials are used or required.

---

## Table of Contents

1. [Problem Statement & Business Use Case](#problem-statement--business-use-case)
2. [Main Features](#main-features)
3. [Technology Stack](#technology-stack)
4. [System Architecture](#system-architecture)
5. [Data Flow & Processing](#data-flow--processing)
6. [Flow-State & Context-Switching Methodology](#flow-state--context-switching-methodology)
7. [Dashboard Preview](#dashboard-preview)
8. [Repository Structure](#repository-structure)
9. [Setup & Startup (Windows & Linux/macOS)](#setup--startup)
10. [Accessing Services](#accessing-services)
11. [Testing & Quality Checks](#testing--quality-checks)
12. [Documentation Index](#documentation-index)
13. [Known Limitations & Future Improvements](#known-limitations--future-improvements)
14. [License](#license)

---

## Problem Statement & Business Use Case

Traditional engineering productivity metrics such as **lines of code** and **tickets closed** fail to explain the friction that prevents deep, uninterrupted engineering work.

**Business scenario:** An engineering manager wants to understand — at the **team level** — how Slack mentions, direct messages, CI/CD build failures, PR review requests, and Jira assignments interrupt 90+ minute focus sessions and how long it typically takes before coding activity resumes.

## Main Features

- **Pluggable Source Adapters:** Abstract `SourceAdapter` interface simulating IDE/ActivityWatch, GitHub, Slack, Jira, and CI/CD telemetry (ready to swap for real APIs later).
- **Idempotent 6-Task Airflow DAG:** Scheduled daily batch pipeline (`cognistream_developer_activity_pipeline`) with staging JSON/Parquet files, validation, Polars deduplication, ClickHouse loading, metric computation, and execution verification.
- **Correctness-First Flow Engine (Polars + Python):** Interval unioning (no double-counting), configurable idle-gap merging (default 5 min), burst clustering (default 5 min), interruption splitting, 90+ minute flow-block detection, and null-safe observed recovery time.
- **ClickHouse OLAP Storage:** `ReplacingMergeTree` tables partitioned monthly with secondary skip indexes and `FINAL` deduplication.
- **Safe FastAPI Layer:** Parameterized `{name:Type}` ClickHouse SQL, Pydantic response contracts, CORS, date/team/developer/source filtering, and pagination.
- **Executive React + Tremor.js Dashboard:** Five dark-mode views (Executive Overview, Flow-State Analytics, Context Switching, Team Analytics, Developer Activity Timelines) with explicit loading, empty, and error states. Team-level aggregation is the default — no surveillance leaderboards.

## Technology Stack

| Layer | Technology |
| --- | --- |
| Orchestration | Apache Airflow `2.10.5` (`LocalExecutor` + PostgreSQL 16) |
| Data Processing | Python `3.12`, Polars `1.21.0`, Pydantic `2.10.6` |
| OLAP Database | ClickHouse `24.12-alpine` (`clickhouse-connect==0.8.15`) |
| Backend API | FastAPI `0.115.8`, Uvicorn `0.34.0` |
| Frontend Dashboard | React `18.3.1`, TypeScript `5.7`, Vite `6`, Tailwind CSS `3.4.17`, `@tremor/react@3.18.7`, `lucide-react` |
| Testing & Linting | `pytest`, `httpx`, `ruff`, `vitest`, `@testing-library/react`, `eslint` |
| Packaging & CI | Docker Compose, GitHub Actions CI |

## System Architecture

```mermaid
flowchart LR
    S["Synthetic Sources\n(IDE, GitHub, Slack, Jira, CI/CD)"] --> A["Source Adapters\n(Python)"]
    A --> D["Apache Airflow DAG\n(6 Batch Tasks)"]
    D --> P["Polars Cleaning &\nDeduplication"]
    P --> R[("ClickHouse\nraw_developer_events")]
    R --> F["Flow-State & Interruption\nEngine (Python + Polars)"]
    F --> M[("ClickHouse\nflow_sessions &\ninterruption_episodes")]
    M --> API["FastAPI REST API\n(Parameterized SQL)"]
    API --> UI["React 18 + Tremor.js\nDashboard"]
```

## Data Flow & Processing

1. **Synthetic Data Generation:** `src/cognistream/ingestion/generator.py` creates deterministic UTC events using `COGNISTREAM_SEED=42` across 14 calendar days (weekdays only) for 12 fictional developers (`team_platform`, `team_data`, `team_product`, `team_infra`).
2. **Airflow Orchestration:** `cognistream_developer_activity_pipeline` runs daily at `02:00 UTC` (with manual trigger support), passing staging file paths across tasks via XCom.
3. **Validation & Polars Processing:** `validator.py` enforces required fields, source/type compatibility, non-negative durations, and UTC timestamps. `transform.py` deduplicates by `event_id` (keeping latest `ingested_at`) and writes Parquet staging files.
4. **ClickHouse Schema:** Monthly-partitioned `ReplacingMergeTree` tables (`raw_developer_events`, `flow_sessions`, `interruption_episodes`, `pipeline_runs`) ensure safe idempotent reruns. See [docs/data-dictionary.md](docs/data-dictionary.md) and [clickhouse/queries/representative_queries.sql](clickhouse/queries/representative_queries.sql).

## Flow-State & Context-Switching Methodology

| Metric | Definition |
| --- | --- |
| **IDE Focus Session** | Consecutive `ide_active` intervals merged when idle gap `<= 5 min` (overlapping intervals unioned). |
| **Uninterrupted Flow Block** | Uninterrupted active segment lasting `>= 90 min` with no qualifying interruption inside. |
| **Total Focus Time** | Sum of observed de-overlapped `ide_active` minutes (never wall-clock span). |
| **Flow Ratio** | `(sum(flow_minutes) / sum(active_minutes)) * 100` (returns `0.0` when denominator is `0`). |
| **Interruption Episode** | Qualifying interruptive alerts clustered when consecutive alerts are `<= 5 min` apart. |
| **Recovery Time** | Elapsed time from `episode_end` to next observed `ide_active` event within `120 min` (`NULL` if unobserved). |

Full formulas, edge cases, and assumptions: [docs/metrics-methodology.md](docs/metrics-methodology.md).

## Dashboard Preview

All screenshots below were captured from the running React 18 + Tremor.js dashboard displaying deterministic synthetic telemetry (`13,071` events across 14 calendar days / 10 working days) served by a local FastAPI preview matching the production API schemas and backed by the CogniStream Polars flow-state engine. Starting Docker Compose runs the identical dataset through ClickHouse and Apache Airflow.

### Executive Overview
![CogniStream Executive Overview](docs/screenshots/01_executive_overview.png)

### Flow-State Analytics
![CogniStream Flow-State Analytics](docs/screenshots/02_flow_state_analytics.png)

### Context Switching & Interruptions
![CogniStream Context Switching](docs/screenshots/03_context_switching.png)

### Team Analytics (Aggregate — No Individual Leaderboard)
![CogniStream Team Analytics](docs/screenshots/04_team_analytics.png)

### Developer Activity Timelines
![CogniStream Developer Activity Timeline](docs/screenshots/05_developer_activity.png)

## Repository Structure

```text
cognistream-developer-flow-analytics/
├── airflow/
│   ├── Dockerfile
│   └── dags/cognistream_developer_activity_pipeline.py
├── clickhouse/
│   ├── init/01_init_schema.sql
│   └── queries/representative_queries.sql
├── docker/
│   ├── backend.Dockerfile
│   └── frontend.Dockerfile
├── docs/
│   ├── architecture.md
│   ├── metrics-methodology.md
│   ├── data-dictionary.md
│   ├── pipeline-explanation.md
│   ├── api-reference.md
│   ├── interview-guide.md
│   └── troubleshooting.md
├── frontend/                  # React 18 + TypeScript + Tailwind v3 + Tremor.js
├── scripts/                   # Demo seed runner + Windows/Linux start/stop scripts
├── src/cognistream/
│   ├── config.py
│   ├── models.py
│   ├── ingestion/             # Generator, adapters, validator
│   ├── processing/            # Polars transforms & flow-state metrics engine
│   ├── storage/               # ClickHouse client & composable pipeline runner
│   └── api/                   # FastAPI app, schemas, parameterized query service
├── tests/                     # Unit, metric, API, DAG, and integration tests
├── AGENTS.md
├── docker-compose.yml
├── .env.example
└── pyproject.toml
```

## Setup & Startup

### Requirements
- Docker Desktop (or Docker Engine + Compose v2)
- Optional for local development/testing: Python `3.12`, Node.js `20+`

### Environment Variables
Copy `.env.example` to `.env` before starting (the startup scripts do this automatically if `.env` does not exist):
- `CLICKHOUSE_*`: Database host, ports, user, password.
- `COGNISTREAM_SEED`, `COGNISTREAM_START_DATE`, `COGNISTREAM_NUM_DAYS`: Synthetic dataset controls.
- `FLOW_IDLE_GAP_MINUTES`, `FLOW_MIN_BLOCK_MINUTES`, `INTERRUPTION_BURST_WINDOW_MINUTES`, `RECOVERY_MAX_LOOKAHEAD_MINUTES`: Analytics thresholds.
- `AIRFLOW_WWW_USER_USERNAME`, `AIRFLOW_WWW_USER_PASSWORD`: Local Airflow UI login.

### Windows PowerShell
```powershell
Copy-Item .env.example .env
.\scripts\start.ps1
# To stop:
.\scripts\stop.ps1
```

### Linux / macOS
```bash
cp .env.example .env
chmod +x scripts/start.sh scripts/stop.sh
./scripts/start.sh
# To stop:
./scripts/stop.sh
```

> All Docker Compose ports bind to `127.0.0.1` by default for local safety.

## Accessing Services

| Service | URL | Notes |
| --- | --- | --- |
| **React Dashboard** | http://localhost:5173 | Team-level default view |
| **FastAPI Docs** | http://localhost:8000/docs | OpenAPI / Swagger UI |
| **API Health** | http://localhost:8000/health | Includes ClickHouse status |
| **Apache Airflow UI** | http://localhost:8080 | Default login: `airflow` / `airflow` |
| **ClickHouse HTTP** | http://localhost:8123/ping | Returns `Ok.` when healthy |

## Testing & Quality Checks

### Backend (Python 3.12)
```bash
pip install -r requirements-dev.txt
pip install -e .
ruff check src tests airflow/dags scripts
pytest -v -m "not integration and not airflow"
```

### Frontend (Node 20+)
```bash
cd frontend
npm ci
npm run lint
npm run typecheck
npm test -- --run
npm run build
```

### Docker Compose Validation
```bash
docker compose config --quiet
```

## Documentation Index

- [Architecture & Data Flow](docs/architecture.md)
- [Metrics Methodology & Formulas](docs/metrics-methodology.md)
- [Data Dictionary & Schemas](docs/data-dictionary.md)
- [Airflow Pipeline Explanation](docs/pipeline-explanation.md)
- [FastAPI API Reference](docs/api-reference.md)
- [Interview Guide (20 Q&As + Walkthrough)](docs/interview-guide.md)
- [Troubleshooting Guide](docs/troubleshooting.md)

## Known Limitations & Future Improvements

- Default telemetry is deterministic synthetic data (batch-generated), not real-time streaming from production tools.
- Queries use ClickHouse `FINAL` for immediate deduplication; at much larger scale, materialized views or incremental rollups should replace `FINAL` scans.
- No authentication layer is included on the local demonstration dashboard/API.
- **Next steps:** real OAuth/API adapters for GitHub/Slack/Jira, incremental watermarked extraction, automated data-quality checks, and dynamic threshold controls in the UI.

## License

Released under the [MIT License](LICENSE).
