"""Health check endpoint reporting API and ClickHouse readiness."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Response, status

from cognistream.api.dependencies import get_app_settings
from cognistream.api.schemas import HealthResponse
from cognistream.config import Settings
from cognistream.storage.clickhouse import check_clickhouse_health, create_clickhouse_client

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
def health_check(
    response: Response,
    settings: Settings = Depends(get_app_settings),
) -> HealthResponse:
    """Check API liveness and ClickHouse connectivity."""
    connected = False
    try:
        client = create_clickhouse_client(settings)
        try:
            connected = check_clickhouse_health(client)
        finally:
            client.close()
    except Exception:
        connected = False

    if not connected:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return HealthResponse(
        status="ok" if connected else "degraded",
        clickhouse_connected=connected,
        database=settings.clickhouse_database,
        timestamp=datetime.now(UTC),
    )
