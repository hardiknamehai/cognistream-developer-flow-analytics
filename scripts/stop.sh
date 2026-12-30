#!/usr/bin/env bash
set -euo pipefail

echo "Stopping CogniStream services..."
docker compose down
echo "Stopped. (Use 'docker compose down -v' to also delete local database volumes.)"
