"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertOctagon, ArrowRight, CheckCircle2, ClipboardList, Cpu, ShieldAlert } from "lucide-react";
import AppShell from "../../components/AppShell";
import { EmptyState, ErrorState, HealthBadge, LoadingState, SeverityBadge, StatusBadge } from "../../components/UiStates";
import { useAuth } from "../../hooks/useAuth";
import { api } from "../../services/api";

const BAND_COLORS = {
  Good: "#10b981",
  Watch: "#f59e0b",
  Critical: "#ef4444",
  "Insufficient Data": "#94a3b8",
};

function KpiCard({ label, value, icon: Icon, accent = "text-blue-600 bg-blue-50" }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium text-slate-500">{label}</span>
        <div className={`rounded-lg p-2 ${accent}`}>
          <Icon className="h-4 w-4" />
        </div>
      </div>
      <div className="mt-2 text-2xl font-bold text-slate-900">{value}</div>
    </div>
  );
}

export default function DashboardPage() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const fetchDashboard = useCallback(async () => {
    if (!user) return;
    setError("");
    try {
      let res;
      if (user.role === "ADMIN") res = await api.getAdminDashboard();
      else if (user.role === "MAINTENANCE_MANAGER") res = await api.getManagerDashboard();
      else res = await api.getTechnicianDashboard();
      setData(res);
    } catch (err) {
      setError(err.message || "Failed to load dashboard");
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    fetchDashboard();
  }, [fetchDashboard]);

  return (
    <AppShell
      title="Operations Overview"
      subtitle={user ? `Signed in as ${user.name} (${user.role.replace("_", " ")})` : ""}
      onRealtimeEvent={() => fetchDashboard()}
    >
      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={fetchDashboard} />
      ) : !data ? (
        <EmptyState />
      ) : user?.role === "TECHNICIAN" ? (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard label="Assigned Tasks" value={data.kpis.assigned_tasks} icon={ClipboardList} />
            <KpiCard label="High / Critical Priority" value={data.kpis.high_priority_tasks} icon={ShieldAlert} accent="text-rose-600 bg-rose-50" />
            <KpiCard label="In Progress" value={data.kpis.in_progress_tasks} icon={Cpu} accent="text-amber-600 bg-amber-50" />
            <KpiCard label="Completed Tasks" value={data.kpis.completed_tasks} icon={CheckCircle2} accent="text-emerald-600 bg-emerald-50" />
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-900">Active Assigned Work Orders</h2>
              <Link href="/work-orders" className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:underline">
                Manage Work Orders <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
            {data.assigned_work_orders.length === 0 ? (
              <EmptyState title="No active assignments" description="You currently have no open assigned maintenance tasks." />
            ) : (
              <div className="divide-y divide-slate-100">
                {data.assigned_work_orders.map((wo) => (
                  <div key={wo.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                    <div>
                      <div className="text-sm font-semibold text-slate-900">{wo.work_order_code} · {wo.title}</div>
                      <div className="text-xs text-slate-500">Asset: {wo.asset_code} ({wo.asset_name})</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <SeverityBadge severity={wo.priority === "CRITICAL" ? "CRITICAL" : wo.priority === "HIGH" ? "WARNING" : "INFO"} />
                      <StatusBadge status={wo.status} />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <KpiCard label="Total Assets" value={data.kpis.total_assets} icon={Cpu} />
            <KpiCard label="Healthy (Good)" value={data.kpis.healthy_assets} icon={CheckCircle2} accent="text-emerald-600 bg-emerald-50" />
            <KpiCard label="Watch Band" value={data.kpis.watch_assets} icon={ShieldAlert} accent="text-amber-600 bg-amber-50" />
            <KpiCard label="Critical Assets" value={data.kpis.critical_assets} icon={AlertOctagon} accent="text-rose-600 bg-rose-50" />
            <KpiCard
              label="Open Work Orders"
              value={data.kpis.open_work_orders ?? data.kpis.pending_work_orders ?? 0}
              icon={ClipboardList}
            />
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <h2 className="mb-4 text-sm font-semibold text-slate-900">Asset Fleet by Health Band</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.health_distribution}>
                    <XAxis dataKey="band" tick={{ fontSize: 12 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                      {data.health_distribution.map((entry) => (
                        <Cell key={entry.band} fill={BAND_COLORS[entry.band] || "#3b82f6"} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-900">Upcoming Predicted Failures</h2>
                <Link href="/predictions" className="text-xs font-semibold text-blue-600 hover:underline">
                  View AI Metrics
                </Link>
              </div>
              {data.upcoming_predicted_failures.length === 0 ? (
                <EmptyState title="No imminent failures predicted" description="All monitored assets are currently operating within low risk bounds." />
              ) : (
                <div className="space-y-3">
                  {data.upcoming_predicted_failures.map((asset) => (
                    <Link
                      key={asset.id}
                      href={`/assets/${asset.id}`}
                      className="flex items-center justify-between rounded-lg border border-slate-200 p-3 hover:bg-slate-50"
                    >
                      <div>
                        <div className="text-sm font-semibold text-slate-900">
                          {asset.asset_code} · {asset.name}
                        </div>
                        <div className="text-xs text-slate-500">
                          Failure Prob: {Math.round((asset.latest_failure_probability || 0) * 100)}%
                          {asset.latest_rul_days ? ` · Est. RUL: ${asset.latest_rul_days} days` : ""}
                        </div>
                      </div>
                      <HealthBadge category={asset.latest_risk_category} score={asset.latest_health_score} />
                    </Link>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-900">Active Grouped Alerts</h2>
                <Link href="/alerts" className="text-xs font-semibold text-blue-600 hover:underline">
                  All Alerts
                </Link>
              </div>
              {data.recent_alerts.length === 0 ? (
                <EmptyState title="No open alerts" description="System telemetry has not triggered any unresolved alerts." />
              ) : (
                <div className="divide-y divide-slate-100">
                  {data.recent_alerts.slice(0, 6).map((alert) => (
                    <div key={alert.id} className="flex items-start justify-between gap-3 py-2.5">
                      <div>
                        <div className="text-xs font-semibold text-slate-900">{alert.title}</div>
                        <div className="text-[11px] text-slate-500">{alert.description}</div>
                      </div>
                      <div className="flex shrink-0 items-center gap-2">
                        <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600">
                          ×{alert.occurrence_count}
                        </span>
                        <SeverityBadge severity={alert.severity} />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-900">Open Work Orders</h2>
                <Link href="/work-orders" className="text-xs font-semibold text-blue-600 hover:underline">
                  Manage
                </Link>
              </div>
              {(data.open_work_orders || data.pending_work_orders || []).length === 0 ? (
                <EmptyState title="No open work orders" description="Create work orders from active alerts." />
              ) : (
                <div className="divide-y divide-slate-100">
                  {(data.open_work_orders || data.pending_work_orders).slice(0, 6).map((wo) => (
                    <div key={wo.id} className="flex items-center justify-between gap-3 py-2.5">
                      <div>
                        <div className="text-xs font-semibold text-slate-900">{wo.work_order_code} · {wo.title}</div>
                        <div className="text-[11px] text-slate-500">
                          {wo.asset_code} · {wo.assigned_technician_name || "Unassigned"}
                        </div>
                      </div>
                      <StatusBadge status={wo.status} />
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
