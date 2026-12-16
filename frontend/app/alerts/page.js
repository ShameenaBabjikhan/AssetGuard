"use client";

import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, ClipboardPlus, X } from "lucide-react";
import AppShell from "../../components/AppShell";
import { EmptyState, ErrorState, LoadingState, SeverityBadge, StatusBadge, SuccessBanner } from "../../components/UiStates";
import { api } from "../../services/api";

export default function AlertsPage() {
  const [alerts, setAlerts] = useState([]);
  const [technicians, setTechnicians] = useState([]);
  const [statusFilter, setStatusFilter] = useState("OPEN");
  const [severityFilter, setSeverityFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [selectedAlert, setSelectedAlert] = useState(null);
  const [woForm, setWoForm] = useState({ title: "", description: "", priority: "HIGH", assigned_technician_id: "" });

  const loadData = useCallback(async () => {
    setError("");
    try {
      const [alertsRes, techsRes] = await Promise.all([
        api.getAlerts({ status: statusFilter, severity: severityFilter }),
        api.getTechnicians().catch(() => []),
      ]);
      setAlerts(alertsRes);
      setTechnicians(techsRes);
    } catch (err) {
      setError(err.message || "Failed to load alerts");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, severityFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleResolve = async (id) => {
    try {
      await api.resolveAlert(id);
      setSuccess("Alert marked as RESOLVED.");
      loadData();
    } catch (err) {
      setError(err.message);
    }
  };

  const openCreateWoModal = (alert) => {
    setSelectedAlert(alert);
    setWoForm({
      title: `Resolve ${alert.alert_type} on ${alert.asset_code}`,
      description: alert.description,
      priority: alert.severity === "CRITICAL" ? "CRITICAL" : "HIGH",
      assigned_technician_id: technicians[0] ? String(technicians[0].id) : "",
    });
  };

  const handleCreateWorkOrder = async (e) => {
    e.preventDefault();
    try {
      await api.createWorkOrder({
        asset_id: selectedAlert.asset_id,
        alert_id: selectedAlert.id,
        title: woForm.title,
        description: woForm.description,
        priority: woForm.priority,
        assigned_technician_id: woForm.assigned_technician_id ? Number(woForm.assigned_technician_id) : null,
      });
      setSelectedAlert(null);
      setSuccess("Work order created from alert.");
      loadData();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <AppShell
      title="Alerts Management"
      subtitle="Grouped active alerts with occurrence counts and one-click work order escalation"
      onRealtimeEvent={() => loadData()}
    >
      <SuccessBanner message={success} onDismiss={() => setSuccess("")} />

      <div className="mb-5 flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-4">
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm">
          <option value="">All Statuses</option>
          <option value="OPEN">OPEN</option>
          <option value="RESOLVED">RESOLVED</option>
        </select>
        <select value={severityFilter} onChange={(e) => setSeverityFilter(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm">
          <option value="">All Severities</option>
          <option value="CRITICAL">CRITICAL</option>
          <option value="WARNING">WARNING</option>
          <option value="INFO">INFO</option>
        </select>
      </div>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadData} />
      ) : alerts.length === 0 ? (
        <EmptyState title="No matching alerts" description="No alerts found for the current filters." />
      ) : (
        <div className="space-y-3">
          {alerts.map((alert) => (
            <div key={alert.id} className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-4">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <SeverityBadge severity={alert.severity} />
                  <StatusBadge status={alert.status} />
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">
                    Occurrences: {alert.occurrence_count}
                  </span>
                  <span className="text-xs font-semibold text-blue-600">{alert.asset_code}</span>
                </div>
                <h3 className="text-sm font-semibold text-slate-900">{alert.title}</h3>
                <p className="text-xs text-slate-600">{alert.description}</p>
                <p className="text-[11px] text-slate-400">
                  First detected: {new Date(alert.created_at).toLocaleString()} · Last detected: {new Date(alert.last_detected_at).toLocaleString()}
                </p>
              </div>

              {alert.status === "OPEN" ? (
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => openCreateWoModal(alert)}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
                  >
                    <ClipboardPlus className="h-3.5 w-3.5" /> Create Work Order
                  </button>
                  <button
                    onClick={() => handleResolve(alert.id)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" /> Resolve
                  </button>
                </div>
              ) : null}
            </div>
          ))}
        </div>
      )}

      {selectedAlert ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-base font-bold">Create Work Order from Alert</h3>
              <button onClick={() => setSelectedAlert(null)}><X className="h-4 w-4 text-slate-500" /></button>
            </div>
            <form onSubmit={handleCreateWorkOrder} className="space-y-3 text-sm">
              <input required value={woForm.title} onChange={(e) => setWoForm({ ...woForm, title: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              <textarea required rows={3} value={woForm.description} onChange={(e) => setWoForm({ ...woForm, description: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              <div className="grid grid-cols-2 gap-3">
                <select value={woForm.priority} onChange={(e) => setWoForm({ ...woForm, priority: e.target.value })} className="rounded-lg border border-slate-300 px-3 py-2">
                  <option value="LOW">LOW</option>
                  <option value="MEDIUM">MEDIUM</option>
                  <option value="HIGH">HIGH</option>
                  <option value="CRITICAL">CRITICAL</option>
                </select>
                <select value={woForm.assigned_technician_id} onChange={(e) => setWoForm({ ...woForm, assigned_technician_id: e.target.value })} className="rounded-lg border border-slate-300 px-3 py-2">
                  <option value="">Unassigned</option>
                  {technicians.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
                </select>
              </div>
              <button type="submit" className="w-full rounded-lg bg-blue-600 py-2 font-semibold text-white hover:bg-blue-700">Create Work Order</button>
            </form>
          </div>
        </div>
      ) : null}
    </AppShell>
  );
}
