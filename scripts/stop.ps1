# Stop CogniStream local stack on Windows PowerShell
$ErrorActionPreference = "Stop"

Write-Host "Stopping CogniStream services..."
docker compose down

Write-Host "Stopped. (Use 'docker compose down -v' to also delete local database volumes.)"
