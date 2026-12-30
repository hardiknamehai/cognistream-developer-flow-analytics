import React from "react";
import {
  Badge,
  BarChart,
  Card,
  DonutChart,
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
import { formatShortDate, formatTeamName, formatUtcTime } from "../lib/format";
import type {
  FlowSessionsResponse,
  OverviewResponse,
  TrendsResponse,
} from "../types/analytics";

interface FlowStatePageProps {
  overview: OverviewResponse;
  trends: TrendsResponse;
  sessions: FlowSessionsResponse;
  onlyFlowBlocks: boolean;
  onToggleFlowBlocks: (value: boolean) => void;
  page: number;
  onPageChange: (nextPage: number) => void;
}

export const FlowStatePage: React.FC<FlowStatePageProps> = ({
  overview,
  trends,
  sessions,
  onlyFlowBlocks,
  onToggleFlowBlocks,
  page,
  onPageChange,
}) => {
  if (overview.total_sessions === 0) {
    return <EmptyState />;
  }

  const dailySessionSplit = trends.daily.map((item) => ({
    date: formatShortDate(item.day),
    Uninterrupted: item.uninterrupted_sessions,
    Interrupted: item.interrupted_sessions,
  }));

  const durationBuckets = trends.duration_distribution.map((item) => ({
    bucket: item.bucket,
    Sessions: item.session_count,
    "Flow Blocks": item.flow_block_count,
  }));

  const donutData = [
    { name: "Uninterrupted Sessions", count: overview.uninterrupted_sessions },
    { name: "Interrupted Sessions", count: overview.interrupted_sessions },
  ];

  const totalPages = Math.max(1, Math.ceil(sessions.total / sessions.page_size));

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <Card className="border border-slate-800 bg-[#111827] p-6 ring-0 xl:col-span-2">
          <Title className="text-base font-semibold text-slate-100">
            Session Duration Distribution
          </Title>
          <Text className="mt-1 text-xs text-slate-400">
            Count of focus sessions by observed IDE-active duration versus sessions containing at least
            one qualifying 90+ minute uninterrupted flow block.
          </Text>
          <BarChart
            className="mt-6 h-64"
            data={durationBuckets}
            index="bucket"
            categories={["Sessions", "Flow Blocks"]}
            colors={["blue", "teal"]}
            showAnimation={false}
          />
        </Card>

        <Card className="border border-slate-800 bg-[#111827] p-6 ring-0">
          <Title className="text-base font-semibold text-slate-100">
            Uninterrupted vs. Interrupted
          </Title>
          <Text className="mt-1 text-xs text-slate-400">
            Share of focus sessions broken by at least one qualifying interruption episode.
          </Text>
          <DonutChart
            className="mt-6 h-48"
            data={donutData}
            category="count"
            index="name"
            colors={["teal", "violet"]}
            showAnimation={false}
          />
          <div className="mt-4 flex justify-center gap-6 text-xs text-slate-300">
            <span>
              <strong className="text-teal-400">{overview.uninterrupted_sessions}</strong> uninterrupted
            </span>
            <span>
              <strong className="text-violet-400">{overview.interrupted_sessions}</strong> interrupted
            </span>
          </div>
        </Card>
      </div>

      <Card className="border border-slate-800 bg-[#111827] p-6 ring-0">
        <Title className="text-base font-semibold text-slate-100">
          Daily Uninterrupted vs. Interrupted Focus Sessions
        </Title>
        <Text className="mt-1 text-xs text-slate-400">
          Daily breakdown of focus sessions with and without qualifying interruptions.
        </Text>
        <BarChart
          className="mt-6 h-64"
          data={dailySessionSplit}
          index="date"
          categories={["Uninterrupted", "Interrupted"]}
          colors={["teal", "violet"]}
          stack={true}
          showAnimation={false}
        />
      </Card>

      <Card className="border border-slate-800 bg-[#111827] p-6 ring-0">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <Title className="text-base font-semibold text-slate-100">
              Focus Session Details ({sessions.total})
            </Title>
            <Text className="mt-1 text-xs text-slate-400">
              Observed active coding duration is tracked separately from wall-clock session span.
            </Text>
          </div>
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-200">
            <input
              type="checkbox"
              checked={onlyFlowBlocks}
              onChange={(e) => onToggleFlowBlocks(e.target.checked)}
              className="rounded border-slate-600 bg-slate-800 text-teal-500 focus:ring-teal-500"
            />
            Show 90+ min flow blocks only
          </label>
        </div>

        <div className="mt-4 overflow-x-auto">
          <Table>
            <TableHead>
              <TableRow className="border-b border-slate-800">
                <TableHeaderCell className="text-xs text-slate-400">Date (UTC)</TableHeaderCell>
                <TableHeaderCell className="text-xs text-slate-400">Team</TableHeaderCell>
                <TableHeaderCell className="text-xs text-slate-400">Synthetic Dev</TableHeaderCell>
                <TableHeaderCell className="text-xs text-slate-400">Window (UTC)</TableHeaderCell>
                <TableHeaderCell className="text-right text-xs text-slate-400">Active</TableHeaderCell>
                <TableHeaderCell className="text-right text-xs text-slate-400">Longest Unint.</TableHeaderCell>
                <TableHeaderCell className="text-right text-xs text-slate-400">Interruptions</TableHeaderCell>
                <TableHeaderCell className="text-xs text-slate-400">Status</TableHeaderCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {sessions.items.map((sess) => (
                <TableRow key={sess.session_id} className="border-b border-slate-800/70">
                  <TableCell className="text-xs text-slate-200">{formatShortDate(sess.session_date)}</TableCell>
                  <TableCell className="text-xs text-slate-300">{formatTeamName(sess.team_id)}</TableCell>
                  <TableCell className="font-mono text-xs text-slate-300">{sess.developer_id}</TableCell>
                  <TableCell className="font-mono text-xs text-slate-400">
                    {formatUtcTime(sess.session_start)}–{formatUtcTime(sess.session_end)}
                  </TableCell>
                  <TableCell className="text-right font-mono text-xs text-slate-100">
                    {sess.active_minutes.toFixed(1)}m
                  </TableCell>
                  <TableCell className="text-right font-mono text-xs text-slate-300">
                    {sess.longest_uninterrupted_minutes.toFixed(1)}m
                  </TableCell>
                  <TableCell className="text-right font-mono text-xs text-slate-300">
                    {sess.interruption_count}
                  </TableCell>
                  <TableCell>
                    {sess.is_flow_block ? (
                      <Badge color="teal" size="xs">Flow Block</Badge>
                    ) : sess.is_interrupted ? (
                      <Badge color="violet" size="xs">Interrupted</Badge>
                    ) : (
                      <Badge color="blue" size="xs">Focused</Badge>
                    )}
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
