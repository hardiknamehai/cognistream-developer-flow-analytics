import React from "react";
import {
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
import { formatMinutes, formatTeamName } from "../lib/format";
import type { TeamsResponse } from "../types/analytics";

interface TeamAnalyticsPageProps {
  teamsData: TeamsResponse;
  onSelectTeam: (teamId: string) => void;
}

export const TeamAnalyticsPage: React.FC<TeamAnalyticsPageProps> = ({
  teamsData,
  onSelectTeam,
}) => {
  if (teamsData.teams.length === 0) {
    return <EmptyState />;
  }

  const focusChart = teamsData.teams.map((t) => ({
    team: formatTeamName(t.team_id),
    "Focus Hours": t.total_focus_hours,
    "Flow Ratio (%)": t.flow_ratio_pct,
  }));

  const interruptionChart = teamsData.teams.map((t) => ({
    team: formatTeamName(t.team_id),
    "Interruptions / Focus Hr": t.interruptions_per_focus_hour,
    "Avg Recovery (m)": t.avg_recovery_minutes ?? 0,
  }));

  return (
    <div className="space-y-6">
      <Card className="border border-slate-800 bg-[#111827] p-4 ring-0">
        <p className="text-xs text-slate-300">
          Team-level aggregations are designed to spot systemic notification friction and meeting
          fragmentation — never to rank or surveil individual developers.
        </p>
      </Card>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <Card className="border border-slate-800 bg-[#111827] p-6 ring-0">
          <Title className="text-base font-semibold text-slate-100">
            Observed Focus Hours &amp; Flow Ratio by Team
          </Title>
          <Text className="mt-1 text-xs text-slate-400">
            Aggregated across all synthetic developers assigned to each team.
          </Text>
          <BarChart
            className="mt-6 h-64"
            data={focusChart}
            index="team"
            categories={["Focus Hours", "Flow Ratio (%)"]}
            colors={["blue", "teal"]}
            showAnimation={false}
          />
        </Card>

        <Card className="border border-slate-800 bg-[#111827] p-6 ring-0">
          <Title className="text-base font-semibold text-slate-100">
            Interruption Rate &amp; Recovery by Team
          </Title>
          <Text className="mt-1 text-xs text-slate-400">
            Higher rates indicate heavier operational alert or messaging load on that team.
          </Text>
          <BarChart
            className="mt-6 h-64"
            data={interruptionChart}
            index="team"
            categories={["Interruptions / Focus Hr", "Avg Recovery (m)"]}
            colors={["violet", "teal"]}
            showAnimation={false}
          />
        </Card>
      </div>

      <Card className="border border-slate-800 bg-[#111827] p-6 ring-0">
        <Title className="text-base font-semibold text-slate-100">
          Team Summary Table
        </Title>
        <Text className="mt-1 text-xs text-slate-400">
          Select a team row to drill into its overview metrics.
        </Text>

        <div className="mt-4 overflow-x-auto">
          <Table>
            <TableHead>
              <TableRow className="border-b border-slate-800">
                <TableHeaderCell className="text-xs text-slate-400">Team</TableHeaderCell>
                <TableHeaderCell className="text-right text-xs text-slate-400">Synthetic Devs</TableHeaderCell>
                <TableHeaderCell className="text-right text-xs text-slate-400">Focus Hours</TableHeaderCell>
                <TableHeaderCell className="text-right text-xs text-slate-400">Flow Blocks</TableHeaderCell>
                <TableHeaderCell className="text-right text-xs text-slate-400">Flow Ratio</TableHeaderCell>
                <TableHeaderCell className="text-right text-xs text-slate-400">Episodes</TableHeaderCell>
                <TableHeaderCell className="text-right text-xs text-slate-400">Int. / Hour</TableHeaderCell>
                <TableHeaderCell className="text-right text-xs text-slate-400">Avg Recovery</TableHeaderCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {teamsData.teams.map((team) => (
                <TableRow
                  key={team.team_id}
                  onClick={() => onSelectTeam(team.team_id)}
                  className="cursor-pointer border-b border-slate-800/70 transition-colors hover:bg-slate-800/50"
                >
                  <TableCell className="text-xs font-medium text-blue-300">
                    {formatTeamName(team.team_id)}
                  </TableCell>
                  <TableCell className="text-right font-mono text-xs text-slate-300">
                    {team.developer_count}
                  </TableCell>
                  <TableCell className="text-right font-mono text-xs text-slate-100">
                    {team.total_focus_hours.toFixed(1)}h
                  </TableCell>
                  <TableCell className="text-right font-mono text-xs text-teal-400">
                    {team.qualifying_flow_blocks}
                  </TableCell>
                  <TableCell className="text-right font-mono text-xs text-slate-200">
                    {team.flow_ratio_pct.toFixed(1)}%
                  </TableCell>
                  <TableCell className="text-right font-mono text-xs text-slate-300">
                    {team.interruption_episodes}
                  </TableCell>
                  <TableCell className="text-right font-mono text-xs text-violet-300">
                    {team.interruptions_per_focus_hour.toFixed(2)}
                  </TableCell>
                  <TableCell className="text-right font-mono text-xs text-slate-300">
                    {formatMinutes(team.avg_recovery_minutes)}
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
