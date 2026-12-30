import React from "react";
import { AreaChart, BarChart, Card, Text, Title } from "@tremor/react";
import { Clock, Gauge, Layers, TimerReset, Zap } from "lucide-react";
import { KpiCard } from "../components/KpiCard";
import { EmptyState } from "../components/StateViews";
import { formatMinutes, formatShortDate, formatSourceName } from "../lib/format";
import type {
  InterruptionsResponse,
  OverviewResponse,
  TrendsResponse,
} from "../types/analytics";

interface OverviewPageProps {
  overview: OverviewResponse;
  trends: TrendsResponse;
  interruptions: InterruptionsResponse;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({
  overview,
  trends,
  interruptions,
}) => {
  if (overview.total_sessions === 0 && overview.interruption_episodes === 0) {
    return <EmptyState />;
  }

  const dailyData = trends.daily.map((item) => ({
    date: formatShortDate(item.day),
    "Focus Hours": item.focus_hours,
    "Flow Hours (90m+)": item.flow_hours,
  }));

  const sourceData = interruptions.by_source.map((item) => ({
    source: formatSourceName(item.source),
    Episodes: item.episode_count,
    "Raw Alerts": item.raw_alert_count,
  }));

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <KpiCard
          label="Observed Focus Hours"
          value={`${overview.total_focus_hours.toFixed(1)}h`}
          hint={`${overview.total_sessions} focus sessions across selection`}
          accent="blue"
          icon={<Clock className="h-4 w-4" />}
        />
        <KpiCard
          label="Qualifying Flow Blocks"
          value={String(overview.qualifying_flow_blocks)}
          hint={`Uninterrupted ≥ ${overview.thresholds.min_flow_block_minutes}m active`}
          accent="teal"
          icon={<Zap className="h-4 w-4" />}
        />
        <KpiCard
          label="Flow Ratio"
          value={`${overview.flow_ratio_pct.toFixed(1)}%`}
          hint={`${overview.flow_minutes.toFixed(0)}m flow / ${overview.total_active_minutes.toFixed(0)}m active`}
          accent="violet"
          icon={<Gauge className="h-4 w-4" />}
        />
        <KpiCard
          label="Interruption Frequency"
          value={`${overview.interruptions_per_focus_hour.toFixed(2)}/h`}
          hint={`${overview.interruption_episodes} episodes (${overview.raw_alert_count} raw alerts)`}
          accent="blue"
          icon={<Layers className="h-4 w-4" />}
        />
        <KpiCard
          label="Avg Post-Interruption Recovery"
          value={formatMinutes(overview.avg_recovery_minutes)}
          hint={`Median: ${formatMinutes(overview.median_recovery_minutes)} (${overview.observed_recovery_count} observed)`}
          accent="teal"
          icon={<TimerReset className="h-4 w-4" />}
        />
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <Card className="border border-slate-800 bg-[#111827] p-6 ring-0 xl:col-span-7">
          <Title className="text-base font-semibold text-slate-100">
            Daily Observed Focus vs. Qualifying Flow Hours
          </Title>
          <Text className="mt-1 text-xs text-slate-400">
            Flow hours include only uninterrupted segments lasting at least{" "}
            {overview.thresholds.min_flow_block_minutes} active minutes (idle gap ≤{" "}
            {overview.thresholds.idle_gap_minutes} min).
          </Text>
          <AreaChart
            className="mt-6 h-72"
            data={dailyData}
            index="date"
            categories={["Focus Hours", "Flow Hours (90m+)"]}
            colors={["blue", "teal"]}
            valueFormatter={(val) => `${val.toFixed(1)}h`}
            showGridLines={true}
            showAnimation={false}
          />
        </Card>

        <Card className="border border-slate-800 bg-[#111827] p-6 ring-0 xl:col-span-5">
          <Title className="text-base font-semibold text-slate-100">
            Interruption Episodes by Source
          </Title>
          <Text className="mt-1 text-xs text-slate-400">
            Bursts within {overview.thresholds.burst_window_minutes} min are grouped into a single episode.
          </Text>
          <BarChart
            className="mt-6 h-72"
            data={sourceData}
            index="source"
            categories={["Episodes", "Raw Alerts"]}
            colors={["violet", "blue"]}
            valueFormatter={(val) => String(Math.round(val))}
            showAnimation={false}
            yAxisWidth={44}
          />
        </Card>
      </div>

      <Card className="border border-slate-800 bg-[#111827] p-5 ring-0">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Methodology Note
            </p>
            <p className="mt-1 text-xs leading-relaxed text-slate-300">
              Recovery time measures the observed gap between an interruption episode and the next
              observed IDE-active event. {overview.unobserved_recovery_count} episode(s) had no
              observed return inside the {overview.thresholds.recovery_max_lookahead_minutes}-minute
              window and are excluded rather than estimated. Recovery time is an indicator of
              context-switching friction, not proven productivity loss.
            </p>
          </div>
        </div>
      </Card>
    </div>
  );
};
