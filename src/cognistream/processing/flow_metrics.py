"""Flow-state and interruption episode calculations built on Python and Polars.

Key design guarantees:
1. Overlapping IDE intervals are merged before summing active time so observed
   focus seconds are never double-counted.
2. Total focus time sums *observed* IDE-active durations rather than wall-clock
   gaps between timestamps.
3. Repeated interruptive notifications inside ``burst_window_minutes`` are
   grouped into a single interruption episode.
4. A qualifying uninterrupted flow block must contain at least
   ``min_flow_block_minutes`` (default 90 min) of observed IDE-active time with
   no qualifying interruption occurring inside that segment.
5. When no subsequent IDE-active event is observed after an interruption,
   recovery time stays ``None`` (null) — it is never fabricated.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import polars as pl

from cognistream.models import EventType, FlowConfig

FLOW_SESSIONS_SCHEMA: dict[str, pl.DataType] = {
    "session_id": pl.Utf8,
    "developer_id": pl.Utf8,
    "team_id": pl.Utf8,
    "session_date": pl.Date,
    "session_start": pl.Datetime("ms", time_zone="UTC"),
    "session_end": pl.Datetime("ms", time_zone="UTC"),
    "active_seconds": pl.Float64,
    "active_minutes": pl.Float64,
    "wall_span_minutes": pl.Float64,
    "event_count": pl.UInt32,
    "interruption_count": pl.UInt32,
    "is_interrupted": pl.UInt8,
    "is_flow_block": pl.UInt8,
    "flow_block_count": pl.UInt32,
    "flow_minutes": pl.Float64,
    "longest_uninterrupted_minutes": pl.Float64,
    "segment_count": pl.UInt32,
    "idle_gap_threshold_min": pl.Float64,
    "flow_min_block_min": pl.Float64,
    "computed_at": pl.Datetime("ms", time_zone="UTC"),
}

INTERRUPTION_EPISODES_SCHEMA: dict[str, pl.DataType] = {
    "episode_id": pl.Utf8,
    "developer_id": pl.Utf8,
    "team_id": pl.Utf8,
    "episode_date": pl.Date,
    "episode_hour": pl.UInt8,
    "primary_source": pl.Utf8,
    "primary_event_type": pl.Utf8,
    "episode_start": pl.Datetime("ms", time_zone="UTC"),
    "episode_end": pl.Datetime("ms", time_zone="UTC"),
    "alert_count": pl.UInt32,
    "interrupted_session_id": pl.Utf8,
    "occurred_during_focus": pl.UInt8,
    "next_ide_event_time": pl.Datetime("ms", time_zone="UTC"),
    "recovery_seconds": pl.Float64,
    "recovery_minutes": pl.Float64,
    "has_observed_recovery": pl.UInt8,
    "burst_window_min": pl.Float64,
    "computed_at": pl.Datetime("ms", time_zone="UTC"),
}


@dataclass(frozen=True)
class ActiveInterval:
    """Single observed IDE-active time interval."""

    start: datetime
    end: datetime


@dataclass(frozen=True)
class FocusSessionWindow:
    """Merged macro IDE focus session containing non-overlapping active intervals."""

    session_id: str
    developer_id: str
    team_id: str
    intervals: list[ActiveInterval]
    event_count: int

    @property
    def start(self) -> datetime:
        return self.intervals[0].start

    @property
    def end(self) -> datetime:
        return self.intervals[-1].end


def _stable_id(prefix: str, *parts: str) -> str:
    digest = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:16]
    return f"{prefix}_{digest}"


def _normalize_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _merge_overlapping_intervals(intervals: list[ActiveInterval]) -> list[ActiveInterval]:
    """Union overlapping/touching intervals so active time is never double-counted."""
    if not intervals:
        return []
    ordered = sorted(intervals, key=lambda iv: (iv.start, iv.end))
    merged = [ordered[0]]
    for current in ordered[1:]:
        prev = merged[-1]
        if current.start <= prev.end:
            if current.end > prev.end:
                merged[-1] = ActiveInterval(start=prev.start, end=current.end)
        else:
            merged.append(current)
    return merged


def _build_focus_session_windows(
    ide_rows: list[dict[str, Any]],
    idle_gap_minutes: float,
) -> list[FocusSessionWindow]:
    """Group a developer's IDE-active rows into macro focus sessions using idle-gap threshold."""
    if not ide_rows:
        return []

    gap_threshold = timedelta(minutes=idle_gap_minutes)
    ordered = sorted(ide_rows, key=lambda row: (_normalize_utc(row["event_time"]), row["event_id"]))

    groups: list[tuple[list[ActiveInterval], int, str]] = []
    current_intervals: list[ActiveInterval] = []
    current_end: datetime | None = None
    current_count = 0
    current_team = ""

    for row in ordered:
        start = _normalize_utc(row["event_time"])
        duration_sec = max(0.0, float(row.get("duration_seconds") or 0.0))
        end = start + timedelta(seconds=duration_sec)
        team_id = str(row["team_id"])

        if current_end is None:
            current_intervals = [ActiveInterval(start=start, end=end)]
            current_end = end
            current_count = 1
            current_team = team_id
            continue

        if start - current_end <= gap_threshold:
            current_intervals.append(ActiveInterval(start=start, end=end))
            if end > current_end:
                current_end = end
            current_count += 1
        else:
            merged_ivs = _merge_overlapping_intervals(current_intervals)
            groups.append((merged_ivs, current_count, current_team))
            current_intervals = [ActiveInterval(start=start, end=end)]
            current_end = end
            current_count = 1
            current_team = team_id

    if current_intervals:
        merged_ivs = _merge_overlapping_intervals(current_intervals)
        groups.append((merged_ivs, current_count, current_team))

    developer_id = str(ordered[0]["developer_id"])
    windows: list[FocusSessionWindow] = []
    for intervals, ev_count, team_id in groups:
        session_id = _stable_id("fs", developer_id, intervals[0].start.isoformat())
        windows.append(
            FocusSessionWindow(
                session_id=session_id,
                developer_id=developer_id,
                team_id=team_id,
                intervals=intervals,
                event_count=ev_count,
            )
        )
    return windows


def _group_interruption_episodes(
    int_rows: list[dict[str, Any]],
    burst_window_minutes: float,
) -> list[dict[str, Any]]:
    """Cluster nearby qualifying interruptions into independent interruption episodes."""
    if not int_rows:
        return []

    burst_window = timedelta(minutes=burst_window_minutes)
    ordered = sorted(int_rows, key=lambda row: (_normalize_utc(row["event_time"]), row["event_id"]))

    episodes: list[dict[str, Any]] = []
    current: list[dict[str, Any]] = [ordered[0]]

    for row in ordered[1:]:
        prev_time = _normalize_utc(current[-1]["event_time"])
        curr_time = _normalize_utc(row["event_time"])
        if curr_time - prev_time <= burst_window:
            current.append(row)
        else:
            episodes.append(_summarize_episode_cluster(current))
            current = [row]

    episodes.append(_summarize_episode_cluster(current))
    return episodes


def _summarize_episode_cluster(cluster: list[dict[str, Any]]) -> dict[str, Any]:
    first = cluster[0]
    last = cluster[-1]
    ep_start = _normalize_utc(first["event_time"])
    ep_end = _normalize_utc(last["event_time"])
    developer_id = str(first["developer_id"])
    episode_id = _stable_id("ep", developer_id, ep_start.isoformat())
    return {
        "episode_id": episode_id,
        "developer_id": developer_id,
        "team_id": str(first["team_id"]),
        "episode_date": ep_start.date(),
        "episode_hour": ep_start.hour,
        "primary_source": str(first["source"]),
        "primary_event_type": str(first["event_type"]),
        "episode_start": ep_start,
        "episode_end": ep_end,
        "alert_count": len(cluster),
    }


def _split_intervals_at_interruptions(
    intervals: list[ActiveInterval],
    cuts: list[datetime],
) -> list[float]:
    """Split non-overlapping active intervals at interruption timestamps.

    Returns a list of observed active durations (in seconds) for each uninterrupted
    segment, ensuring intervals straddling a cut are clipped rather than lost.
    """
    if not cuts:
        total_sec = sum((iv.end - iv.start).total_seconds() for iv in intervals)
        return [total_sec]

    ordered_cuts = sorted(cuts)
    segment_seconds: list[float] = [0.0 for _ in range(len(ordered_cuts) + 1)]

    for interval in intervals:
        piece_start = interval.start
        seg_idx = 0
        while seg_idx < len(ordered_cuts) and ordered_cuts[seg_idx] <= piece_start:
            seg_idx += 1

        while piece_start < interval.end and seg_idx < len(ordered_cuts):
            cut = ordered_cuts[seg_idx]
            if cut >= interval.end:
                break
            segment_seconds[seg_idx] += (cut - piece_start).total_seconds()
            piece_start = cut
            seg_idx += 1

        if piece_start < interval.end:
            segment_seconds[seg_idx] += (interval.end - piece_start).total_seconds()

    return segment_seconds


def _find_next_ide_start(
    ide_starts: list[datetime],
    after_time: datetime,
    max_lookahead: timedelta,
) -> datetime | None:
    """Return the first IDE-active event start strictly after ``after_time`` within lookahead."""
    for start in ide_starts:
        if start > after_time:
            if start - after_time <= max_lookahead:
                return start
            return None
    return None


def compute_flow_and_interruptions(
    events_df: pl.DataFrame,
    *,
    config: FlowConfig | None = None,
    computed_at: datetime | None = None,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Compute ``flow_sessions`` and ``interruption_episodes`` Polars DataFrames.

    Accepts a normalized events DataFrame produced by
    :func:`cognistream.processing.transform.build_events_dataframe`.
    """
    cfg = config or FlowConfig()
    stamp = _normalize_utc(computed_at or datetime.now(UTC))

    if events_df.is_empty():
        return (
            pl.DataFrame(schema=FLOW_SESSIONS_SCHEMA),
            pl.DataFrame(schema=INTERRUPTION_EPISODES_SCHEMA),
        )

    session_records: list[dict[str, Any]] = []
    episode_records: list[dict[str, Any]] = []
    max_lookahead = timedelta(minutes=cfg.recovery_max_lookahead_minutes)

    developers = sorted(events_df.get_column("developer_id").unique().to_list())
    for developer_id in developers:
        dev_df = events_df.filter(pl.col("developer_id") == developer_id)

        ide_rows = dev_df.filter(pl.col("event_type") == EventType.IDE_ACTIVE.value).to_dicts()
        int_rows = dev_df.filter(pl.col("is_interruptive")).to_dicts()

        windows = _build_focus_session_windows(ide_rows, cfg.idle_gap_minutes)
        episodes = _group_interruption_episodes(int_rows, cfg.burst_window_minutes)
        ide_starts = sorted(_normalize_utc(row["event_time"]) for row in ide_rows)

        # Match interruption episodes to the focus session window containing episode_start.
        session_cuts: dict[str, list[datetime]] = {w.session_id: [] for w in windows}
        for ep in episodes:
            ep_start = ep["episode_start"]
            ep_end = ep["episode_end"]
            matched_session_id = ""
            for win in windows:
                if win.start < ep_start < win.end:
                    matched_session_id = win.session_id
                    session_cuts[win.session_id].append(ep_start)
                    break

            next_ide = _find_next_ide_start(ide_starts, ep_end, max_lookahead)
            if next_ide is not None:
                recovery_sec: float | None = round((next_ide - ep_end).total_seconds(), 2)
                recovery_min: float | None = round(recovery_sec / 60.0, 2)
                has_recovery = 1
            else:
                recovery_sec = None
                recovery_min = None
                has_recovery = 0

            episode_records.append(
                {
                    **ep,
                    "interrupted_session_id": matched_session_id,
                    "occurred_during_focus": 1 if matched_session_id else 0,
                    "next_ide_event_time": next_ide,
                    "recovery_seconds": recovery_sec,
                    "recovery_minutes": recovery_min,
                    "has_observed_recovery": has_recovery,
                    "burst_window_min": cfg.burst_window_minutes,
                    "computed_at": stamp,
                }
            )

        for win in windows:
            cuts = session_cuts[win.session_id]
            active_seconds = sum((iv.end - iv.start).total_seconds() for iv in win.intervals)
            active_minutes = active_seconds / 60.0
            wall_span_minutes = max(0.0, (win.end - win.start).total_seconds() / 60.0)

            segment_seconds = _split_intervals_at_interruptions(win.intervals, cuts)
            segment_minutes = [sec / 60.0 for sec in segment_seconds]
            qualifying_segments = [
                mins for mins in segment_minutes if mins >= cfg.min_flow_block_minutes
            ]
            flow_minutes = sum(qualifying_segments)
            longest_uninterrupted = max(segment_minutes) if segment_minutes else 0.0

            session_records.append(
                {
                    "session_id": win.session_id,
                    "developer_id": win.developer_id,
                    "team_id": win.team_id,
                    "session_date": win.start.date(),
                    "session_start": win.start,
                    "session_end": win.end,
                    "active_seconds": round(active_seconds, 2),
                    "active_minutes": round(active_minutes, 2),
                    "wall_span_minutes": round(wall_span_minutes, 2),
                    "event_count": win.event_count,
                    "interruption_count": len(cuts),
                    "is_interrupted": 1 if cuts else 0,
                    "is_flow_block": 1 if qualifying_segments else 0,
                    "flow_block_count": len(qualifying_segments),
                    "flow_minutes": round(flow_minutes, 2),
                    "longest_uninterrupted_minutes": round(longest_uninterrupted, 2),
                    "segment_count": len(segment_minutes),
                    "idle_gap_threshold_min": cfg.idle_gap_minutes,
                    "flow_min_block_min": cfg.min_flow_block_minutes,
                    "computed_at": stamp,
                }
            )

    sessions_df = (
        pl.DataFrame(session_records, schema=FLOW_SESSIONS_SCHEMA).sort(
            ["team_id", "developer_id", "session_start", "session_id"]
        )
        if session_records
        else pl.DataFrame(schema=FLOW_SESSIONS_SCHEMA)
    )
    episodes_df = (
        pl.DataFrame(episode_records, schema=INTERRUPTION_EPISODES_SCHEMA).sort(
            ["team_id", "primary_source", "developer_id", "episode_start", "episode_id"]
        )
        if episode_records
        else pl.DataFrame(schema=INTERRUPTION_EPISODES_SCHEMA)
    )
    return sessions_df, episodes_df


def summarize_metrics(
    sessions_df: pl.DataFrame,
    episodes_df: pl.DataFrame,
) -> dict[str, Any]:
    """Compute top-level KPI metrics safely handling empty frames and zero denominators."""
    total_active_minutes = (
        float(sessions_df.get_column("active_minutes").sum() or 0.0)
        if not sessions_df.is_empty()
        else 0.0
    )
    total_flow_minutes = (
        float(sessions_df.get_column("flow_minutes").sum() or 0.0)
        if not sessions_df.is_empty()
        else 0.0
    )
    qualifying_flow_blocks = (
        int(sessions_df.get_column("flow_block_count").sum() or 0)
        if not sessions_df.is_empty()
        else 0
    )
    total_sessions = sessions_df.height
    interrupted_sessions = (
        int(sessions_df.filter(pl.col("is_interrupted") == 1).height)
        if not sessions_df.is_empty()
        else 0
    )

    total_focus_hours = total_active_minutes / 60.0
    flow_ratio_pct = (
        (total_flow_minutes / total_active_minutes) * 100.0 if total_active_minutes > 0 else 0.0
    )

    episode_count = episodes_df.height
    raw_alert_count = (
        int(episodes_df.get_column("alert_count").sum() or 0) if not episodes_df.is_empty() else 0
    )
    interruptions_per_hour = episode_count / total_focus_hours if total_focus_hours > 0 else 0.0

    recovered_df = (
        episodes_df.filter(pl.col("has_observed_recovery") == 1)
        if not episodes_df.is_empty()
        else episodes_df
    )
    if not recovered_df.is_empty():
        avg_recovery_min: float | None = round(
            float(recovered_df.get_column("recovery_minutes").mean() or 0.0), 2
        )
        median_recovery_min: float | None = round(
            float(recovered_df.get_column("recovery_minutes").median() or 0.0), 2
        )
    else:
        avg_recovery_min = None
        median_recovery_min = None

    return {
        "total_focus_hours": round(total_focus_hours, 2),
        "total_active_minutes": round(total_active_minutes, 2),
        "flow_minutes": round(total_flow_minutes, 2),
        "qualifying_flow_blocks": qualifying_flow_blocks,
        "total_sessions": total_sessions,
        "interrupted_sessions": interrupted_sessions,
        "uninterrupted_sessions": total_sessions - interrupted_sessions,
        "flow_ratio_pct": round(flow_ratio_pct, 2),
        "interruption_episodes": episode_count,
        "raw_alert_count": raw_alert_count,
        "interruptions_per_focus_hour": round(interruptions_per_hour, 2),
        "avg_recovery_minutes": avg_recovery_min,
        "median_recovery_minutes": median_recovery_min,
        "observed_recovery_count": recovered_df.height,
        "unobserved_recovery_count": episode_count - recovered_df.height,
    }
