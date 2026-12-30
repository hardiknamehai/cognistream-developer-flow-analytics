import React from "react";
import type { FlowSessionItem, InterruptionEpisodeItem } from "../types/analytics";
import { formatShortDate, formatSourceName, formatUtcTime } from "../lib/format";

interface DeveloperTimelineProps {
  sessions: FlowSessionItem[];
  episodes: InterruptionEpisodeItem[];
}

const DAY_START_HOUR = 7;
const DAY_END_HOUR = 20;
const DAY_SPAN_MINUTES = (DAY_END_HOUR - DAY_START_HOUR) * 60;

function minutesFromDayStart(isoTimestamp: string): number {
  const dt = new Date(isoTimestamp);
  return (dt.getUTCHours() - DAY_START_HOUR) * 60 + dt.getUTCMinutes();
}

function clampPct(value: number): number {
  return Math.max(0, Math.min(100, value));
}

export const DeveloperTimeline: React.FC<DeveloperTimelineProps> = ({ sessions, episodes }) => {
  const dates = Array.from(
    new Set([
      ...sessions.map((s) => s.session_date),
      ...episodes.map((e) => e.episode_date),
    ])
  ).sort((a, b) => (a < b ? 1 : -1));

  const ticks = [8, 10, 12, 14, 16, 18];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-4 text-[11px] text-slate-400">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-4 rounded-sm bg-teal-500/80" /> Flow block (90+ min uninterrupted)
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-4 rounded-sm bg-blue-500/75" /> Uninterrupted session
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-4 rounded-sm bg-violet-500/75" /> Interrupted session
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-3 w-1 rounded-full bg-amber-400" /> Interruption episode marker
        </span>
      </div>

      <div className="grid grid-cols-[76px_1fr] items-center gap-3 text-[11px] text-slate-500">
        <span>Date (UTC)</span>
        <div className="relative h-4">
          {ticks.map((hour) => {
            const left = clampPct(((hour - DAY_START_HOUR) / (DAY_END_HOUR - DAY_START_HOUR)) * 100);
            return (
              <span
                key={hour}
                style={{ left: `${left}%` }}
                className="absolute -translate-x-1/2 font-mono"
              >
                {String(hour).padStart(2, "0")}:00
              </span>
            );
          })}
        </div>
      </div>

      <div className="space-y-2.5">
        {dates.slice(0, 10).map((day) => {
          const daySessions = sessions.filter((s) => s.session_date === day);
          const dayEpisodes = episodes.filter((e) => e.episode_date === day);

          return (
            <div key={day} className="grid grid-cols-[76px_1fr] items-center gap-3">
              <span className="text-xs font-medium text-slate-300">{formatShortDate(day)}</span>
              <div className="relative h-9 rounded-lg border border-slate-800 bg-slate-950/70">
                {ticks.map((hour) => {
                  const left = clampPct(
                    ((hour - DAY_START_HOUR) / (DAY_END_HOUR - DAY_START_HOUR)) * 100
                  );
                  return (
                    <div
                      key={hour}
                      style={{ left: `${left}%` }}
                      className="absolute inset-y-0 w-px bg-slate-800/70"
                    />
                  );
                })}

                {daySessions.map((sess) => {
                  const startPct = clampPct(
                    (minutesFromDayStart(sess.session_start) / DAY_SPAN_MINUTES) * 100
                  );
                  const endPct = clampPct(
                    (minutesFromDayStart(sess.session_end) / DAY_SPAN_MINUTES) * 100
                  );
                  const widthPct = Math.max(1.2, endPct - startPct);
                  const color = sess.is_flow_block
                    ? "bg-teal-500/75 border-teal-400/50"
                    : sess.is_interrupted
                    ? "bg-violet-500/65 border-violet-400/40"
                    : "bg-blue-500/70 border-blue-400/40";

                  return (
                    <div
                      key={sess.session_id}
                      style={{ left: `${startPct}%`, width: `${widthPct}%` }}
                      title={`${formatUtcTime(sess.session_start)}–${formatUtcTime(sess.session_end)} UTC | Active: ${sess.active_minutes.toFixed(1)}m | Interruptions: ${sess.interruption_count}${sess.is_flow_block ? " | Flow block" : ""}`}
                      className={`absolute top-1.5 bottom-1.5 rounded border ${color}`}
                    />
                  );
                })}

                {dayEpisodes.map((ep) => {
                  const leftPct = clampPct(
                    (minutesFromDayStart(ep.episode_start) / DAY_SPAN_MINUTES) * 100
                  );
                  return (
                    <div
                      key={ep.episode_id}
                      style={{ left: `${leftPct}%` }}
                      title={`${formatUtcTime(ep.episode_start)} UTC | ${formatSourceName(ep.primary_source)} (${ep.alert_count} alert${ep.alert_count > 1 ? "s" : ""})${ep.recovery_minutes !== null ? ` | Recovery: ${ep.recovery_minutes.toFixed(1)}m` : " | No observed return"}`}
                      className="absolute top-0.5 bottom-0.5 z-10 w-1 -translate-x-1/2 rounded-full bg-amber-400 shadow"
                    />
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
