import React from "react";
import {
  AreaChart,
  Badge,
  BarChart,
  Card,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeaderCell,
  TableRow,
  Text,
  Title,
} from "@tremor/react";
import { EmptyState } from "../components/StateViews";
import {
  formatEventType,
  formatMinutes,
  formatShortDate,
  formatSourceName,
  formatTeamName,
  formatUtcDateTime,
} from "../lib/format";
import type { InterruptionsResponse, TrendsResponse } from "../types/analytics";

interface ContextSwitchingPageProps {
  interruptions: InterruptionsResponse;
  trends: TrendsResponse;
  page: number;
  onPageChange: (nextPage: number) => void;
}

export const ContextSwitchingPage: React.FC<ContextSwitchingPageProps> = ({
  interruptions,
  trends,
  page,
  onPageChange,
}) => {
  if (interruptions.total === 0) {
    return <EmptyState />;
  }

  const dailySourceTrends = trends.daily.map((item) => ({
    date: formatShortDate(item.day),
    Slack: item.slack_episodes,
    "CI/CD": item.cicd_episodes,
    Other: item.other_episodes,
  }));

  const hourlyData = trends.hourly_interruptions.map((item) => ({
    hour: item.label,
    Slack: item.slack_episodes,
    "CI/CD": item.cicd_episodes,
    Other: item.other_episodes,
  }));

  const recoveryBySource = interruptions.by_source.map((item) => ({
    source: formatSourceName(item.source),
    "Avg Recovery (m)": item.avg_recovery_minutes ?? 0,
    "Median Recovery (m)": item.median_recovery_minutes ?? 0,
  }));

  const totalPages = Math.max(1, Math.ceil(interruptions.total / interruptions.page_size));

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <Card className="border border-slate-800 bg-[#111827] p-6 ring-0">
          <Title className="text-base font-semibold text-slate-100">
            Slack &amp; CI/CD Interruption Trends
          </Title>
          <Text className="mt-1 text-xs text-slate-400">
            Daily grouped interruption episodes by alert source.
          </Text>
          <AreaChart
            className="mt-6 h-64"
            data={dailySourceTrends}
            index="date"
            categories={["Slack", "CI/CD", "Other"]}
            colors={["violet", "blue", "teal"]}
            showAnimation={false}
          />
        </Card>

        <Card className="border border-slate-800 bg-[#111827] p-6 ring-0">
          <Title className="text-base font-semibold text-slate-100">
            Interruption Frequency by UTC Hour
          </Title>
          <Text className="mt-1 text-xs text-slate-400">
            Peak interruption windows highlight when batching alerts may protect deep work.
          </Text>
          <BarChart
            className="mt-6 h-64"
            data={hourlyData}
            index="hour"
            categories={["Slack", "CI/CD", "Other"]}
            colors={["violet", "blue", "teal"]}
            stack={true}
            showAnimation={false}
          />
        </Card>
      </div>

      <Card className="border border-slate-800 bg-[#111827] p-6 ring-0">
        <Title className="text-base font-semibold text-slate-100">
          Estimated Post-Interruption Recovery by Source
        </Title>
        <Text className="mt-1 text-xs text-slate-400">
          Computed only from episodes with a subsequent observed IDE-active event. Estimated
          re-entry time is not equivalent to proven lost productivity.
        </Text>
        <BarChart
          className="mt-6 h-60"
          data={recoveryBySource}
          index="source"
          categories={["Avg Recovery (m)", "Median Recovery (m)"]}
          colors={["teal", "blue"]}
          valueFormatter={(val) => `${val.toFixed(1)}m`}
          showAnimation={false}
        />
      </Card>

      <Card className="border border-slate-800 bg-[#111827] p-6 ring-0">
        <Title className="text-base font-semibold text-slate-100">
          Interruption Episodes ({interruptions.total})
        </Title>
        <Text className="mt-1 text-xs text-slate-400">
          Repeated alerts inside the burst window are consolidated into a single episode.
        </Text>

        <div className="mt-4 overflow-x-auto">
          <Table>
            <TableHead>
              <TableRow className="border-b border-slate-800">
                <TableHeaderCell className="text-xs text-slate-400">Start Time</TableHeaderCell>
                <TableHeaderCell className="text-xs text-slate-400">Team</TableHeaderCell>
                <TableHeaderCell className="text-xs text-slate-400">Source</TableHeaderCell>
                <TableHeaderCell className="text-xs text-slate-400">Type</TableHeaderCell>
                <TableHeaderCell className="text-right text-xs text-slate-400">Alerts</TableHeaderCell>
                <TableHeaderCell className="text-xs text-slate-400">During Focus</TableHeaderCell>
                <TableHeaderCell className="text-right text-xs text-slate-400">Recovery</TableHeaderCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {interruptions.items.map((ep) => (
                <TableRow key={ep.episode_id} className="border-b border-slate-800/70">
                  <TableCell className="font-mono text-xs text-slate-200">
                    {formatUtcDateTime(ep.episode_start)}
                  </TableCell>
                  <TableCell className="text-xs text-slate-300">{formatTeamName(ep.team_id)}</TableCell>
                  <TableCell>
                    <Badge
                      color={ep.primary_source === "slack" ? "violet" : ep.primary_source === "cicd" ? "blue" : "slate"}
                      size="xs"
                    >
                      {formatSourceName(ep.primary_source)}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-xs text-slate-300">
                    {formatEventType(ep.primary_event_type)}
                  </TableCell>
                  <TableCell className="text-right font-mono text-xs text-slate-200">
                    {ep.alert_count}
                  </TableCell>
                  <TableCell className="text-xs text-slate-300">
                    {ep.occurred_during_focus ? "Yes" : "No"}
                  </TableCell>
                  <TableCell className="text-right font-mono text-xs text-slate-300">
                    {formatMinutes(ep.recovery_minutes)}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>

        <div className="mt-4 flex items-center justify-between text-xs text-slate-400">
          <span>
            Page {page} of {totalPages}
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => onPageChange(page - 1)}
              className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 disabled:opacity-40"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => onPageChange(page + 1)}
              className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      </Card>
    </div>
  );
};
