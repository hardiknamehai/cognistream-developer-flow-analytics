-- =====================================================================
-- CogniStream Representative Analytical SQL Queries for ClickHouse
-- =====================================================================

-- 1. Executive team-level focus & flow ratio summary
SELECT
    team_id,
    round(sum(active_minutes) / 60.0, 2) AS total_focus_hours,
    sum(flow_block_count) AS qualifying_flow_blocks,
    count() AS total_sessions,
    round(
        if(
            sum(active_minutes) > 0,
            sum(flow_minutes) / sum(active_minutes) * 100.0,
            0.0
        ),
        2
    ) AS flow_ratio_pct
FROM cognistream.flow_sessions FINAL
WHERE session_date BETWEEN '2026-12-01' AND '2026-12-14'
GROUP BY team_id
ORDER BY team_id;

-- 2. Interruption episodes by source with median/average observed recovery
SELECT
    primary_source,
    count() AS episode_count,
    sum(alert_count) AS raw_alert_count,
    countIf(occurred_during_focus = 1) AS during_focus_episodes,
    round(avgIf(recovery_minutes, has_observed_recovery = 1), 2) AS avg_recovery_min,
    round(quantileIf(0.5)(recovery_minutes, has_observed_recovery = 1), 2) AS median_recovery_min
FROM cognistream.interruption_episodes FINAL
WHERE episode_date BETWEEN '2026-12-01' AND '2026-12-14'
GROUP BY primary_source
ORDER BY episode_count DESC;

-- 3. Hourly interruption heatmap across UTC hours
SELECT
    episode_hour,
    primary_source,
    count() AS episode_count
FROM cognistream.interruption_episodes FINAL
GROUP BY episode_hour, primary_source
ORDER BY episode_hour, primary_source;

-- 4. Duplicate check on raw events after FINAL deduplication
SELECT
    count() AS total_deduplicated_rows,
    uniqExact(event_id) AS unique_event_ids,
    min(event_time) AS earliest_event,
    max(event_time) AS latest_event
FROM cognistream.raw_developer_events FINAL;

-- 5. Pipeline run audit history
SELECT
    run_id,
    dag_id,
    status,
    started_at,
    finished_at,
    extracted_count,
    valid_count,
    rejected_count,
    deduplicated_count,
    flow_sessions_count,
    episodes_count
FROM cognistream.pipeline_runs FINAL
ORDER BY started_at DESC
LIMIT 10;
