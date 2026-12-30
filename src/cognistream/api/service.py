"""Parameterized ClickHouse analytical query service for the FastAPI layer."""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from clickhouse_connect.driver.client import Client

from cognistream.api.schemas import (
    AppliedFilters,
    DailyTrendItem,
    DeveloperOption,
    DevelopersResponse,
    DeveloperTimelineResponse,
    DurationBucketItem,
    FlowSessionItem,
    FlowSessionsResponse,
    HourlyInterruptionItem,
    InterruptionEpisodeItem,
    InterruptionsResponse,
    OverviewResponse,
    SourceBreakdownItem,
    TeamMetricsItem,
    TeamsResponse,
    ThresholdConfig,
    TimelineEventItem,
    TrendsResponse,
)
from cognistream.config import Settings

_SAFE_DB_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class AnalyticsService:
    """Executes safe, parameterized analytical queries against ClickHouse."""

    def __init__(self, client: Client, settings: Settings) -> None:
        if not _SAFE_DB_RE.match(settings.clickhouse_database):
            raise ValueError(f"Unsafe ClickHouse database name: {settings.clickhouse_database!r}")
        self.client = client
        self.settings = settings
        self.db = settings.clickhouse_database

    def _build_where(
        self,
        *,
        date_column: str,
        start_date: date | None,
        end_date: date | None,
        team_id: str | None,
        developer_id: str | None,
        source: str | None = None,
        source_column: str = "primary_source",
    ) -> tuple[str, dict[str, Any]]:
        clauses: list[str] = ["1 = 1"]
        params: dict[str, Any] = {}

        if start_date is not None:
            clauses.append(f"{date_column} >= {{start_date:Date}}")
            params["start_date"] = start_date
        if end_date is not None:
            clauses.append(f"{date_column} <= {{end_date:Date}}")
            params["end_date"] = end_date
        if team_id:
            clauses.append("team_id = {team_id:String}")
            params["team_id"] = team_id.strip().lower()
        if developer_id:
            clauses.append("developer_id = {developer_id:String}")
            params["developer_id"] = developer_id.strip()
        if source:
            clauses.append(f"{source_column} = {{source:String}}")
            params["source"] = source.strip().lower()

        return " AND ".join(clauses), params

    def _thresholds(self) -> ThresholdConfig:
        return ThresholdConfig(
            idle_gap_minutes=self.settings.flow_idle_gap_minutes,
            min_flow_block_minutes=self.settings.flow_min_block_minutes,
            burst_window_minutes=self.settings.interruption_burst_window_minutes,
            recovery_max_lookahead_minutes=self.settings.recovery_max_lookahead_minutes,
        )

    @staticmethod
    def _round_opt(val: Any) -> float | None:
        if val is None:
            return None
        num = float(val)
        if num != num:  # NaN guard for ClickHouse avgIf on empty filtered sets
            return None
        return round(num, 2)

    def get_overview(
        self,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        team_id: str | None = None,
        developer_id: str | None = None,
    ) -> OverviewResponse:
        s_where, s_params = self._build_where(
            date_column="session_date",
            start_date=start_date,
            end_date=end_date,
            team_id=team_id,
            developer_id=developer_id,
        )
        e_where, e_params = self._build_where(
            date_column="episode_date",
            start_date=start_date,
            end_date=end_date,
            team_id=team_id,
            developer_id=developer_id,
        )

        sess_row = self.client.query(
            f"""
            SELECT
                coalesce(sum(active_minutes), 0.0),
                coalesce(sum(flow_minutes), 0.0),
                coalesce(sum(flow_block_count), 0),
                count(),
                countIf(is_interrupted = 1)
            FROM `{self.db}`.flow_sessions FINAL
            WHERE {s_where}
            """,
            parameters=s_params,
        ).first_row

        ep_row = self.client.query(
            f"""
            SELECT
                count(),
                coalesce(sum(alert_count), 0),
                avgIf(recovery_minutes, has_observed_recovery = 1),
                quantileIf(0.5)(recovery_minutes, has_observed_recovery = 1),
                countIf(has_observed_recovery = 1)
            FROM `{self.db}`.interruption_episodes FINAL
            WHERE {e_where}
            """,
            parameters=e_params,
        ).first_row

        total_active_min = float(sess_row[0] or 0.0)
        flow_min = float(sess_row[1] or 0.0)
        flow_blocks = int(sess_row[2] or 0)
        total_sessions = int(sess_row[3] or 0)
        interrupted_sessions = int(sess_row[4] or 0)

        focus_hours = total_active_min / 60.0
        flow_ratio = (flow_min / total_active_min * 100.0) if total_active_min > 0 else 0.0

        ep_count = int(ep_row[0] or 0)
        raw_alerts = int(ep_row[1] or 0)
        avg_rec = self._round_opt(ep_row[2])
        med_rec = self._round_opt(ep_row[3])
        obs_rec = int(ep_row[4] or 0)
        int_per_hour = (ep_count / focus_hours) if focus_hours > 0 else 0.0

        return OverviewResponse(
            filters=AppliedFilters(
                start_date=start_date,
                end_date=end_date,
                team_id=team_id,
                developer_id=developer_id,
            ),
            thresholds=self._thresholds(),
            total_focus_hours=round(focus_hours, 2),
            total_active_minutes=round(total_active_min, 2),
            flow_minutes=round(flow_min, 2),
            qualifying_flow_blocks=flow_blocks,
            total_sessions=total_sessions,
            interrupted_sessions=interrupted_sessions,
            uninterrupted_sessions=total_sessions - interrupted_sessions,
            flow_ratio_pct=round(flow_ratio, 2),
            interruption_episodes=ep_count,
            raw_alert_count=raw_alerts,
            interruptions_per_focus_hour=round(int_per_hour, 2),
            avg_recovery_minutes=avg_rec,
            median_recovery_minutes=med_rec,
            observed_recovery_count=obs_rec,
            unobserved_recovery_count=ep_count - obs_rec,
        )

    def get_flow_sessions(
        self,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        team_id: str | None = None,
        developer_id: str | None = None,
        only_flow_blocks: bool = False,
        page: int = 1,
        page_size: int = 50,
    ) -> FlowSessionsResponse:
        where_sql, params = self._build_where(
            date_column="session_date",
            start_date=start_date,
            end_date=end_date,
            team_id=team_id,
            developer_id=developer_id,
        )
        if only_flow_blocks:
            where_sql += " AND is_flow_block = 1"

        total = int(
            self.client.query(
                f"SELECT count() FROM `{self.db}`.flow_sessions FINAL WHERE {where_sql}",
                parameters=params,
            ).first_item()
            or 0
        )

        offset = (page - 1) * page_size
        query_params = {**params, "limit": page_size, "offset": offset}
        rows = self.client.query(
            f"""
            SELECT
                session_id, developer_id, team_id, session_date,
                session_start, session_end, active_minutes, wall_span_minutes,
                event_count, interruption_count, is_interrupted, is_flow_block,
                flow_block_count, flow_minutes, longest_uninterrupted_minutes,
                segment_count
            FROM `{self.db}`.flow_sessions FINAL
            WHERE {where_sql}
            ORDER BY session_start DESC, session_id ASC
            LIMIT {{limit:UInt32}} OFFSET {{offset:UInt32}}
            """,
            parameters=query_params,
        ).result_rows

        items = [
            FlowSessionItem(
                session_id=row[0],
                developer_id=row[1],
                team_id=row[2],
                session_date=row[3],
                session_start=row[4],
                session_end=row[5],
                active_minutes=round(float(row[6]), 2),
                wall_span_minutes=round(float(row[7]), 2),
                event_count=int(row[8]),
                interruption_count=int(row[9]),
                is_interrupted=bool(row[10]),
                is_flow_block=bool(row[11]),
                flow_block_count=int(row[12]),
                flow_minutes=round(float(row[13]), 2),
                longest_uninterrupted_minutes=round(float(row[14]), 2),
                segment_count=int(row[15]),
            )
            for row in rows
        ]

        return FlowSessionsResponse(
            filters=AppliedFilters(
                start_date=start_date,
                end_date=end_date,
                team_id=team_id,
                developer_id=developer_id,
            ),
            page=page,
            page_size=page_size,
            total=total,
            items=items,
        )

    def get_interruptions(
        self,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        team_id: str | None = None,
        developer_id: str | None = None,
        source: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> InterruptionsResponse:
        where_sql, params = self._build_where(
            date_column="episode_date",
            start_date=start_date,
            end_date=end_date,
            team_id=team_id,
            developer_id=developer_id,
            source=source,
        )

        total = int(
            self.client.query(
                f"SELECT count() FROM `{self.db}`.interruption_episodes FINAL WHERE {where_sql}",
                parameters=params,
            ).first_item()
            or 0
        )

        source_rows = self.client.query(
            f"""
            SELECT
                primary_source,
                count(),
                coalesce(sum(alert_count), 0),
                countIf(occurred_during_focus = 1),
                avgIf(recovery_minutes, has_observed_recovery = 1),
                quantileIf(0.5)(recovery_minutes, has_observed_recovery = 1)
            FROM `{self.db}`.interruption_episodes FINAL
            WHERE {where_sql}
            GROUP BY primary_source
            ORDER BY count() DESC, primary_source ASC
            """,
            parameters=params,
        ).result_rows

        by_source = [
            SourceBreakdownItem(
                source=row[0],
                episode_count=int(row[1]),
                raw_alert_count=int(row[2]),
                during_focus_count=int(row[3]),
                avg_recovery_minutes=self._round_opt(row[4]),
                median_recovery_minutes=self._round_opt(row[5]),
            )
            for row in source_rows
        ]

        offset = (page - 1) * page_size
        query_params = {**params, "limit": page_size, "offset": offset}
        rows = self.client.query(
            f"""
            SELECT
                episode_id, developer_id, team_id, episode_date, episode_hour,
                primary_source, primary_event_type, episode_start, episode_end,
                alert_count, interrupted_session_id, occurred_during_focus,
                next_ide_event_time, recovery_minutes, has_observed_recovery
            FROM `{self.db}`.interruption_episodes FINAL
            WHERE {where_sql}
            ORDER BY episode_start DESC, episode_id ASC
            LIMIT {{limit:UInt32}} OFFSET {{offset:UInt32}}
            """,
            parameters=query_params,
        ).result_rows

        items = [
            InterruptionEpisodeItem(
                episode_id=row[0],
                developer_id=row[1],
                team_id=row[2],
                episode_date=row[3],
                episode_hour=int(row[4]),
                primary_source=row[5],
                primary_event_type=row[6],
                episode_start=row[7],
                episode_end=row[8],
                alert_count=int(row[9]),
                interrupted_session_id=row[10],
                occurred_during_focus=bool(row[11]),
                next_ide_event_time=row[12],
                recovery_minutes=self._round_opt(row[13]),
                has_observed_recovery=bool(row[14]),
            )
            for row in rows
        ]

        return InterruptionsResponse(
            filters=AppliedFilters(
                start_date=start_date,
                end_date=end_date,
                team_id=team_id,
                developer_id=developer_id,
                source=source,
            ),
            page=page,
            page_size=page_size,
            total=total,
            by_source=by_source,
            items=items,
        )

    def get_trends(
        self,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        team_id: str | None = None,
        developer_id: str | None = None,
        source: str | None = None,
    ) -> TrendsResponse:
        s_where, s_params = self._build_where(
            date_column="session_date",
            start_date=start_date,
            end_date=end_date,
            team_id=team_id,
            developer_id=developer_id,
        )
        e_where, e_params = self._build_where(
            date_column="episode_date",
            start_date=start_date,
            end_date=end_date,
            team_id=team_id,
            developer_id=developer_id,
            source=source,
        )

        daily_sess = self.client.query(
            f"""
            SELECT
                session_date,
                coalesce(sum(active_minutes), 0.0),
                coalesce(sum(flow_minutes), 0.0),
                count(),
                countIf(is_interrupted = 0),
                countIf(is_interrupted = 1),
                coalesce(sum(flow_block_count), 0)
            FROM `{self.db}`.flow_sessions FINAL
            WHERE {s_where}
            GROUP BY session_date
            ORDER BY session_date ASC
            """,
            parameters=s_params,
        ).result_rows

        daily_ep = self.client.query(
            f"""
            SELECT
                episode_date,
                count(),
                countIf(primary_source = 'slack'),
                countIf(primary_source = 'cicd'),
                countIf(primary_source NOT IN ('slack', 'cicd'))
            FROM `{self.db}`.interruption_episodes FINAL
            WHERE {e_where}
            GROUP BY episode_date
            ORDER BY episode_date ASC
            """,
            parameters=e_params,
        ).result_rows

        daily_map: dict[date, dict[str, Any]] = {}
        for row in daily_sess:
            d: date = row[0]
            active_m = float(row[1] or 0.0)
            flow_m = float(row[2] or 0.0)
            daily_map[d] = {
                "day": d,
                "focus_hours": round(active_m / 60.0, 2),
                "flow_hours": round(flow_m / 60.0, 2),
                "flow_ratio_pct": round((flow_m / active_m * 100.0) if active_m > 0 else 0.0, 2),
                "total_sessions": int(row[3] or 0),
                "uninterrupted_sessions": int(row[4] or 0),
                "interrupted_sessions": int(row[5] or 0),
                "qualifying_flow_blocks": int(row[6] or 0),
                "interruption_episodes": 0,
                "slack_episodes": 0,
                "cicd_episodes": 0,
                "other_episodes": 0,
            }

        for row in daily_ep:
            d = row[0]
            entry = daily_map.setdefault(
                d,
                {
                    "day": d,
                    "focus_hours": 0.0,
                    "flow_hours": 0.0,
                    "flow_ratio_pct": 0.0,
                    "total_sessions": 0,
                    "uninterrupted_sessions": 0,
                    "interrupted_sessions": 0,
                    "qualifying_flow_blocks": 0,
                    "interruption_episodes": 0,
                    "slack_episodes": 0,
                    "cicd_episodes": 0,
                    "other_episodes": 0,
                },
            )
            entry["interruption_episodes"] = int(row[1] or 0)
            entry["slack_episodes"] = int(row[2] or 0)
            entry["cicd_episodes"] = int(row[3] or 0)
            entry["other_episodes"] = int(row[4] or 0)

        daily_items = [DailyTrendItem(**daily_map[d]) for d in sorted(daily_map)]

        bucket_rows = self.client.query(
            f"""
            SELECT
                multiIf(
                    active_minutes < 30, '0-29m',
                    active_minutes < 60, '30-59m',
                    active_minutes < 90, '60-89m',
                    active_minutes < 120, '90-119m',
                    '120m+'
                ) AS bucket,
                count(),
                countIf(is_flow_block = 1)
            FROM `{self.db}`.flow_sessions FINAL
            WHERE {s_where}
            GROUP BY bucket
            """,
            parameters=s_params,
        ).result_rows
        bucket_map = {row[0]: (int(row[1]), int(row[2])) for row in bucket_rows}
        bucket_order = ["0-29m", "30-59m", "60-89m", "90-119m", "120m+"]
        duration_distribution = [
            DurationBucketItem(
                bucket=label,
                session_count=bucket_map.get(label, (0, 0))[0],
                flow_block_count=bucket_map.get(label, (0, 0))[1],
            )
            for label in bucket_order
        ]

        hourly_rows = self.client.query(
            f"""
            SELECT
                episode_hour,
                count(),
                countIf(primary_source = 'slack'),
                countIf(primary_source = 'cicd'),
                countIf(primary_source NOT IN ('slack', 'cicd'))
            FROM `{self.db}`.interruption_episodes FINAL
            WHERE {e_where}
            GROUP BY episode_hour
            ORDER BY episode_hour ASC
            """,
            parameters=e_params,
        ).result_rows
        hourly_map = {
            int(row[0]): (int(row[1]), int(row[2]), int(row[3]), int(row[4]))
            for row in hourly_rows
        }
        hourly_interruptions = [
            HourlyInterruptionItem(
                hour=h,
                label=f"{h:02d}:00",
                total_episodes=hourly_map.get(h, (0, 0, 0, 0))[0],
                slack_episodes=hourly_map.get(h, (0, 0, 0, 0))[1],
                cicd_episodes=hourly_map.get(h, (0, 0, 0, 0))[2],
                other_episodes=hourly_map.get(h, (0, 0, 0, 0))[3],
            )
            for h in range(24)
            if h in hourly_map or 8 <= h <= 19
        ]

        return TrendsResponse(
            filters=AppliedFilters(
                start_date=start_date,
                end_date=end_date,
                team_id=team_id,
                developer_id=developer_id,
                source=source,
            ),
            daily=daily_items,
            duration_distribution=duration_distribution,
            hourly_interruptions=hourly_interruptions,
        )

    def get_teams(
        self,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> TeamsResponse:
        s_where, s_params = self._build_where(
            date_column="session_date",
            start_date=start_date,
            end_date=end_date,
            team_id=None,
            developer_id=None,
        )
        e_where, e_params = self._build_where(
            date_column="episode_date",
            start_date=start_date,
            end_date=end_date,
            team_id=None,
            developer_id=None,
        )

        sess_rows = self.client.query(
            f"""
            SELECT
                team_id,
                uniqExact(developer_id),
                coalesce(sum(active_minutes), 0.0),
                coalesce(sum(flow_minutes), 0.0),
                coalesce(sum(flow_block_count), 0),
                count(),
                countIf(is_interrupted = 1)
            FROM `{self.db}`.flow_sessions FINAL
            WHERE {s_where}
            GROUP BY team_id
            ORDER BY team_id ASC
            """,
            parameters=s_params,
        ).result_rows

        ep_rows = self.client.query(
            f"""
            SELECT
                team_id,
                count(),
                avgIf(recovery_minutes, has_observed_recovery = 1)
            FROM `{self.db}`.interruption_episodes FINAL
            WHERE {e_where}
            GROUP BY team_id
            """,
            parameters=e_params,
        ).result_rows
        ep_map = {row[0]: (int(row[1]), self._round_opt(row[2])) for row in ep_rows}

        teams: list[TeamMetricsItem] = []
        for row in sess_rows:
            t_id = row[0]
            dev_count = int(row[1] or 0)
            active_min = float(row[2] or 0.0)
            flow_min = float(row[3] or 0.0)
            flow_blocks = int(row[4] or 0)
            total_sess = int(row[5] or 0)
            int_sess = int(row[6] or 0)
            focus_hours = active_min / 60.0
            ep_count, avg_rec = ep_map.get(t_id, (0, None))
            teams.append(
                TeamMetricsItem(
                    team_id=t_id,
                    developer_count=dev_count,
                    total_focus_hours=round(focus_hours, 2),
                    flow_minutes=round(flow_min, 2),
                    qualifying_flow_blocks=flow_blocks,
                    total_sessions=total_sess,
                    interrupted_sessions=int_sess,
                    uninterrupted_sessions=total_sess - int_sess,
                    flow_ratio_pct=round(
                        (flow_min / active_min * 100.0) if active_min > 0 else 0.0, 2
                    ),
                    interruption_episodes=ep_count,
                    interruptions_per_focus_hour=round(
                        (ep_count / focus_hours) if focus_hours > 0 else 0.0, 2
                    ),
                    avg_recovery_minutes=avg_rec,
                )
            )

        return TeamsResponse(
            filters=AppliedFilters(start_date=start_date, end_date=end_date),
            teams=teams,
        )

    def get_developers(
        self,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        team_id: str | None = None,
    ) -> DevelopersResponse:
        s_where, s_params = self._build_where(
            date_column="session_date",
            start_date=start_date,
            end_date=end_date,
            team_id=team_id,
            developer_id=None,
        )
        e_where, e_params = self._build_where(
            date_column="episode_date",
            start_date=start_date,
            end_date=end_date,
            team_id=team_id,
            developer_id=None,
        )

        sess_rows = self.client.query(
            f"""
            SELECT
                developer_id,
                any(team_id),
                coalesce(sum(active_minutes), 0.0),
                count(),
                coalesce(sum(flow_block_count), 0)
            FROM `{self.db}`.flow_sessions FINAL
            WHERE {s_where}
            GROUP BY developer_id
            ORDER BY developer_id ASC
            """,
            parameters=s_params,
        ).result_rows

        ep_rows = self.client.query(
            f"""
            SELECT developer_id, count()
            FROM `{self.db}`.interruption_episodes FINAL
            WHERE {e_where}
            GROUP BY developer_id
            """,
            parameters=e_params,
        ).result_rows
        ep_map = {row[0]: int(row[1]) for row in ep_rows}

        developers = [
            DeveloperOption(
                developer_id=row[0],
                team_id=row[1],
                total_focus_hours=round(float(row[2] or 0.0) / 60.0, 2),
                total_sessions=int(row[3] or 0),
                qualifying_flow_blocks=int(row[4] or 0),
                interruption_episodes=ep_map.get(row[0], 0),
            )
            for row in sess_rows
        ]
        return DevelopersResponse(developers=developers)

    def get_developer_timeline(
        self,
        *,
        developer_id: str,
        start_date: date | None = None,
        end_date: date | None = None,
        limit: int = 200,
    ) -> DeveloperTimelineResponse:
        sessions_resp = self.get_flow_sessions(
            start_date=start_date,
            end_date=end_date,
            developer_id=developer_id,
            page=1,
            page_size=200,
        )
        episodes_resp = self.get_interruptions(
            start_date=start_date,
            end_date=end_date,
            developer_id=developer_id,
            page=1,
            page_size=200,
        )

        ev_where, ev_params = self._build_where(
            date_column="toDate(event_time)",
            start_date=start_date,
            end_date=end_date,
            team_id=None,
            developer_id=developer_id,
        )
        ev_rows = self.client.query(
            f"""
            SELECT
                event_id, event_time, source, event_type,
                duration_seconds, is_interruptive, metadata
            FROM `{self.db}`.raw_developer_events FINAL
            WHERE {ev_where}
            ORDER BY event_time DESC, event_id ASC
            LIMIT {{limit:UInt32}}
            """,
            parameters={**ev_params, "limit": limit},
        ).result_rows

        events = [
            TimelineEventItem(
                event_id=row[0],
                event_time=row[1],
                source=row[2],
                event_type=row[3],
                duration_seconds=round(float(row[4] or 0.0), 2),
                is_interruptive=bool(row[5]),
                metadata=row[6],
            )
            for row in ev_rows
        ]

        team_id = (
            sessions_resp.items[0].team_id
            if sessions_resp.items
            else (episodes_resp.items[0].team_id if episodes_resp.items else None)
        )
        return DeveloperTimelineResponse(
            developer_id=developer_id,
            team_id=team_id,
            filters=AppliedFilters(
                start_date=start_date,
                end_date=end_date,
                developer_id=developer_id,
            ),
            sessions=sessions_resp.items,
            episodes=episodes_resp.items,
            events=events,
        )
