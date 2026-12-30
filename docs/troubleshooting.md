# Troubleshooting Guide

## 1. Docker daemon is not running
**Symptom:** `failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine`
**Cause:** Docker Desktop is closed or still initializing.
**Fix:** Launch Docker Desktop, wait until the status indicator shows *Running*, then re-run `docker compose up -d --build`.

## 2. Port already in use (`5173`, `8000`, `8080`, `8123`, `9000`)
**Symptom:** `Bind for 127.0.0.1:8000 failed: port is already allocated`
**Fix:** Stop the conflicting local process or change the host port in `.env` (for example `API_PORT=8001`).

## 3. Airflow UI fails to log in or shows empty DAGs
**Symptom:** Login rejected or `cognistream_developer_activity_pipeline` missing.
**Cause:** `airflow-init` has not finished migrating Postgres, or a volume permissions issue occurred.
**Fix:** Check `docker compose logs airflow-init` and `docker compose logs airflow-scheduler`. Ensure `airflow/dags` is mounted correctly and `AIRFLOW_WWW_USER_USERNAME` / `AIRFLOW_WWW_USER_PASSWORD` match `.env`.

## 4. Dashboard displays "Unable to load live data"
**Symptom:** Error banner inside the dashboard.
**Cause:** FastAPI or ClickHouse is still starting, or `demo-init` has not completed seeding yet.
**Fix:**
1. Verify `http://localhost:8123/ping` returns `Ok.`.
2. Verify `http://localhost:8000/health` returns `"clickhouse_connected": true`.
3. Check `docker compose logs demo-init` and `docker compose logs api`.

## 5. ClickHouse authentication error
**Symptom:** `Authentication failed: password is incorrect`
**Cause:** `.env` password changed after the `clickhouse_data` volume was already initialized.
**Fix:** Either restore the original password in `.env` or reset volumes with `docker compose down -v` and start fresh (`docker compose up -d --build`).

## 6. `@tremor/react` peer dependency or styling issue on local install
**Symptom:** Missing chart colors or React peer dependency warnings.
**Cause:** Installing React 19 or Tailwind v4 instead of the pinned versions.
**Fix:** Always install from `frontend/package-lock.json` via `npm ci` (pins React 18.3.1, Tailwind CSS 3.4.17, and `@tremor/react@3.18.7`).

## 7. Spaces in project folder path on Windows
**Symptom:** PowerShell or shell script fails splitting paths.
**Fix:** Always wrap paths in double quotes in PowerShell/bash commands.
