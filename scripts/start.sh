#!/usr/bin/env bash
set -euo pipefail

if [ ! -f ".env" ]; then
  cp .env.example .env
  echo "Created .env from .env.example. Review credentials before non-local use."
fi

echo "Building and starting CogniStream services..."
docker compose up -d --build

echo ""
echo "CogniStream services are starting:"
echo "  Dashboard : http://localhost:5173"
echo "  FastAPI   : http://localhost:8000/docs"
echo "  Airflow   : http://localhost:8080  (default login: airflow / airflow)"
echo "  ClickHouse: http://localhost:8123/ping"
echo ""
echo "Check status with: docker compose ps"
