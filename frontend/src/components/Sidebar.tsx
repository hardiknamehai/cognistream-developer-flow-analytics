import React from "react";
import {
  Activity,
  GitBranch,
  LayoutDashboard,
  Layers,
  Users,
  Zap,
} from "lucide-react";
import type { NavSection } from "../types/analytics";

interface SidebarProps {
  activeSection: NavSection;
  onSelect: (section: NavSection) => void;
  apiConnected: boolean | null;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

const NAV_ITEMS: { id: NavSection; label: string; subtitle: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { id: "overview", label: "Executive Overview", subtitle: "Focus & flow KPIs", icon: LayoutDashboard },
  { id: "flow-state", label: "Flow-State Analytics", subtitle: "90+ min deep work", icon: Zap },
  { id: "context-switching", label: "Context Switching", subtitle: "Alerts & recovery", icon: GitBranch },
  { id: "teams", label: "Team Analytics", subtitle: "Aggregate comparisons", icon: Users },
  { id: "developers", label: "Developer Activity", subtitle: "Event timelines", icon: Activity },
];

export const Sidebar: React.FC<SidebarProps> = ({
  activeSection,
  onSelect,
  apiConnected,
  mobileOpen,
  onCloseMobile,
}) => {
  const statusLabel =
    apiConnected === null ? "Checking API" : apiConnected ? "ClickHouse Connected" : "API Unavailable";
  const statusDot =
    apiConnected === null
      ? "bg-slate-400"
      : apiConnected
      ? "bg-teal-400"
      : "bg-rose-400";

  const content = (
    <aside className="flex h-full w-64 flex-col border-r border-slate-800 bg-[#0d1424] px-4 py-5">
      <div className="mb-8 flex items-center gap-3 px-2">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-blue-500/30 bg-blue-500/10 text-blue-400">
          <Layers className="h-5 w-5" />
        </div>
        <div>
          <p className="text-sm font-semibold tracking-tight text-slate-100">CogniStream</p>
          <p className="text-[11px] text-slate-400">Flow-State Analytics</p>
        </div>
      </div>

      <nav className="flex-1 space-y-1" aria-label="Primary navigation">
        {NAV_ITEMS.map(({ id, label, subtitle, icon: Icon }) => {
          const isActive = activeSection === id;
          return (
            <button
              key={id}
              type="button"
              onClick={() => {
                onSelect(id);
                onCloseMobile();
              }}
              className={`flex w-full items-center gap-3 rounded-lg border px-3 py-2.5 text-left transition-colors ${
                isActive
                  ? "border-blue-500/30 bg-blue-500/10 text-blue-300"
                  : "border-transparent text-slate-400 hover:bg-slate-800/60 hover:text-slate-200"
              }`}
            >
              <Icon className={`h-4 w-4 shrink-0 ${isActive ? "text-blue-400" : "text-slate-500"}`} />
              <div className="min-w-0">
                <p className="truncate text-sm font-medium leading-tight">{label}</p>
                <p className="truncate text-[11px] text-slate-500">{subtitle}</p>
              </div>
            </button>
          );
        })}
      </nav>

      <div className="mt-6 rounded-lg border border-slate-800 bg-slate-900/70 p-3">
        <div className="flex items-center gap-2">
          <span className={`h-2 w-2 rounded-full ${statusDot}`} />
          <span className="text-xs font-medium text-slate-200">{statusLabel}</span>
        </div>
        <p className="mt-1.5 text-[11px] leading-relaxed text-slate-400">
          Synthetic batch dataset for demonstration only. Not real employee activity.
        </p>
      </div>
    </aside>
  );

  return (
    <>
      <div className="hidden lg:fixed lg:inset-y-0 lg:flex lg:w-64">{content}</div>
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/75"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <div className="relative z-50 flex">{content}</div>
        </div>
      )}
    </>
  );
};
