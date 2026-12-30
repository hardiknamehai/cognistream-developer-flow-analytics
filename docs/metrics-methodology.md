# Metrics Methodology & Formulas

This document defines every analytical metric computed in `src/cognistream/processing/flow_metrics.py`, along with its configurable thresholds, assumptions, and edge cases.

## Configurable Thresholds

All thresholds live in `FlowConfig` (`src/cognistream/models.py`) and can be overridden via environment variables:

| Environment Variable | Default | Purpose |
| --- | --- | --- |
| `FLOW_IDLE_GAP_MINUTES` | `5.0` | Maximum gap between consecutive `ide_active` intervals to stay in the same focus session. |
| `FLOW_MIN_BLOCK_MINUTES` | `90.0` | Minimum observed active minutes in an **uninterrupted** segment to qualify as a flow block. |
| `INTERRUPTION_BURST_WINDOW_MINUTES` | `5.0` | Maximum gap between consecutive interruptive events to merge them into one episode. |
| `RECOVERY_MAX_LOOKAHEAD_MINUTES` | `120.0` | Maximum lookahead window to search for the next `ide_active` event after an interruption. |

## Core Definitions

### 1. Qualifying Interruptive Events
Events with `is_interruptive = true` break uninterrupted focus. Default interruptive types (`INTERRUPTIVE_EVENT_TYPES`):
- `slack_mention`, `slack_dm`
- `cicd_build_failed`, `cicd_deploy_alert`
- `github_pr_review_requested`
- `jira_ticket_assigned`

Muted Slack channel messages (`slack_channel_message`), green CI builds (`cicd_build_passed`), commits, PR openings, and regular Jira updates are recorded for context but do **not** break flow.

### 2. Interruption Episode (Burst Grouping)
Multiple pings often arrive back-to-back (for example, 3 CI alerts in 90 seconds). Consecutive qualifying interruptive events for the same developer are grouped into a single **episode** whenever:

$$\text{event\_time}_{i} - \text{event\_time}_{i-1} \le \text{burst\_window\_minutes}$$

Each episode stores `episode_start` (first alert), `episode_end` (last alert), and `alert_count` (number of raw alerts merged).

### 3. IDE Focus Session
For each developer, `ide_active` events are converted into intervals `[event_time, event_time + duration_seconds]`.
1. Consecutive intervals are grouped into the same macro focus session when `next_start - current_end <= idle_gap_minutes`.
2. Overlapping or touching intervals are **unioned** before summing durations so active coding time is never double-counted.

### 4. Uninterrupted Flow Block
If an interruption episode starts strictly inside `(session_start, session_end)`, it splits the session's active intervals into uninterrupted sub-segments (intervals straddling the interruption timestamp are clipped cleanly).

A sub-segment qualifies as an **uninterrupted flow block** when:

$$\text{segment\_active\_minutes} \ge \text{min\_flow\_block\_minutes} \quad (\text{default } 90\text{ min})$$

### 5. Total Focus Time
Sum of observed, de-overlapped `ide_active` interval durations (never wall-clock `session_end - session_start`):

$$\text{Total Focus Hours} = \frac{\sum \text{active\_minutes}}{60}$$

### 6. Flow Minutes & Flow Ratio
- **Flow Minutes**: Sum of observed active minutes belonging to qualifying uninterrupted flow blocks (`>= 90 min`).
- **Flow Ratio (%)**:

$$\text{Flow Ratio} = \begin{cases} \dfrac{\sum \text{flow\_minutes}}{\sum \text{active\_minutes}} \times 100 & \text{if } \sum \text{active\_minutes} > 0 \\ 0.0 & \text{otherwise} \end{cases}$$

### 7. Interruption Frequency
$$\text{Interruptions per Focus Hour} = \begin{cases} \dfrac{\text{interruption\_episodes}}{\text{total\_focus\_hours}} & \text{if } \text{total\_focus\_hours} > 0 \\ 0.0 & \text{otherwise} \end{cases}$$

### 8. Post-Interruption Recovery Time
For each episode, we find the first `ide_active` event start strictly after `episode_end` within `recovery_max_lookahead_minutes` (default 120 min):

$$\text{recovery\_minutes} = \frac{\text{next\_ide\_event\_time} - \text{episode\_end}}{60}$$

If **no** subsequent IDE event is observed inside the lookahead window:
- `next_ide_event_time = NULL`
- `recovery_seconds = NULL`
- `recovery_minutes = NULL`
- `has_observed_recovery = 0`

Recovery time is **never invented** for unobserved returns, and average/median recovery metrics aggregate only rows with `has_observed_recovery = 1`.

> **Analytical Caution:** Estimated recovery time measures elapsed time before the next observed IDE event. It may include legitimate breaks, meetings, or Slack discussions and must **not** be presented as proven productivity loss.

## Edge Cases Covered by Unit Tests (`tests/test_flow_metrics.py`)

- Uninterrupted session lasting **exactly 90 minutes** → qualifies (`is_flow_block = 1`, `flow_ratio_pct = 100.0`).
- Session lasting **89 minutes** → does not qualify (`is_flow_block = 0`, `flow_minutes = 0.0`).
- Qualifying interruption inside a 110-minute session at minute 55 → breaks flow (`longest_uninterrupted_minutes = 55.0`, `flow_minutes = 0.0`).
- Idle gap of 6 minutes (`> 5m`) → splits into 2 sessions.
- Idle gap of exactly 5 minutes (`<= 5m`) → stays merged with `active_minutes = 90.0` vs `wall_span_minutes = 95.0`.
- Overlapping IDE intervals `[0, 60]` and `[30, 90]` → unioned to `90.0` active minutes (not 120).
- Three Slack alerts within 3 minutes → grouped into 1 episode (`alert_count = 3`).
- Duplicate `event_id` records → deduplicated before metrics calculation.
- No observed IDE event after a late alert → `recovery_minutes = None`, `has_observed_recovery = 0`.
- Empty dataset → zero-denominator safe (`flow_ratio_pct = 0.0`, `interruptions_per_focus_hour = 0.0`, `avg_recovery_minutes = None`).
- Timezone offset input (e.g., `+05:30`) → normalized to UTC during validation.
