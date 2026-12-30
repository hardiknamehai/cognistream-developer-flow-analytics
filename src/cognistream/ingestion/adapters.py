"""Pluggable source adapters separating extraction from synthetic generators.

Each adapter implements the ``SourceAdapter`` interface so synthetic generators
can be swapped for real GitHub, Slack, Jira, ActivityWatch, or CI/CD APIs
without modifying downstream Airflow, Polars, or ClickHouse layers.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date, datetime
from typing import Any

from cognistream.ingestion.generator import generate_synthetic_events
from cognistream.models import EventSource


class SourceAdapter(ABC):
    """Abstract base class for developer telemetry source adapters."""

    source_name: str

    @abstractmethod
    def fetch_events(
        self,
        *,
        start_date: date,
        num_days: int,
        ingested_at: datetime | None = None,
    ) -> list[dict[str, Any]]:
        """Extract raw event dictionaries for the requested date window."""


class SyntheticFilteredAdapter(SourceAdapter):
    """Base adapter backed by the deterministic synthetic event generator."""

    def __init__(self, source_name: str, seed: int = 42) -> None:
        self.source_name = source_name
        self.seed = seed

    def fetch_events(
        self,
        *,
        start_date: date,
        num_days: int,
        ingested_at: datetime | None = None,
    ) -> list[dict[str, Any]]:
        events = generate_synthetic_events(
            start_date=start_date,
            num_days=num_days,
            seed=self.seed,
            ingested_at=ingested_at,
        )
        return [event for event in events if event.get("source") == self.source_name]


class GitHubSourceAdapter(SyntheticFilteredAdapter):
    """Synthetic GitHub adapter (commits, PR openings, review requests)."""

    def __init__(self, seed: int = 42) -> None:
        super().__init__(EventSource.GITHUB.value, seed=seed)


class SlackSourceAdapter(SyntheticFilteredAdapter):
    """Synthetic Slack adapter (mentions, DMs, muted channel messages)."""

    def __init__(self, seed: int = 42) -> None:
        super().__init__(EventSource.SLACK.value, seed=seed)


class JiraSourceAdapter(SyntheticFilteredAdapter):
    """Synthetic Jira adapter (issue updates, ticket assignments)."""

    def __init__(self, seed: int = 42) -> None:
        super().__init__(EventSource.JIRA.value, seed=seed)


class IDESourceAdapter(SyntheticFilteredAdapter):
    """Synthetic VS Code / ActivityWatch adapter (active and idle intervals)."""

    def __init__(self, seed: int = 42) -> None:
        super().__init__(EventSource.IDE.value, seed=seed)


class CICDSourceAdapter(SyntheticFilteredAdapter):
    """Synthetic CI/CD adapter (build failures, deploy alerts, green builds)."""

    def __init__(self, seed: int = 42) -> None:
        super().__init__(EventSource.CICD.value, seed=seed)


def build_default_adapters(seed: int = 42) -> list[SourceAdapter]:
    """Return the default list of synthetic source adapters."""
    return [
        IDESourceAdapter(seed=seed),
        GitHubSourceAdapter(seed=seed),
        SlackSourceAdapter(seed=seed),
        JiraSourceAdapter(seed=seed),
        CICDSourceAdapter(seed=seed),
    ]


def extract_all_sources(
    *,
    start_date: date,
    num_days: int,
    seed: int = 42,
    ingested_at: datetime | None = None,
    adapters: list[SourceAdapter] | None = None,
) -> list[dict[str, Any]]:
    """Extract events across all configured source adapters."""
    active_adapters = adapters if adapters is not None else build_default_adapters(seed=seed)
    extracted: list[dict[str, Any]] = []
    for adapter in active_adapters:
        extracted.extend(
            adapter.fetch_events(
                start_date=start_date,
                num_days=num_days,
                ingested_at=ingested_at,
            )
        )
    return extracted
