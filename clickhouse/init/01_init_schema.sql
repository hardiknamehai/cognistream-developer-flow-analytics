-- =====================================================================
-- CogniStream ClickHouse Schema Initialization
-- All timestamps are stored in UTC (DateTime64(3, 'UTC')).
-- ReplacingMergeTree enables idempotent batch re-runs by replacing
-- older versions of rows sharing the same ORDER BY key.
-- =====================================================================

CREATE DATABASE IF NOT EXISTS cognistream;

-- 1. Raw normalized developer events from all source adapters
CREATE TABLE IF NOT EXISTS cognistream.raw_developer_events
(
    event_id          String,
    event_time        DateTime64(3, 'UTC'),
    event_date        Date MATERIALIZED toDate(event_time),
    ingested_at       DateTime64(3, 'UTC'),
    developer_id      LowCardinality(String),
    team_id           LowCardinality(String),
    source            LowCardinality(String),
    event_type        LowCardinality(String),
    session_id        String,
    duration_seconds  Float64,
    is_interruptive   UInt8,
    metadata          String
)
ENGINE = ReplacingMergeTree(ingested_at)
PARTITION BY toYYYYMM(event_time)
ORDER BY (team_id, developer_id, event_time, event_id)
SETTINGS index_granularity = 8192;

-- Secondary skip index for filtering by source inside partitions
ALTER TABLE cognistream.raw_developer_events
    ADD INDEX IF NOT EXISTS idx_source source TYPE set(10) GRANULARITY 4;

-- 2. Computed IDE focus sessions and flow-block flags
CREATE TABLE IF NOT EXISTS cognistream.flow_sessions
(
    session_id             String,
    developer_id           LowCardinality(String),
    team_id                LowCardinality(String),
    session_date           Date,
    session_start          DateTime64(3, 'UTC'),
    session_end            DateTime64(3, 'UTC'),
    active_seconds         Float64,
    active_minutes         Float64,
    wall_span_minutes      Float64,
    event_count            UInt32,
    interruption_count     UInt32,
    is_interrupted                UInt8,
    is_flow_block                 UInt8,
    flow_block_count              UInt32,
    flow_minutes                  Float64,
    longest_uninterrupted_minutes Float64,
    segment_count                 UInt32,
    idle_gap_threshold_min Float64,
    flow_min_block_min     Float64,
    computed_at            DateTime64(3, 'UTC')
)
ENGINE = ReplacingMergeTree(computed_at)
PARTITION BY toYYYYMM(session_start)
ORDER BY (team_id, developer_id, session_start, session_id)
SETTINGS index_granularity = 8192;

-- 3. Grouped interruption episodes and estimated post-interruption recovery
CREATE TABLE IF NOT EXISTS cognistream.interruption_episodes
(
    episode_id               String,
    developer_id             LowCardinality(String),
    team_id                  LowCardinality(String),
    episode_date             Date,
    episode_hour             UInt8,
    primary_source           LowCardinality(String),
    primary_event_type       LowCardinality(String),
    episode_start            DateTime64(3, 'UTC'),
    episode_end              DateTime64(3, 'UTC'),
    alert_count              UInt32,
    interrupted_session_id   String,
    occurred_during_focus    UInt8,
    next_ide_event_time      Nullable(DateTime64(3, 'UTC')),
    recovery_seconds         Nullable(Float64),
    recovery_minutes         Nullable(Float64),
    has_observed_recovery    UInt8,
    burst_window_min         Float64,
    computed_at              DateTime64(3, 'UTC')
)
ENGINE = ReplacingMergeTree(computed_at)
PARTITION BY toYYYYMM(episode_start)
ORDER BY (team_id, primary_source, developer_id, episode_start, episode_id)
SETTINGS index_granularity = 8192;

-- 4. Pipeline execution audit log (populated by Airflow Task 6 / runner)
CREATE TABLE IF NOT EXISTS cognistream.pipeline_runs
(
    run_id                String,
    dag_id                LowCardinality(String),
    status                LowCardinality(String),
    started_at            DateTime64(3, 'UTC'),
    finished_at           DateTime64(3, 'UTC'),
    extracted_count       UInt64,
    valid_count           UInt64,
    rejected_count        UInt64,
    deduplicated_count    UInt64,
    flow_sessions_count   UInt64,
    episodes_count        UInt64,
    notes                 String
)
ENGINE = ReplacingMergeTree(finished_at)
PARTITION BY toYYYYMM(started_at)
ORDER BY (dag_id, started_at, run_id)
SETTINGS index_granularity = 8192;
