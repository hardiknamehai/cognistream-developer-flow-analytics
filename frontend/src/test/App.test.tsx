import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";

const mockFetch = vi.fn();
globalThis.fetch = mockFetch as unknown as typeof fetch;

function jsonResponse(body: unknown, ok = true, status = 200) {
  return Promise.resolve({
    ok,
    status,
    json: () => Promise.resolve(body),
  });
}

describe("CogniStream Dashboard", () => {
  beforeEach(() => {
    mockFetch.mockReset();
  });

  it("renders live KPI metrics from API responses", async () => {
    mockFetch.mockImplementation((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/health")) {
        return jsonResponse({
          status: "ok",
          clickhouse_connected: true,
          database: "cognistream",
          timestamp: "2026-12-15T00:00:00Z",
        });
      }
      if (url.includes("/api/v1/teams")) {
        return jsonResponse({
          teams: [
            {
              team_id: "team_data",
              developer_count: 3,
              total_focus_hours: 120.5,
              flow_minutes: 3600,
              qualifying_flow_blocks: 35,
              total_sessions: 70,
              interrupted_sessions: 20,
              uninterrupted_sessions: 50,
              flow_ratio_pct: 49.8,
              interruption_episodes: 42,
              interruptions_per_focus_hour: 0.35,
              avg_recovery_minutes: 6.4,
            },
          ],
        });
      }
      if (url.includes("/api/v1/developers")) {
        return jsonResponse({ developers: [] });
      }
      if (url.includes("/api/v1/overview")) {
        return jsonResponse({
          thresholds: {
            idle_gap_minutes: 5,
            min_flow_block_minutes: 90,
            burst_window_minutes: 5,
            recovery_max_lookahead_minutes: 120,
          },
          total_focus_hours: 120.5,
          total_active_minutes: 7230,
          flow_minutes: 3600,
          qualifying_flow_blocks: 35,
          total_sessions: 70,
          interrupted_sessions: 20,
          uninterrupted_sessions: 50,
          flow_ratio_pct: 49.8,
          interruption_episodes: 42,
          raw_alert_count: 71,
          interruptions_per_focus_hour: 0.35,
          avg_recovery_minutes: 6.4,
          median_recovery_minutes: 5.2,
          observed_recovery_count: 39,
          unobserved_recovery_count: 3,
          synthetic_data_notice: "Synthetic data",
        });
      }
      if (url.includes("/api/v1/trends")) {
        return jsonResponse({
          daily: [
            {
              day: "2026-12-01",
              focus_hours: 12.0,
              flow_hours: 6.0,
              flow_ratio_pct: 50.0,
              total_sessions: 7,
              uninterrupted_sessions: 5,
              interrupted_sessions: 2,
              qualifying_flow_blocks: 3,
              interruption_episodes: 4,
              slack_episodes: 3,
              cicd_episodes: 1,
              other_episodes: 0,
            },
          ],
          duration_distribution: [],
          hourly_interruptions: [],
        });
      }
      if (url.includes("/api/v1/interruptions")) {
        return jsonResponse({
          page: 1,
          page_size: 10,
          total: 42,
          by_source: [
            {
              source: "slack",
              episode_count: 25,
              raw_alert_count: 45,
              during_focus_count: 20,
              avg_recovery_minutes: 6.1,
              median_recovery_minutes: 5.0,
            },
          ],
          items: [],
        });
      }
      return jsonResponse({}, false, 404);
    });

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("120.5h")).toBeInTheDocument();
    });
    expect(screen.getByText("35")).toBeInTheDocument();
    expect(screen.getByText("49.8%")).toBeInTheDocument();
    expect(screen.getByText("6.4 min")).toBeInTheDocument();
    expect(screen.getByText("ClickHouse Connected")).toBeInTheDocument();
  });

  it("shows explicit error state without fake metrics when API fails", async () => {
    mockFetch.mockRejectedValue(new Error("Connection refused"));

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("Unable to load live data")).toBeInTheDocument();
    });
    expect(
      screen.getByText(/does not display fabricated fallback metrics/i)
    ).toBeInTheDocument();
  });
});
