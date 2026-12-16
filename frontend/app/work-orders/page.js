"use client";

import { useCallback, useEffect, useState } from "react";
import { CheckSquare, Play, Plus, UserCheck, X } from "lucide-react";
import AppShell from "../../components/AppShell";
import { EmptyState, ErrorState, LoadingState, SeverityBadge, StatusBadge, SuccessBanner } from "../../components/UiStates";
import { useAuth } from "../../hooks/useAuth";
import { api } from "../../services/api";

export default function WorkOrdersPage() {
  const { user } = useAuth();
  const [workOrders, setWorkOrders] = useState([]);
  const [history, setHistory] = useState([]);
  const [assets, setAssets] = useState([]);
  const [technicians, setTechnicians] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [showCreate, setShowCreate] = useState(false);
  const [createForm, setCreateForm] = useState({ asset_id: "", title: "", description: "", priority: "MEDIUM", assigned_technician_id: "" });

  const [completingWo, setCompletingWo] = useState(null);
  const [completeForm, setCompleteForm] = useState({
    problem_identified: "",
    work_performed: "",
    parts_replaced: "",
    technician_notes: "",
  });

  const canManage = ["ADMIN", "MAINTENANCE_MANAGER"].includes(user?.role);

  const loadData = useCallback(async () => {
    setError("");
    try {
      const [woRes, histRes, assetsRes, techRes] = await Promise.all([
        api.getWorkOrders({ status: statusFilter }),
        api.getMaintenanceHistory(),
        api.getAssets(),
        canManage ? api.getTechnicians() : Promise.resolve([]),
      ]);
      setWorkOrders(woRes);
      setHistory(histRes);
      setAssets(assetsRes);
      setTechnicians(techRes);
      if (assetsRes.length > 0 && !createForm.asset_id) {
        setCreateForm((prev) => ({ ...prev, asset_id: String(assetsRes[0].id) }));
      }
    } catch (err) {
      setError(err.message || "Failed to load work orders");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, canManage]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (user) loadData();
  }, [user, loadData]);

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await api.createWorkOrder({
        ...createForm,
        asset_id: Number(createForm.asset_id),
        assigned_technician_id: createForm.assigned_technician_id ? Number(createForm.assigned_technician_id) : null,
      });
      setShowCreate(false);
      setSuccess("Work order created.");
      loadData();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleAssign = async (woId, techId) => {
    if (!techId) return;
    try {
      await api.assignWorkOrder(woId, Number(techId));
      setSuccess("Technician assigned.");
      loadData();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleStart = async (woId) => {
    try {
      await api.updateWorkOrderStatus(woId, "IN_PROGRESS");
      setSuccess("Work order marked IN_PROGRESS.");
      loadData();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleComplete = async (e) => {
    e.preventDefault();
    try {
      await api.completeWorkOrder(completingWo.id, completeForm);
      setCompletingWo(null);
      setCompleteForm({ problem_identified: "", work_performed: "", parts_replaced: "", technician_notes: "" });
      setSuccess("Work order completed and maintenance history updated.");
      loadData();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <AppShell
      title="Work Orders & Maintenance Lifecycle"
      subtitle="Assign technicians, track field repairs, and log permanent maintenance history"
      onRealtimeEvent={() => loadData()}
    >
      <SuccessBanner message={success} onDismiss={() => setSuccess("")} />

      <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4">
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm">
          <option value="">All Work Order Statuses</option>
          <option value="OPEN">OPEN</option>
          <option value="ASSIGNED">ASSIGNED</option>
          <option value="IN_PROGRESS">IN_PROGRESS</option>
          <option value="COMPLETED">COMPLETED</option>
          <option value="CANCELLED">CANCELLED</option>
        </select>

        {canManage ? (
          <button
            onClick={() => setShowCreate(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
          >
            <Plus className="h-4 w-4" /> New Work Order
          </button>
        ) : null}
      </div>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadData} />
      ) : (
        <div className="space-y-6">
          {workOrders.length === 0 ? (
            <EmptyState title="No work orders found" description="No maintenance work orders match this filter." />
          ) : (
            <div className="space-y-3">
              {workOrders.map((wo) => (
                <div key={wo.id} className="rounded-xl border border-slate-200 bg-white p-4">
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-xs font-bold text-slate-900">{wo.work_order_code}</span>
                        <StatusBadge status={wo.status} />
                        <SeverityBadge severity={wo.priority === "CRITICAL" ? "CRITICAL" : wo.priority === "HIGH" ? "WARNING" : "INFO"} />
                        <span className="text-xs font-semibold text-blue-600">{wo.asset_code} · {wo.asset_name}</span>
                      </div>
                      <h3 className="text-sm font-semibold text-slate-900">{wo.title}</h3>
                      <p className="text-xs text-slate-600">{wo.description}</p>
                      <p className="text-[11px] text-slate-400">
                        Technician: {wo.assigned_technician_name || "Unassigned"} · Created: {new Date(wo.created_at).toLocaleString()}
                      </p>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      {canManage && ["OPEN", "ASSIGNED", "IN_PROGRESS"].includes(wo.status) ? (
                        <div className="flex items-center gap-1">
                          <UserCheck className="h-3.5 w-3.5 text-slate-400" />
                          <select
                            value={wo.assigned_technician_id || ""}
                            onChange={(e) => handleAssign(wo.id, e.target.value)}
                            className="rounded-lg border border-slate-300 px-2 py-1 text-xs"
                          >
                            <option value="">Assign Technician...</option>
                            {technicians.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
                          </select>
                        </div>
                      ) : null}

                      {wo.status === "ASSIGNED" ? (
                        <button
                          onClick={() => handleStart(wo.id)}
                          className="inline-flex items-center gap-1 rounded-lg bg-amber-500 px-3 py-1.5 text-xs font-semibold text-white hover:bg-amber-600"
                        >
                          <Play className="h-3.5 w-3.5" /> Start Work
                        </button>
                      ) : null}

                      {["ASSIGNED", "IN_PROGRESS"].includes(wo.status) ? (
                        <button
                          onClick={() => setCompletingWo(wo)}
                          className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                        >
                          <CheckSquare className="h-3.5 w-3.5" /> Complete & Log
                        </button>
                      ) : null}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}

          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="mb-3 text-sm font-semibold text-slate-900">Completed Maintenance History</h2>
            {history.length === 0 ? (
              <EmptyState title="No maintenance history recorded yet" />
            ) : (
              <div className="divide-y divide-slate-100">
                {history.map((h) => (
                  <div key={h.id} className="py-3 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-slate-900">
                        {h.work_order_code} · {h.asset_code} ({h.asset_name})
                      </span>
                      <span className="text-slate-400">
                        {h.technician_name} · {new Date(h.maintenance_date).toLocaleString()}
                      </span>
                    </div>
                    <p className="mt-1 text-slate-700"><strong>Problem:</strong> {h.problem_identified}</p>
                    <p className="text-slate-700"><strong>Work Performed:</strong> {h.work_performed}</p>
                    {h.parts_replaced ? <p className="text-slate-500"><strong>Parts Replaced:</strong> {h.parts_replaced}</p> : null}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {showCreate ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-base font-bold">Create Work Order</h3>
              <button onClick={() => setShowCreate(false)}><X className="h-4 w-4 text-slate-500" /></button>
            </div>
            <form onSubmit={handleCreate} className="space-y-3 text-sm">
              <select required value={createForm.asset_id} onChange={(e) => setCreateForm({ ...createForm, asset_id: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2">
                {assets.map((a) => <option key={a.id} value={a.id}>{a.asset_code} · {a.name}</option>)}
              </select>
              <input required placeholder="Work Order Title" value={createForm.title} onChange={(e) => setCreateForm({ ...createForm, title: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              <textarea required rows={3} placeholder="Problem description..." value={createForm.description} onChange={(e) => setCreateForm({ ...createForm, description: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              <div className="grid grid-cols-2 gap-3">
                <select value={createForm.priority} onChange={(e) => setCreateForm({ ...createForm, priority: e.target.value })} className="rounded-lg border border-slate-300 px-3 py-2">
                  <option value="LOW">LOW</option>
                  <option value="MEDIUM">MEDIUM</option>
                  <option value="HIGH">HIGH</option>
                  <option value="CRITICAL">CRITICAL</option>
                </select>
                <select value={createForm.assigned_technician_id} onChange={(e) => setCreateForm({ ...createForm, assigned_technician_id: e.target.value })} className="rounded-lg border border-slate-300 px-3 py-2">
                  <option value="">Unassigned</option>
                  {technicians.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
                </select>
              </div>
              <button type="submit" className="w-full rounded-lg bg-blue-600 py-2 font-semibold text-white hover:bg-blue-700">Create Work Order</button>
            </form>
          </div>
        </div>
      ) : null}

      {completingWo ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-base font-bold">Complete {completingWo.work_order_code}</h3>
              <button onClick={() => setCompletingWo(null)}><X className="h-4 w-4 text-slate-500" /></button>
            </div>
            <form onSubmit={handleComplete} className="space-y-3 text-sm">
              <textarea required rows={2} placeholder="Problem identified" value={completeForm.problem_identified} onChange={(e) => setCompleteForm({ ...completeForm, problem_identified: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              <textarea required rows={3} placeholder="Work performed" value={completeForm.work_performed} onChange={(e) => setCompleteForm({ ...completeForm, work_performed: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              <input placeholder="Parts replaced (optional)" value={completeForm.parts_replaced} onChange={(e) => setCompleteForm({ ...completeForm, parts_replaced: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              <textarea rows={2} placeholder="Technician notes (optional)" value={completeForm.technician_notes} onChange={(e) => setCompleteForm({ ...completeForm, technician_notes: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              <button type="submit" className="w-full rounded-lg bg-emerald-600 py-2 font-semibold text-white hover:bg-emerald-700">Close Work Order & Save History</button>
            </form>
          </div>
        </div>
      ) : null}
    </AppShell>
  );
}
