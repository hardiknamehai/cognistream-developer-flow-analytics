"""FastAPI dependencies for configuration and ClickHouse connectivity."""

from __future__ import annotations

from collections.abc import Generator

from clickhouse_connect.driver.client import Client

from cognistream.config import Settings, get_settings
from cognistream.storage.clickhouse import create_clickhouse_client


def get_app_settings() -> Settings:
    """Return centralized application settings."""
    return get_settings()


def get_db_client() -> Generator[Client, None, None]:
    """Yield a ClickHouse HTTP client for the request lifecycle."""
    settings = get_settings()
    client = create_clickhouse_client(settings)
    try:
        yield client
    finally:
        client.close()
