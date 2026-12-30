import { useCallback, useEffect, useState } from "react";
import { Menu } from "lucide-react";
import { FilterBar } from "./components/FilterBar";
import { Sidebar } from "./components/Sidebar";
import { ErrorState, LoadingState } from "./components/StateViews";
import {
  fetchDevelopers,
  fetchDeveloperTimeline,
  fetchFlowSessions,
  fetchHealth,
  fetchInterruptions,
  fetchOverview,
  fetchTeams,
  fetchTrends,
} from "./lib/api";
import { ContextSwitchingPage } from "./pages/ContextSwitchingPage";
import { DeveloperActivityPage } from "./pages/DeveloperActivityPage";
import { FlowStatePage } from "./pages/FlowStatePage";
import { OverviewPage } from "./pages/OverviewPage";
import { TeamAnalyticsPage } from "./pages/TeamAnalyticsPage";
import type {
  DeveloperOption,
  DeveloperTimelineResponse,
  FilterState,
  FlowSessionsResponse,
  InterruptionsResponse,
  NavSection,
  OverviewResponse,
  TeamsResponse,
  TrendsResponse,
} from "./types/analytics";

const DEFAULT_FILTERS: FilterState = {
  startDate: "2026-12-01",
  endDate: "2026-12-14",
  teamId: "",
  developerId: "",
  source: "",
};

const SECTION_META: Record<NavSection, { title: string; subtitle: string }> = {
  overview: {
    title: "Executive Overview",
    subtitle: "Team-aggregated focus time, flow blocks, and interruption friction",
  },
  "flow-state": {
    title: "Flow-State Analytics",
    subtitle: "Deep-work session durations, uninterrupted stretches, and 90+ minute flow blocks",
  },
  "context-switching": {
    title: "Context Switching & Interruptions",
    subtitle: "Alert sources, hourly peaks, and post-interruption IDE re-entry",
  },
  teams: {
    title: "Team Analytics",
    subtitle: "Systemic comparisons across engineering teams (no individual surveillance rankings)",
  },
  developers: {
    title: "Developer Activity Timelines",
    subtitle: "Inspect synthetic IDE focus sessions overlaid with interruption markers",
  },
};

export function App() {
  const [activeSection, setActiveSection] = useState<NavSection>("overview");
  const [filters, setFilters] = useState<FilterState>(DEFAULT_FILTERS);
  const [mobileOpen, setMobileOpen] = useState(false);

  const [onlyFlowBlocks, setOnlyFlowBlocks] = useState(false);
  const [sessionPage, setSessionPage] = useState(1);
  const [interruptionPage, setInterruptionPage] = useState(1);
  const [timelineDeveloperId, setTimelineDeveloperId] = useState("");

  const [apiConnected, setApiConnected] = useState<boolean | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshTick, setRefreshTick] = useState(0);

  const [teamsData, setTeamsData] = useState<TeamsResponse | null>(null);
  const [developers, setDevelopers] = useState<DeveloperOption[]>([]);
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [trends, setTrends] = useState<TrendsResponse | null>(null);
  const [sessions, setSessions] = useState<FlowSessionsResponse | null>(null);
  const [interruptions, setInterruptions] = useState<InterruptionsResponse | null>(null);
  const [timeline, setTimeline] = useState<DeveloperTimelineResponse | null>(null);

  const handleFiltersChange = useCallback((next: FilterState) => {
    setFilters(next);
    setSessionPage(1);
    setInterruptionPage(1);
  }, []);

  const handleReset = useCallback(() => {
    setFilters(DEFAULT_FILTERS);
    setOnlyFlowBlocks(false);
    setSessionPage(1);
    setInterruptionPage(1);
    setTimelineDeveloperId("");
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    fetchHealth(controller.signal)
      .then((res) => setApiConnected(res.clickhouse_connected))
      .catch(() => setApiConnected(false));
    return () => controller.abort();
  }, [refreshTick]);

  useEffect(() => {
    const controller = new AbortController();
    let cancelled = false;

    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [teamsResp, devsResp] = await Promise.all([
          fetchTeams(filters.startDate, filters.endDate, controller.signal),
          fetchDevelopers(filters.startDate, filters.endDate, filters.teamId, controller.signal),
        ]);
        if (cancelled) return;
        setTeamsData(teamsResp);
        setDevelopers(devsResp.developers);

        if (activeSection === "overview") {
          const teamFilters: FilterState = { ...filters, developerId: "", source: "" };
          const [ov, tr, intr] = await Promise.all([
            fetchOverview(teamFilters, controller.signal),
            fetchTrends(teamFilters, controller.signal),
            fetchInterruptions(teamFilters, 1, 10, controller.signal),
          ]);
          if (cancelled) return;
          setOverview(ov);
          setTrends(tr);
          setInterruptions(intr);
        } else if (activeSection === "flow-state") {
          const flowFilters: FilterState = { ...filters, source: "" };
          const [ov, tr, sess] = await Promise.all([
            fetchOverview(flowFilters, controller.signal),
            fetchTrends(flowFilters, controller.signal),
            fetchFlowSessions(flowFilters, sessionPage, 20, onlyFlowBlocks, controller.signal),
          ]);
          if (cancelled) return;
          setOverview(ov);
          setTrends(tr);
          setSessions(sess);
        } else if (activeSection === "context-switching") {
          const ctxFilters: FilterState = { ...filters, developerId: "" };
          const [tr, intr] = await Promise.all([
            fetchTrends(ctxFilters, controller.signal),
            fetchInterruptions(ctxFilters, interruptionPage, 20, controller.signal),
          ]);
          if (cancelled) return;
          setTrends(tr);
          setInterruptions(intr);
        } else if (activeSection === "developers") {
          const activeDev =
            timelineDeveloperId &&
            devsResp.developers.some((d) => d.developer_id === timelineDeveloperId)
              ? timelineDeveloperId
              : devsResp.developers[0]?.developer_id ?? "";
          if (activeDev) {
            if (activeDev !== timelineDeveloperId) {
              setTimelineDeveloperId(activeDev);
            }
            const tl = await fetchDeveloperTimeline(
              activeDev,
              filters.startDate,
              filters.endDate,
              controller.signal
            );
            if (cancelled) return;
            setTimeline(tl);
          } else {
            setTimeline({
              developer_id: "",
              team_id: null,
              sessions: [],
              episodes: [],
              events: [],
            });
          }
        }
        setApiConnected(true);
      } catch (err) {
        if (controller.signal.aborted || cancelled) return;
        const message = err instanceof Error ? err.message : "Failed to fetch analytics data";
        setError(message);
        setApiConnected(false);
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    load();
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [activeSection, filters, timelineDeveloperId, onlyFlowBlocks, sessionPage, interruptionPage, refreshTick]);

  const meta = SECTION_META[activeSection];

  return (
    <div className="min-h-screen bg-[#0b1120] text-slate-100">
      <Sidebar
        activeSection={activeSection}
        onSelect={(section) => setActiveSection(section)}
        apiConnected={apiConnected}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="lg:pl-64">
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-slate-800 bg-[#0b1120]/90 px-4 py-4 backdrop-blur sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
              className="rounded-lg border border-slate-800 bg-slate-900 p-2 text-slate-300 lg:hidden"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div>
              <h1 className="text-lg font-semibold tracking-tight text-slate-50">{meta.title}</h1>
              <p className="text-xs text-slate-400">{meta.subtitle}</p>
            </div>
          </div>
          <span className="hidden rounded-full border border-slate-700 bg-slate-900 px-3 py-1 text-[11px] font-medium text-slate-300 sm:inline-flex">
            Scheduled Batch · Synthetic Data
          </span>
        </header>

        <main className="mx-auto max-w-[1440px] space-y-6 px-4 py-6 sm:px-6 lg:px-8">
          <FilterBar
            activeSection={activeSection}
            filters={
              activeSection === "developers"
                ? { ...filters, developerId: timelineDeveloperId }
                : filters
            }
            teams={teamsData?.teams ?? []}
            developers={developers}
            onChange={(next) => {
              if (activeSection === "developers") {
                if (next.teamId !== filters.teamId) {
                  setTimelineDeveloperId("");
                } else {
                  setTimelineDeveloperId(next.developerId);
                }
                handleFiltersChange({ ...next, developerId: filters.developerId });
              } else {
                handleFiltersChange(next);
              }
            }}
            onReset={handleReset}
          />

          {loading ? (
            <LoadingState />
          ) : error ? (
            <ErrorState message={error} onRetry={() => setRefreshTick((n) => n + 1)} />
          ) : activeSection === "overview" && overview && trends && interruptions ? (
            <OverviewPage overview={overview} trends={trends} interruptions={interruptions} />
          ) : activeSection === "flow-state" && overview && trends && sessions ? (
            <FlowStatePage
              overview={overview}
              trends={trends}
              sessions={sessions}
              onlyFlowBlocks={onlyFlowBlocks}
              onToggleFlowBlocks={(value) => {
                setOnlyFlowBlocks(value);
                setSessionPage(1);
              }}
              page={sessionPage}
              onPageChange={setSessionPage}
            />
          ) : activeSection === "context-switching" && interruptions && trends ? (
            <ContextSwitchingPage
              interruptions={interruptions}
              trends={trends}
              page={interruptionPage}
              onPageChange={setInterruptionPage}
            />
          ) : activeSection === "teams" && teamsData ? (
            <TeamAnalyticsPage
              teamsData={teamsData}
              onSelectTeam={(teamId) => {
                handleFiltersChange({ ...filters, teamId, developerId: "" });
                setActiveSection("overview");
              }}
            />
          ) : activeSection === "developers" && timeline ? (
            <DeveloperActivityPage timeline={timeline} />
          ) : null}
        </main>
      </div>
    </div>
  );
}

export default App;
