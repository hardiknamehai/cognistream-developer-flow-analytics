import React from "react";
import { AlertTriangle, Inbox, Loader2, RefreshCw } from "lucide-react";

export const LoadingState: React.FC<{ message?: string }> = ({
  message = "Loading analytics from ClickHouse...",
}) => (
  <div className="flex min-h-[280px] flex-col items-center justify-center rounded-xl border border-slate-800 bg-[#111827] p-8 text-center">
    <Loader2 className="h-7 w-7 animate-spin text-blue-400" />
    <p className="mt-3 text-sm font-medium text-slate-300">{message}</p>
  </div>
);

export const ErrorState: React.FC<{ message: string; onRetry?: () => void }> = ({
  message,
  onRetry,
}) => (
  <div className="flex min-h-[280px] flex-col items-center justify-center rounded-xl border border-rose-500/30 bg-[#111827] p-8 text-center">
    <div className="flex h-11 w-11 items-center justify-center rounded-full border border-rose-500/30 bg-rose-500/10 text-rose-400">
      <AlertTriangle className="h-5 w-5" />
    </div>
    <p className="mt-4 text-sm font-semibold text-slate-100">Unable to load live data</p>
    <p className="mt-1 max-w-md text-xs leading-relaxed text-slate-400">{message}</p>
    <p className="mt-2 text-[11px] text-slate-500">
      CogniStream does not display fabricated fallback metrics when the API is unavailable.
    </p>
    {onRetry && (
      <button
        type="button"
        onClick={onRetry}
        className="mt-4 inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3.5 py-2 text-xs font-medium text-slate-100 hover:bg-slate-700"
      >
        <RefreshCw className="h-3.5 w-3.5" />
        Retry Request
      </button>
    )}
  </div>
);

export const EmptyState: React.FC<{ title?: string; description?: string }> = ({
  title = "No matching records",
  description = "Try widening the date range or clearing active filters.",
}) => (
  <div className="flex min-h-[220px] flex-col items-center justify-center rounded-xl border border-slate-800 bg-[#111827] p-8 text-center">
    <Inbox className="h-7 w-7 text-slate-500" />
    <p className="mt-3 text-sm font-medium text-slate-200">{title}</p>
    <p className="mt-1 max-w-sm text-xs text-slate-400">{description}</p>
  </div>
);
