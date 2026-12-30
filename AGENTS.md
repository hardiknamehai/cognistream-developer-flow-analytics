# AGENTS.md — CogniStream Engineering Guide

## Project Overview

**CogniStream – Developer Flow-State & Cognitive Load Analytics** is a batch-oriented developer analytics platform that simulates multi-source engineering telemetry (GitHub, Slack, Jira, VS Code/ActivityWatch), processes it with Apache Airflow and Polars, stores raw and analytical datasets in ClickHouse, exposes metrics through FastAPI, and visualizes insights in a React + Tremor.js dashboard.

All default data is deterministic, synthetic, and does **not** represent real employees or engineering teams.

## Architecture

```
Synthetic Developer Event Sources
  -> Python Source Adapters (GitHub, Slack, Jira, IDE)
  -> Apache Airflow DAG (cognistream_developer_activity_pipeline)
  -> Polars Validation, Deduplication & Normalization
  -> ClickHouse raw_developer_events (ReplacingMergeTree)
  -> Flow-State & Interruption Engine (Python + Polars)
  -> ClickHouse flow_sessions & interruption_episodes
  -> FastAPI REST API (/api/v1/*)
  -> React 18 + TypeScript + Tailwind CSS v3 + @tremor/react Dashboard
```

## Directory Layout

- `src/cognistream/config.py`: Centralized environment-driven configuration (`pydantic-settings`).
- `src/cognistream/models.py`: Canonical event contracts, enums, and threshold configs.
- `src/cognistream/ingestion/`: Source adapters, deterministic synthetic generator, validation.
- `src/cognistream/processing/`: Polars transformations, flow-state & context-switching analytics.
- `src/cognistream/storage/`: Parameterized ClickHouse client, idempotent loaders, pipeline runner.
- `src/cognistream/api/`: FastAPI app, Pydantic schemas, analytical query service, routers.
- `airflow/`: Custom Airflow 2.10.5 Dockerfile and DAG definitions.
- `clickhouse/`: SQL initialization schemas and representative analytical queries.
- `frontend/`: React 18 + Vite + TypeScript + Tailwind v3 + Tremor v3 dashboard.
- `tests/`: Unit, metric, API, DAG import, and ClickHouse integration tests.
- `docs/`: Architecture, metrics methodology, data dictionary, pipeline, API, interview, troubleshooting docs.

## Coding Conventions

- **Python 3.12+**, PEP 8, type hints on all public functions and methods, `ruff` for linting/formatting.
- Separate business logic (pure Polars/Python functions in `processing/`) from infrastructure code (`storage/`, `api/`, `airflow/`).
- Never interpolate user-controlled values into SQL. Always use ClickHouse `{name:Type}` parameterized queries.
- Use UTC ISO-8601 timestamps everywhere internally and at API boundaries.
- Keep thresholds configurable via `FlowConfig` / environment variables — never scatter magic numbers.
- **Frontend**: TypeScript strict mode, React 18 (required by `@tremor/react@3.18.7`), Tailwind CSS v3.4 (`tailwind.config.js`), explicit loading/empty/error states. Never fabricate fallback metrics when the API fails.
- Team-level aggregation is the default view; never add employee surveillance leaderboards.

## Testing & Verification Commands

- Backend lint: `ruff check src tests airflow/dags scripts`
- Backend tests: `pytest -v`
- Frontend lint/typecheck/build: `cd frontend && npm run lint && npm run typecheck && npm test -- --run && npm run build`
- Docker Compose config check: `docker compose config`

## Security Rules

- Never commit `.env`, secrets, tokens, passwords, local databases, logs, `node_modules`, or `.venv`.
- Bind local Docker Compose ports to `127.0.0.1` by default.
