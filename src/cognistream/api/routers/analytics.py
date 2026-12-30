"""Analytical REST endpoints under /api/v1."""

from __future__ import annotations

from datetime import date

from clickhouse_connect.driver.client import Client
from fastapi import APIRouter, Depends, HTTPException, Query, status

from cognistream.api.dependencies import get_app_settings, get_db_client
from cognistream.api.schemas import (
    DevelopersResponse,
    DeveloperTimelineResponse,
    FlowSessionsResponse,
    InterruptionsResponse,
    OverviewResponse,
    TeamsResponse,
    TrendsResponse,
)
from cognistream.api.service import AnalyticsService
from cognistream.config import Settings

router = APIRouter(prefix="/api/v1", tags=["Analytics"])


def _validate_date_range(start_date: date | None, end_date: date | None) -> None:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date must be less than or equal to end_date",
        )


def _service(
    client: Client = Depends(get_db_client),
    settings: Settings = Depends(get_app_settings),
) -> AnalyticsService:
    return AnalyticsService(client=client, settings=settings)


@router.get("/overview", response_model=OverviewResponse)
def get_overview(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    team_id: str | None = Query(default=None, max_length=64),
    developer_id: str | None = Query(default=None, max_length=64),
    service: AnalyticsService = Depends(_service),
) -> OverviewResponse:
    """Return high-level focus, flow-block, interruption, and recovery KPIs."""
    _validate_date_range(start_date, end_date)
    return service.get_overview(
        start_date=start_date,
        end_date=end_date,
        team_id=team_id,
        developer_id=developer_id,
    )


@router.get("/flow-sessions", response_model=FlowSessionsResponse)
def get_flow_sessions(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    team_id: str | None = Query(default=None, max_length=64),
    developer_id: str | None = Query(default=None, max_length=64),
    only_flow_blocks: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    service: AnalyticsService = Depends(_service),
) -> FlowSessionsResponse:
    """Return paginated IDE focus sessions with flow-block classifications."""
    _validate_date_range(start_date, end_date)
    return service.get_flow_sessions(
        start_date=start_date,
        end_date=end_date,
        team_id=team_id,
        developer_id=developer_id,
        only_flow_blocks=only_flow_blocks,
        page=page,
        page_size=page_size,
    )


@router.get("/interruptions", response_model=InterruptionsResponse)
def get_interruptions(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    team_id: str | None = Query(default=None, max_length=64),
    developer_id: str | None = Query(default=None, max_length=64),
    source: str | None = Query(default=None, max_length=32),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    service: AnalyticsService = Depends(_service),
) -> InterruptionsResponse:
    """Return grouped interruption episodes plus source-level breakdowns."""
    _validate_date_range(start_date, end_date)
    return service.get_interruptions(
        start_date=start_date,
        end_date=end_date,
        team_id=team_id,
        developer_id=developer_id,
        source=source,
        page=page,
        page_size=page_size,
    )


@router.get("/trends", response_model=TrendsResponse)
def get_trends(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    team_id: str | None = Query(default=None, max_length=64),
    developer_id: str | None = Query(default=None, max_length=64),
    source: str | None = Query(default=None, max_length=32),
    service: AnalyticsService = Depends(_service),
) -> TrendsResponse:
    """Return daily focus/interruption trends, duration buckets, and hourly profiles."""
    _validate_date_range(start_date, end_date)
    return service.get_trends(
        start_date=start_date,
        end_date=end_date,
        team_id=team_id,
        developer_id=developer_id,
        source=source,
    )


@router.get("/teams", response_model=TeamsResponse)
def get_teams(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    service: AnalyticsService = Depends(_service),
) -> TeamsResponse:
    """Return team-level aggregate focus and interruption comparisons."""
    _validate_date_range(start_date, end_date)
    return service.get_teams(start_date=start_date, end_date=end_date)


@router.get("/developers", response_model=DevelopersResponse)
def get_developers(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    team_id: str | None = Query(default=None, max_length=64),
    service: AnalyticsService = Depends(_service),
) -> DevelopersResponse:
    """Return synthetic developer identifiers available for timeline inspection."""
    _validate_date_range(start_date, end_date)
    return service.get_developers(start_date=start_date, end_date=end_date, team_id=team_id)


@router.get("/developers/{developer_id}/timeline", response_model=DeveloperTimelineResponse)
def get_developer_timeline(
    developer_id: str,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    service: AnalyticsService = Depends(_service),
) -> DeveloperTimelineResponse:
    """Return sessions, interruption episodes, and raw events for one synthetic developer."""
    _validate_date_range(start_date, end_date)
    return service.get_developer_timeline(
        developer_id=developer_id,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
    )
