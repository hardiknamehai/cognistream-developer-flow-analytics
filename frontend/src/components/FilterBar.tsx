import React from "react";
import { RotateCcw } from "lucide-react";
import type { DeveloperOption, FilterState, NavSection, TeamMetricsItem } from "../types/analytics";
import { formatTeamName } from "../lib/format";

interface FilterBarProps {
  activeSection: NavSection;
  filters: FilterState;
  teams: TeamMetricsItem[];
  developers: DeveloperOption[];
  onChange: (next: FilterState) => void;
  onReset: () => void;
}

const SOURCES = [
  { value: "", label: "All Sources" },
  { value: "slack", label: "Slack" },
  { value: "cicd", label: "CI/CD" },
  { value: "github", label: "GitHub" },
  { value: "jira", label: "Jira" },
];

export const FilterBar: React.FC<FilterBarProps> = ({
  activeSection,
  filters,
  teams,
  developers,
  onChange,
  onReset,
}) => {
  const showTeamFilter = activeSection !== "teams";
  const showDeveloperFilter = activeSection === "developers" || activeSection === "flow-state";
  const showSourceFilter = activeSection === "context-switching";

  return (
    <div className="flex flex-wrap items-end gap-3 rounded-xl border border-slate-800 bg-[#111827] p-4">
      <div className="flex flex-col gap-1">
        <label htmlFor="filter-start-date" className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
          Start Date
        </label>
        <input
          id="filter-start-date"
          type="date"
          value={filters.startDate}
          onChange={(e) => onChange({ ...filters, startDate: e.target.value })}
          className="h-9 rounded-lg border border-slate-700 bg-slate-900 px-3 text-xs text-slate-100 focus:border-blue-500 focus:ring-blue-500"
        />
      </div>

      <div className="flex flex-col gap-1">
        <label htmlFor="filter-end-date" className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
          End Date
        </label>
        <input
          id="filter-end-date"
          type="date"
          value={filters.endDate}
          onChange={(e) => onChange({ ...filters, endDate: e.target.value })}
          className="h-9 rounded-lg border border-slate-700 bg-slate-900 px-3 text-xs text-slate-100 focus:border-blue-500 focus:ring-blue-500"
        />
      </div>

      {showTeamFilter && (
        <div className="flex flex-col gap-1">
          <label htmlFor="filter-team" className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
            Team
          </label>
          <select
            id="filter-team"
            value={filters.teamId}
            onChange={(e) => onChange({ ...filters, teamId: e.target.value, developerId: "" })}
            className="h-9 min-w-[145px] rounded-lg border border-slate-700 bg-slate-900 px-3 text-xs text-slate-100 focus:border-blue-500 focus:ring-blue-500"
          >
            <option value="">All Teams</option>
            {teams.map((team) => (
              <option key={team.team_id} value={team.team_id}>
                {formatTeamName(team.team_id)}
              </option>
            ))}
          </select>
        </div>
      )}

      {showDeveloperFilter && (
        <div className="flex flex-col gap-1">
          <label htmlFor="filter-developer" className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
            Synthetic Dev
          </label>
          <select
            id="filter-developer"
            value={filters.developerId}
            onChange={(e) => onChange({ ...filters, developerId: e.target.value })}
            className="h-9 min-w-[155px] rounded-lg border border-slate-700 bg-slate-900 px-3 text-xs text-slate-100 focus:border-blue-500 focus:ring-blue-500"
          >
            {activeSection !== "developers" && <option value="">All Developers</option>}
            {developers.map((dev) => (
              <option key={dev.developer_id} value={dev.developer_id}>
                {dev.developer_id} ({formatTeamName(dev.team_id)})
              </option>
            ))}
          </select>
        </div>
      )}

      {showSourceFilter && (
        <div className="flex flex-col gap-1">
          <label htmlFor="filter-source" className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
            Source
          </label>
          <select
            id="filter-source"
            value={filters.source}
            onChange={(e) => onChange({ ...filters, source: e.target.value })}
            className="h-9 min-w-[130px] rounded-lg border border-slate-700 bg-slate-900 px-3 text-xs text-slate-100 focus:border-blue-500 focus:ring-blue-500"
          >
            {SOURCES.map((src) => (
              <option key={src.value} value={src.value}>
                {src.label}
              </option>
            ))}
          </select>
        </div>
      )}

      <button
        type="button"
        onClick={onReset}
        className="ml-auto inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 text-xs font-medium text-slate-300 transition-colors hover:border-slate-600 hover:bg-slate-800 hover:text-slate-100"
      >
        <RotateCcw className="h-3.5 w-3.5" />
        Reset Filters
      </button>
    </div>
  );
};
