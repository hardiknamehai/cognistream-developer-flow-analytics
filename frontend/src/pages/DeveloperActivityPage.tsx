import React from "react";
import {
  Badge,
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
import { DeveloperTimeline } from "../components/DeveloperTimeline";
import { EmptyState } from "../components/StateViews";
import {
  formatEventType,
  formatSourceName,
  formatTeamName,
  formatUtcDateTime,
} from "../lib/format";
import type { DeveloperTimelineResponse } from "../types/analytics";

interface DeveloperActivityPageProps {
  timeline: DeveloperTimelineResponse;
}

export const DeveloperActivityPage: React.FC<DeveloperActivityPageProps> = ({ timeline }) => {
  if (timeline.sessions.length === 0 && timeline.events.length === 0) {
    return (
      <EmptyState
        title="No activity found for this synthetic developer"
        description="Select a different developer or expand the date range."
      />
    );
  }

  return (
    <div className="space-y-6">
      <Card className="border border-slate-800 bg-[#111827] p-6 ring-0">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <Title className="text-base font-semibold text-slate-100">
              Activity Timeline — {timeline.developer_id}
            </Title>
            <Text className="mt-1 text-xs text-slate-400">
              {timeline.team_id ? `${formatTeamName(timeline.team_id)} team · ` : ""}
              Synthetic IDE focus windows overlaid with qualifying interruption episode markers (UTC).
            </Text>
          </div>
          <Badge color="blue" size="xs">Synthetic ID</Badge>
        </div>

        <div className="mt-6">
          <DeveloperTimeline sessions={timeline.sessions} episodes={timeline.episodes} />
        </div>
      </Card>

      <Card className="border border-slate-800 bg-[#111827] p-6 ring-0">
        <Title className="text-base font-semibold text-slate-100">
          Recent Normalized Events ({timeline.events.length})
        </Title>
        <Text className="mt-1 text-xs text-slate-400">
          Sample of raw validated events ingested from GitHub, Slack, Jira, CI/CD, and IDE adapters.
        </Text>

        <div className="mt-4 max-h-96 overflow-auto">
          <Table>
            <TableHead>
              <TableRow className="border-b border-slate-800">
                <TableHeaderCell className="text-xs text-slate-400">Timestamp</TableHeaderCell>
                <TableHeaderCell className="text-xs text-slate-400">Source</TableHeaderCell>
                <TableHeaderCell className="text-xs text-slate-400">Event Type</TableHeaderCell>
                <TableHeaderCell className="text-right text-xs text-slate-400">Duration</TableHeaderCell>
                <TableHeaderCell className="text-xs text-slate-400">Classification</TableHeaderCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {timeline.events.slice(0, 60).map((ev) => (
                <TableRow key={ev.event_id} className="border-b border-slate-800/70">
                  <TableCell className="font-mono text-xs text-slate-200">
                    {formatUtcDateTime(ev.event_time)}
                  </TableCell>
                  <TableCell className="text-xs text-slate-300">
                    {formatSourceName(ev.source)}
                  </TableCell>
                  <TableCell className="text-xs text-slate-200">
                    {formatEventType(ev.event_type)}
                  </TableCell>
                  <TableCell className="text-right font-mono text-xs text-slate-300">
                    {ev.duration_seconds > 0 ? `${(ev.duration_seconds / 60).toFixed(1)}m` : "—"}
                  </TableCell>
                  <TableCell>
                    {ev.is_interruptive ? (
                      <Badge color="violet" size="xs">Interruptive</Badge>
                    ) : (
                      <Badge color="slate" size="xs">Non-interruptive</Badge>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </Card>
    </div>
  );
};
