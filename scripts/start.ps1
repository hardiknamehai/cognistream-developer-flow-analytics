# Start CogniStream local stack on Windows PowerShell
$ErrorActionPreference = "Stop"

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example. Review credentials before non-local use."
}

Write-Host "Building and starting CogniStream services..."
docker compose up -d --build

Write-Host ""
Write-Host "CogniStream services are starting:"
Write-Host "  Dashboard : http://localhost:5173"
Write-Host "  FastAPI   : http://localhost:8000/docs"
Write-Host "  Airflow   : http://localhost:8080  (default login: airflow / airflow)"
Write-Host "  ClickHouse: http://localhost:8123/ping"
Write-Host ""
Write-Host "Check status with: docker compose ps"
