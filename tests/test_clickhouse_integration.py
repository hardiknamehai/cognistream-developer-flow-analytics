"""ClickHouse integration tests (run when a live ClickHouse server is available)."""

from __future__ import annotations

import pytest

from cognistream.config import get_settings
from cognistream.storage.clickhouse import check_clickhouse_health, create_clickhouse_client
from cognistream.storage.pipeline_runner import run_full_pipeline


@pytest.mark.integration
def test_clickhouse_pipeline_is_idempotent() -> None:
    settings = get_settings()
    client = create_clickhouse_client(settings, database="default")
    try:
        if not check_clickhouse_health(client):
            pytest.skip("ClickHouse is not reachable")
    finally:
        client.close()

    first = run_full_pipeline(settings, run_id="test_idem_1", dag_id="pytest_integration")
    second = run_full_pipeline(settings, run_id="test_idem_2", dag_id="pytest_integration")

    assert first["verification"]["raw_total"] == first["verification"]["unique_ids"]
    assert second["verification"]["raw_total"] == first["verification"]["raw_total"]
    assert second["verification"]["sessions_total"] == first["verification"]["sessions_total"]
    assert second["verification"]["episodes_total"] == first["verification"]["episodes_total"]
