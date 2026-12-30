# FastAPI API Reference

Base URL (local Docker): `http://localhost:8000`
Interactive Swagger UI: `http://localhost:8000/docs`
ReDoc: `http://localhost:8000/redoc`

All query parameters are bound safely with ClickHouse `{name:Type}` placeholders â€” no user input is interpolated into SQL.

## Endpoints

### `GET /health`
Returns API liveness and ClickHouse connectivity. Returns `200 OK` when connected, `503 Service Unavailable` when degraded.

```json
{
  "status": "ok",
  "clickhouse_connected": true,
  "database": "cognistream",
  "timestamp": "2026-12-15T00:00:00Z"
}
```

### `GET /api/v1/overview`
Query params: `start_date`, `end_date`, `team_id`, `developer_id`.

Returns: `total_focus_hours`, `total_active_minutes`, `flow_minutes`, `qualifying_flow_blocks`, `total_sessions`, `interrupted_sessions`, `uninterrupted_sessions`, `flow_ratio_pct`, `interruption_episodes`, `raw_alert_count`, `interruptions_per_focus_hour`, `avg_recovery_minutes`, `median_recovery_minutes`, `observed_recovery_count`, `unobserved_recovery_count`, active `thresholds`, and `synthetic_data_notice`.

### `GET /api/v1/flow-sessions`
Query params: `start_date`, `end_date`, `team_id`, `developer_id`, `only_flow_blocks` (`bool`), `page` (`>= 1`), `page_size` (`1..200`).

Returns paginated `items[]` of focus sessions ordered by `session_start DESC`.

### `GET /api/v1/interruptions`
Query params: `start_date`, `end_date`, `team_id`, `developer_id`, `source`, `page` (`>= 1`), `page_size` (`1..200`).

Returns `by_source[]` breakdown (`episode_count`, `raw_alert_count`, `during_focus_count`, `avg_recovery_minutes`, `median_recovery_minutes`) and paginated `items[]` of grouped interruption episodes.

### `GET /api/v1/trends`
Query params: `start_date`, `end_date`, `team_id`, `developer_id`, `source`.

Returns:
- `daily[]`: daily focus hours, flow hours, session split, and episode counts by source.
- `duration_distribution[]`: session counts bucketed into `0-29m`, `30-59m`, `60-89m`, `90-119m`, `120m+`.
- `hourly_interruptions[]`: episode distribution across UTC hours.

### `GET /api/v1/teams`
Query params: `start_date`, `end_date`.

Returns team-level aggregate comparisons (`teams[]`).

### `GET /api/v1/developers`
Query params: `start_date`, `end_date`, `team_id`.

Returns synthetic developer options for timeline inspection (`developers[]`).

### `GET /api/v1/developers/{developer_id}/timeline`
Query params: `start_date`, `end_date`, `limit` (`1..500`).

Returns `sessions[]`, `episodes[]`, and recent raw `events[]` for one synthetic developer.

## Error Handling
- `400 Bad Request`: Returned when `start_date > end_date`.
- `422 Unprocessable Entity`: Automatic Pydantic validation error for invalid dates or pagination bounds.
- `500 Internal Server Error`: Generic safe error JSON without leaking database credentials or stack traces.
