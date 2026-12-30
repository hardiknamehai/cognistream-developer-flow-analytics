import type {
  DevelopersResponse,
  DeveloperTimelineResponse,
  FilterState,
  FlowSessionsResponse,
  HealthResponse,
  InterruptionsResponse,
  OverviewResponse,
  TeamsResponse,
  TrendsResponse,
} from "../types/analytics";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

function buildQuery(params: Record<string, string | number | boolean | undefined>): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== "") {
      search.set(key, String(value));
    }
  });
  const encoded = search.toString();
  return encoded ? `?${encoded}` : "";
}

async function fetchJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { Accept: "application/json" },
    signal,
  });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // Keep generic HTTP error message when response body is non-JSON.
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return fetchJson<HealthResponse>("/health", signal);
}

export function fetchOverview(filters: FilterState, signal?: AbortSignal): Promise<OverviewResponse> {
  const qs = buildQuery({
    start_date: filters.startDate,
    end_date: filters.endDate,
    team_id: filters.teamId,
    developer_id: filters.developerId,
  });
  return fetchJson<OverviewResponse>(`/api/v1/overview${qs}`, signal);
}

export function fetchTrends(filters: FilterState, signal?: AbortSignal): Promise<TrendsResponse> {
  const qs = buildQuery({
    start_date: filters.startDate,
    end_date: filters.endDate,
    team_id: filters.teamId,
    developer_id: filters.developerId,
    source: filters.source,
  });
  return fetchJson<TrendsResponse>(`/api/v1/trends${qs}`, signal);
}

export function fetchFlowSessions(
  filters: FilterState,
  page = 1,
  pageSize = 25,
  onlyFlowBlocks = false,
  signal?: AbortSignal
): Promise<FlowSessionsResponse> {
  const qs = buildQuery({
    start_date: filters.startDate,
    end_date: filters.endDate,
    team_id: filters.teamId,
    developer_id: filters.developerId,
    only_flow_blocks: onlyFlowBlocks ? "true" : undefined,
    page,
    page_size: pageSize,
  });
  return fetchJson<FlowSessionsResponse>(`/api/v1/flow-sessions${qs}`, signal);
}

export function fetchInterruptions(
  filters: FilterState,
  page = 1,
  pageSize = 25,
  signal?: AbortSignal
): Promise<InterruptionsResponse> {
  const qs = buildQuery({
    start_date: filters.startDate,
    end_date: filters.endDate,
    team_id: filters.teamId,
    developer_id: filters.developerId,
    source: filters.source,
    page,
    page_size: pageSize,
  });
  return fetchJson<InterruptionsResponse>(`/api/v1/interruptions${qs}`, signal);
}

export function fetchTeams(
  startDate: string,
  endDate: string,
  signal?: AbortSignal
): Promise<TeamsResponse> {
  const qs = buildQuery({ start_date: startDate, end_date: endDate });
  return fetchJson<TeamsResponse>(`/api/v1/teams${qs}`, signal);
}

export function fetchDevelopers(
  startDate: string,
  endDate: string,
  teamId: string,
  signal?: AbortSignal
): Promise<DevelopersResponse> {
  const qs = buildQuery({
    start_date: startDate,
    end_date: endDate,
    team_id: teamId,
  });
  return fetchJson<DevelopersResponse>(`/api/v1/developers${qs}`, signal);
}

export function fetchDeveloperTimeline(
  developerId: string,
  startDate: string,
  endDate: string,
  signal?: AbortSignal
): Promise<DeveloperTimelineResponse> {
  const qs = buildQuery({
    start_date: startDate,
    end_date: endDate,
    limit: 150,
  });
  return fetchJson<DeveloperTimelineResponse>(
    `/api/v1/developers/${encodeURIComponent(developerId)}/timeline${qs}`,
    signal
  );
}
