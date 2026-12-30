export type NavSection =
  | "overview"
  | "flow-state"
  | "context-switching"
  | "teams"
  | "developers";

export interface FilterState {
  startDate: string;
  endDate: string;
  teamId: string;
  developerId: string;
  source: string;
}

export interface HealthResponse {
  status: string;
  clickhouse_connected: boolean;
  database: string;
  timestamp: string;
}

export interface ThresholdConfig {
  idle_gap_minutes: number;
  min_flow_block_minutes: number;
  burst_window_minutes: number;
  recovery_max_lookahead_minutes: number;
}

export interface OverviewResponse {
  thresholds: ThresholdConfig;
  total_focus_hours: number;
  total_active_minutes: number;
  flow_minutes: number;
  qualifying_flow_blocks: number;
  total_sessions: number;
  interrupted_sessions: number;
  uninterrupted_sessions: number;
  flow_ratio_pct: number;
  interruption_episodes: number;
  raw_alert_count: number;
  interruptions_per_focus_hour: number;
  avg_recovery_minutes: number | null;
  median_recovery_minutes: number | null;
  observed_recovery_count: number;
  unobserved_recovery_count: number;
  synthetic_data_notice: string;
}

export interface FlowSessionItem {
  session_id: string;
  developer_id: string;
  team_id: string;
  session_date: string;
  session_start: string;
  session_end: string;
  active_minutes: number;
  wall_span_minutes: number;
  event_count: number;
  interruption_count: number;
  is_interrupted: boolean;
  is_flow_block: boolean;
  flow_block_count: number;
  flow_minutes: number;
  longest_uninterrupted_minutes: number;
  segment_count: number;
}

export interface FlowSessionsResponse {
  page: number;
  page_size: number;
  total: number;
  items: FlowSessionItem[];
}

export interface InterruptionEpisodeItem {
  episode_id: string;
  developer_id: string;
  team_id: string;
  episode_date: string;
  episode_hour: number;
  primary_source: string;
  primary_event_type: string;
  episode_start: string;
  episode_end: string;
  alert_count: number;
  interrupted_session_id: string;
  occurred_during_focus: boolean;
  next_ide_event_time: string | null;
  recovery_minutes: number | null;
  has_observed_recovery: boolean;
}

export interface SourceBreakdownItem {
  source: string;
  episode_count: number;
  raw_alert_count: number;
  during_focus_count: number;
  avg_recovery_minutes: number | null;
  median_recovery_minutes: number | null;
}

export interface InterruptionsResponse {
  page: number;
  page_size: number;
  total: number;
  by_source: SourceBreakdownItem[];
  items: InterruptionEpisodeItem[];
}

export interface DailyTrendItem {
  day: string;
  focus_hours: number;
  flow_hours: number;
  flow_ratio_pct: number;
  total_sessions: number;
  uninterrupted_sessions: number;
  interrupted_sessions: number;
  qualifying_flow_blocks: number;
  interruption_episodes: number;
  slack_episodes: number;
  cicd_episodes: number;
  other_episodes: number;
}

export interface DurationBucketItem {
  bucket: string;
  session_count: number;
  flow_block_count: number;
}

export interface HourlyInterruptionItem {
  hour: number;
  label: string;
  total_episodes: number;
  slack_episodes: number;
  cicd_episodes: number;
  other_episodes: number;
}

export interface TrendsResponse {
  daily: DailyTrendItem[];
  duration_distribution: DurationBucketItem[];
  hourly_interruptions: HourlyInterruptionItem[];
}

export interface TeamMetricsItem {
  team_id: string;
  developer_count: number;
  total_focus_hours: number;
  flow_minutes: number;
  qualifying_flow_blocks: number;
  total_sessions: number;
  interrupted_sessions: number;
  uninterrupted_sessions: number;
  flow_ratio_pct: number;
  interruption_episodes: number;
  interruptions_per_focus_hour: number;
  avg_recovery_minutes: number | null;
}

export interface TeamsResponse {
  teams: TeamMetricsItem[];
}

export interface DeveloperOption {
  developer_id: string;
  team_id: string;
  total_focus_hours: number;
  total_sessions: number;
  qualifying_flow_blocks: number;
  interruption_episodes: number;
}

export interface DevelopersResponse {
  developers: DeveloperOption[];
}

export interface TimelineEventItem {
  event_id: string;
  event_time: string;
  source: string;
  event_type: string;
  duration_seconds: number;
  is_interruptive: boolean;
  metadata: string;
}

export interface DeveloperTimelineResponse {
  developer_id: string;
  team_id: string | null;
  sessions: FlowSessionItem[];
  episodes: InterruptionEpisodeItem[];
  events: TimelineEventItem[];
}
