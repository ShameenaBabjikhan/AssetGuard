"use client";

import { AlertTriangle, CheckCircle2, Inbox, Loader2, RefreshCw } from "lucide-react";

export function LoadingState({ label = "Loading telemetry and asset records..." }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-slate-200 bg-white py-16 text-slate-500">
      <Loader2 className="mb-3 h-7 w-7 animate-spin text-blue-600" />
      <p className="text-sm font-medium">{label}</p>
    </div>
  );
}

export function EmptyState({ title = "No records found", description = "Try adjusting filters or ingesting new data.", action }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white px-6 py-14 text-center">
      <Inbox className="mb-3 h-8 w-8 text-slate-400" />
      <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
      <p className="mt-1 max-w-md text-xs text-slate-500">{description}</p>
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}

export function ErrorState({ message = "Something went wrong.", onRetry }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-rose-200 bg-rose-50 px-6 py-10 text-center">
      <AlertTriangle className="mb-2 h-7 w-7 text-rose-600" />
      <h3 className="text-sm font-semibold text-rose-900">Unable to load data</h3>
      <p className="mt-1 max-w-lg text-xs text-rose-700">{message}</p>
      {onRetry ? (
        <button
          onClick={onRetry}
          className="mt-4 inline-flex items-center gap-1.5 rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-rose-700"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Retry
        </button>
      ) : null}
    </div>
  );
}

export function SuccessBanner({ message, onDismiss }) {
  if (!message) return null;
  return (
    <div className="mb-4 flex items-center justify-between rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800">
      <div className="flex items-center gap-2">
        <CheckCircle2 className="h-4 w-4 text-emerald-600" />
        <span>{message}</span>
      </div>
      {onDismiss ? (
        <button onClick={onDismiss} className="text-emerald-700 hover:underline">
          Dismiss
        </button>
      ) : null}
    </div>
  );
}

export function HealthBadge({ category, score }) {
  const styles = {
    GOOD: "bg-emerald-50 text-emerald-700 border-emerald-200",
    WATCH: "bg-amber-50 text-amber-700 border-amber-200",
    CRITICAL: "bg-rose-50 text-rose-700 border-rose-200",
    INSUFFICIENT_DATA: "bg-slate-100 text-slate-600 border-slate-200",
  };
  const cls = styles[category] || styles.INSUFFICIENT_DATA;
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${cls}`}>
      <span>{category}</span>
      {score !== null && score !== undefined ? <span>· {score}</span> : null}
    </span>
  );
}

export function SeverityBadge({ severity }) {
  const styles = {
    CRITICAL: "bg-rose-50 text-rose-700 border-rose-200",
    WARNING: "bg-amber-50 text-amber-700 border-amber-200",
    INFO: "bg-sky-50 text-sky-700 border-sky-200",
  };
  return (
    <span className={`inline-flex rounded-full border px-2.5 py-0.5 text-xs font-semibold ${styles[severity] || styles.INFO}`}>
      {severity}
    </span>
  );
}

export function StatusBadge({ status }) {
  const styles = {
    OPEN: "bg-slate-100 text-slate-700 border-slate-200",
    ASSIGNED: "bg-blue-50 text-blue-700 border-blue-200",
    IN_PROGRESS: "bg-amber-50 text-amber-700 border-amber-200",
    COMPLETED: "bg-emerald-50 text-emerald-700 border-emerald-200",
    RESOLVED: "bg-emerald-50 text-emerald-700 border-emerald-200",
    CANCELLED: "bg-slate-100 text-slate-500 border-slate-200",
    ACTIVE: "bg-emerald-50 text-emerald-700 border-emerald-200",
    MAINTENANCE: "bg-amber-50 text-amber-700 border-amber-200",
    INACTIVE: "bg-rose-50 text-rose-700 border-rose-200",
    VALID: "bg-emerald-50 text-emerald-700 border-emerald-200",
    PARTIAL: "bg-amber-50 text-amber-700 border-amber-200",
    STALE: "bg-amber-50 text-amber-700 border-amber-200",
    QUARANTINED: "bg-rose-50 text-rose-700 border-rose-200",
  };
  return (
    <span className={`inline-flex rounded-full border px-2.5 py-0.5 text-xs font-semibold ${styles[status] || styles.OPEN}`}>
      {status}
    </span>
  );
}
