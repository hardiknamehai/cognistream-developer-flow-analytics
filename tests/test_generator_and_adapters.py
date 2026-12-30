"""Tests for deterministic synthetic generation and pluggable source adapters."""

from __future__ import annotations

from datetime import date

from cognistream.ingestion.adapters import (
    CICDSourceAdapter,
    GitHubSourceAdapter,
    IDESourceAdapter,
    JiraSourceAdapter,
    SlackSourceAdapter,
    extract_all_sources,
)
from cognistream.ingestion.generator import generate_synthetic_events
from cognistream.models import ALLOWED_SOURCES


def test_generator_is_deterministic() -> None:
    first = generate_synthetic_events(start_date=date(2026, 12, 1), num_days=5, seed=42)
    second = generate_synthetic_events(start_date=date(2026, 12, 1), num_days=5, seed=42)
    assert len(first) > 0
    assert first == second


def test_generator_produces_unique_event_ids_and_valid_sources() -> None:
    events = generate_synthetic_events(start_date=date(2026, 12, 1), num_days=7, seed=42)
    ids = [ev["event_id"] for ev in events]
    assert len(ids) == len(set(ids))
    assert {ev["source"] for ev in events}.issubset(ALLOWED_SOURCES)


def test_source_adapters_filter_to_their_own_source() -> None:
    adapters = [
        IDESourceAdapter(seed=42),
        GitHubSourceAdapter(seed=42),
        SlackSourceAdapter(seed=42),
        JiraSourceAdapter(seed=42),
        CICDSourceAdapter(seed=42),
    ]
    for adapter in adapters:
        events = adapter.fetch_events(start_date=date(2026, 12, 1), num_days=3)
        assert len(events) > 0
        assert all(ev["source"] == adapter.source_name for ev in events)


def test_extract_all_sources_matches_generator_count() -> None:
    direct = generate_synthetic_events(start_date=date(2026, 12, 1), num_days=3, seed=99)
    via_adapters = extract_all_sources(start_date=date(2026, 12, 1), num_days=3, seed=99)
    assert len(via_adapters) == len(direct)
