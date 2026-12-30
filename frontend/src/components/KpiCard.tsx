import React from "react";
import { Card } from "@tremor/react";

interface KpiCardProps {
  label: string;
  value: string;
  hint: string;
  accent?: "blue" | "violet" | "teal" | "slate";
  icon?: React.ReactNode;
}

const ACCENT_RING: Record<NonNullable<KpiCardProps["accent"]>, string> = {
  blue: "text-blue-400 bg-blue-500/10 border-blue-500/20",
  violet: "text-violet-400 bg-violet-500/10 border-violet-500/20",
  teal: "text-teal-400 bg-teal-500/10 border-teal-500/20",
  slate: "text-slate-300 bg-slate-700/30 border-slate-600/30",
};

export const KpiCard: React.FC<KpiCardProps> = ({
  label,
  value,
  hint,
  accent = "blue",
  icon,
}) => {
  return (
    <Card className="border border-slate-800 bg-[#111827] p-5 ring-0">
      <div className="flex items-start justify-between gap-2">
        <p className="text-xs font-medium uppercase tracking-wider text-slate-400">{label}</p>
        {icon && (
          <span className={`flex h-8 w-8 items-center justify-center rounded-lg border ${ACCENT_RING[accent]}`}>
            {icon}
          </span>
        )}
      </div>
      <p className="mt-3 text-2xl font-semibold tracking-tight text-slate-50">{value}</p>
      <p className="mt-1.5 text-xs text-slate-400">{hint}</p>
    </Card>
  );
};
