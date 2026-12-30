"""Centralized configuration for CogniStream using environment variables."""

from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or a local .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ClickHouse connection
    clickhouse_host: str = "localhost"
    clickhouse_port: int = 8123
    clickhouse_database: str = "cognistream"
    clickhouse_user: str = "cognistream_user"
    clickhouse_password: str = "change_me_local_dev"
    clickhouse_connect_timeout: int = 10
    clickhouse_send_receive_timeout: int = 30

    # FastAPI server
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: str = (
        "http://localhost:5173,http://localhost:3000,"
        "http://127.0.0.1:5173,http://127.0.0.1:3000"
    )
    log_level: str = "INFO"

    # Synthetic data generation
    cognistream_seed: int = 42
    cognistream_start_date: date = date(2026, 12, 1)
    cognistream_num_days: int = Field(default=14, ge=1, le=90)
    cognistream_data_dir: Path = Path("./data")

    # Flow-state analytics thresholds (all configurable)
    flow_idle_gap_minutes: float = Field(default=5.0, gt=0)
    flow_min_block_minutes: float = Field(default=90.0, gt=0)
    interruption_burst_window_minutes: float = Field(default=5.0, gt=0)
    recovery_max_lookahead_minutes: float = Field(default=120.0, gt=0)

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
