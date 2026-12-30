"""FastAPI endpoint tests verifying routing, validation, and Pydantic serialization."""

from __future__ import annotations

from datetime import UTC, date, datetime
from types import SimpleNamespace
from typing import Any

from fastapi.testclient import TestClient

from cognistream.api.dependencies import get_db_client
from cognistream.api.main import create_app


class FakeClickHouseClient:
    """Minimal ClickHouse client stub returning deterministic rows for SQL tests."""

    def __init__(self) -> None:
        self.recorded_queries: list[tuple[str, dict[str, Any] | None]] = []

    def query(self, sql: str, parameters: dict[str, Any] | None = None) -> SimpleNamespace:
        self.recorded_queries.append((sql, parameters))
        normalized = " ".join(sql.split())

        if normalized == "SELECT 1":
            return SimpleNamespace(result_rows=[(1,)], first_row=(1,), first_item=lambda: 1)

        if "uniqExact(developer_id)" in normalized:
            rows = [("team_platform", 3, 600.0, 270.0, 3, 8, 2)]
            return SimpleNamespace(
                result_rows=rows, first_row=rows[0], first_item=lambda: rows[0][0]
            )

        if "coalesce(sum(flow_block_count), 0), count(), countIf(is_interrupted = 1)" in normalized:
            row = (600.0, 270.0, 3, 8, 2)
            return SimpleNamespace(result_rows=[row], first_row=row, first_item=lambda: row[0])

        if "avgIf(recovery_minutes" in normalized and "GROUP BY primary_source" not in normalized:
            row = (5, 9, 6.2, 5.5, 4)
            return SimpleNamespace(result_rows=[row], first_row=row, first_item=lambda: row[0])

        if "SELECT count() FROM" in normalized:
            return SimpleNamespace(result_rows=[(1,)], first_row=(1,), first_item=lambda: 1)

        if "GROUP BY primary_source" in normalized:
            rows = [("slack", 3, 6, 2, 6.0, 5.5), ("cicd", 2, 3, 1, 6.5, 6.5)]
            return SimpleNamespace(
                result_rows=rows, first_row=rows[0], first_item=lambda: rows[0][0]
            )

        if "session_id, developer_id, team_id" in normalized:
            row = (
                "fs_abc",
                "dev_001",
                "team_platform",
                date(2026, 12, 1),
                datetime(2026, 12, 1, 9, 0, tzinfo=UTC),
                datetime(2026, 12, 1, 10, 40, tzinfo=UTC),
                95.0,
                100.0,
                25,
                0,
                0,
                1,
                1,
                95.0,
                95.0,
                1,
            )
            return SimpleNamespace(result_rows=[row], first_row=row, first_item=lambda: row[0])

        if "episode_id, developer_id, team_id" in normalized:
            row = (
                "ep_abc",
                "dev_001",
                "team_platform",
                date(2026, 12, 1),
                11,
                "slack",
                "slack_mention",
                datetime(2026, 12, 1, 11, 0, tzinfo=UTC),
                datetime(2026, 12, 1, 11, 1, tzinfo=UTC),
                2,
                "fs_abc",
                1,
                datetime(2026, 12, 1, 11, 7, tzinfo=UTC),
                6.0,
                1,
            )
            return SimpleNamespace(result_rows=[row], first_row=row, first_item=lambda: row[0])

        if "GROUP BY session_date" in normalized:
            rows = [(date(2026, 12, 1), 180.0, 95.0, 2, 1, 1, 1)]
            return SimpleNamespace(
                result_rows=rows, first_row=rows[0], first_item=lambda: rows[0][0]
            )

        if "GROUP BY episode_date" in normalized:
            rows = [(date(2026, 12, 1), 2, 1, 1, 0)]
            return SimpleNamespace(
                result_rows=rows, first_row=rows[0], first_item=lambda: rows[0][0]
            )

        if "GROUP BY bucket" in normalized:
            rows = [("90-119m", 1, 1)]
            return SimpleNamespace(
                result_rows=rows, first_row=rows[0], first_item=lambda: rows[0][0]
            )

        if "GROUP BY episode_hour" in normalized:
            rows = [(11, 2, 1, 1, 0)]
            return SimpleNamespace(
                result_rows=rows, first_row=rows[0], first_item=lambda: rows[0][0]
            )

        if "GROUP BY team_id" in normalized:
            rows = [("team_platform", 5, 6.2)]
            return SimpleNamespace(
                result_rows=rows, first_row=rows[0], first_item=lambda: rows[0][0]
            )

        if "SELECT developer_id, any(team_id)" in normalized:
            rows = [("dev_001", "team_platform", 180.0, 2, 1)]
            return SimpleNamespace(
                result_rows=rows, first_row=rows[0], first_item=lambda: rows[0][0]
            )

        if "SELECT developer_id, count()" in normalized:
            rows = [("dev_001", 2)]
            return SimpleNamespace(
                result_rows=rows, first_row=rows[0], first_item=lambda: rows[0][0]
            )

        if "SELECT event_id, event_time, source" in normalized:
            rows = [
                (
                    "evt_1",
                    datetime(2026, 12, 1, 9, 0, tzinfo=UTC),
                    "ide",
                    "ide_active",
                    180.0,
                    0,
                    "{}",
                )
            ]
            return SimpleNamespace(
                result_rows=rows, first_row=rows[0], first_item=lambda: rows[0][0]
            )

        return SimpleNamespace(result_rows=[], first_row=None, first_item=lambda: None)

    def close(self) -> None:
        return None


def _client_with_fake_db() -> tuple[TestClient, FakeClickHouseClient]:
    app = create_app()
    fake = FakeClickHouseClient()
    app.dependency_overrides[get_db_client] = lambda: fake
    return TestClient(app), fake


def test_overview_uses_parameterized_queries() -> None:
    client, fake = _client_with_fake_db()
    resp = client.get(
        "/api/v1/overview?start_date=2026-12-01&end_date=2026-12-14&team_id=team_platform"
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_focus_hours"] == 10.0
    assert body["flow_ratio_pct"] == 45.0
    assert body["qualifying_flow_blocks"] == 3
    assert body["avg_recovery_minutes"] == 6.2
    # Confirm user-provided team_id is passed via parameters dict, never string-interpolated.
    for sql, params in fake.recorded_queries:
        assert "team_platform" not in sql
        if params and "team_id" in params:
            assert params["team_id"] == "team_platform"


def test_endpoints_return_valid_payloads() -> None:
    client, _ = _client_with_fake_db()
    assert client.get("/api/v1/flow-sessions?page=1&page_size=10").status_code == 200
    assert client.get("/api/v1/interruptions?source=slack").status_code == 200
    assert client.get("/api/v1/trends").status_code == 200
    assert client.get("/api/v1/teams").status_code == 200
    assert client.get("/api/v1/developers").status_code == 200
    assert client.get("/api/v1/developers/dev_001/timeline").status_code == 200


def test_invalid_date_range_returns_400() -> None:
    client, _ = _client_with_fake_db()
    resp = client.get("/api/v1/overview?start_date=2026-12-15&end_date=2026-12-01")
    assert resp.status_code == 400
    assert "start_date" in resp.json()["detail"]
