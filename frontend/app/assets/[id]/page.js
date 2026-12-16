"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertTriangle, ArrowLeft, BrainCircuit, Clock, Play, Wrench } from "lucide-react";
import AppShell from "../../../components/AppShell";
import {
  EmptyState,
  ErrorState,
  HealthBadge,
  LoadingState,
  SeverityBadge,
  StatusBadge,
  SuccessBanner,
} from "../../../components/UiStates";
import { useAuth } from "../../../hooks/useAuth";
import { api } from "../../../services/api";

function TrendCard({ title, data, dataKey, color, unit }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4">
      <div className="mb-3 flex items-center justify-between">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-600">{title}</h3>
        <span className="text-xs text-slate-400">{unit}</span>
      </div>
      {data.length === 0 ? (
        <div className="flex h-44 items-center justify-center text-xs text-slate-400">No readings yet</div>
      ) : (
        <div className="h-44">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="timeLabel" tick={{ fontSize: 10 }} />
              <YAxis tick={{ fontSize: 10 }} width={36} />
              <Tooltip />
              <Line type="monotone" dataKey={dataKey} stroke={color} strokeWidth={2} dot={false} connectNulls />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}

export default function AssetDetailsPage() {
  const params = useParams();
  const assetId = params?.id;
  const { user } = useAuth();

  const [asset, setAsset] = useState(null);
  const [readings, setReadings] = useState([]);
  const [explanation, setExplanation] = useState(null);
  const [rul, setRul] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [workOrders, setWorkOrders] = useState([]);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadAll = useCallback(async () => {
    if (!assetId) return;
    setError("");
    try {
      const [assetRes, readingsRes, alertsRes, woRes, histRes, rulRes] = await Promise.all([
        api.getAsset(assetId),
        api.getAssetReadings(assetId, 60),
        api.getAlerts({ asset_id: assetId }),
        api.getWorkOrders({ asset_id: assetId }),
        api.getAssetHistory(assetId),
        api.getPredictionRul(assetId),
      ]);
      setAsset(assetRes);
      setReadings(readingsRes);
      setAlerts(alertsRes);
      setWorkOrders(woRes);
      setHistory(histRes);
      setRul(rulRes);

      try {
        const expRes = await api.getPredictionExplanation(assetId);
        setExplanation(expRes);
      } catch {
        setExplanation(null);
      }
    } catch (err) {
      setError(err.message || "Failed to load asset details");
    } finally {
      setLoading(false);
    }
  }, [assetId]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleRunPrediction = async () => {
    try {
      await api.runPrediction(assetId);
      setSuccess("Re-ran ML failure classifier, SHAP explainer, and RUL prognostics.");
      loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleStatusChange = async (newStatus) => {
    try {
      await api.updateAssetStatus(assetId, newStatus);
      setSuccess(`Updated asset status to ${newStatus}.`);
      loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const chartData = [...readings]
    .filter((r) => r.validation_status !== "QUARANTINED")
    .reverse()
    .map((r) => ({
      ...r,
      timeLabel: new Date(r.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    }));

  const shapChartData = (explanation?.shap_explanation || []).slice(0, 6).map((item) => ({
    name: item.label || item.feature,
    shap: item.shap_value,
    impact: item.impact,
  }));

  return (
    <AppShell
      title={asset ? `${asset.asset_code} · ${asset.name}` : "Asset Health Details"}
      subtitle={asset ? `${asset.asset_type} · ${asset.manufacturer} ${asset.model} · ${asset.location}` : ""}
      onRealtimeEvent={(evt) => {
        if (!evt?.data?.asset_id || String(evt.data.asset_id) === String(assetId)) {
          loadAll();
        }
      }}
    >
      <div className="mb-4 flex items-center justify-between">
        <Link href="/assets" className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-slate-900">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Assets
        </Link>

        {asset && ["ADMIN", "MAINTENANCE_MANAGER"].includes(user?.role) ? (
          <div className="flex items-center gap-2">
            <button
              onClick={handleRunPrediction}
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
            >
              <Play className="h-3.5 w-3.5" /> Run AI Assessment
            </button>
            {user?.role === "ADMIN" ? (
              <select
                value={asset.operational_status}
                onChange={(e) => handleStatusChange(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold"
              >
                <option value="ACTIVE">ACTIVE</option>
                <option value="MAINTENANCE">MAINTENANCE</option>
                <option value="INACTIVE">INACTIVE</option>
              </select>
            ) : null}
          </div>
        ) : null}
      </div>

      <SuccessBanner message={success} onDismiss={() => setSuccess("")} />

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadAll} />
      ) : !asset ? (
        <EmptyState title="Asset not found" />
      ) : (
        <div className="space-y-6">
          {asset.is_data_stale ? (
            <div className="flex items-center gap-2.5 rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-xs font-medium text-amber-900">
              <Clock className="h-4 w-4 shrink-0 text-amber-600" />
              <span>
                Sensor data delayed — last reading received at{" "}
                {asset.last_reading_at ? new Date(asset.last_reading_at).toLocaleString() : "unknown"}.
                Predictions are flagged until fresh telemetry arrives.
              </span>
            </div>
          ) : null}

          {/* Top Summary Cards */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs font-medium text-slate-500">Health Score</div>
              <div className="mt-2 flex items-center justify-between">
                <span className="text-2xl font-bold text-slate-900">
                  {asset.latest_health_score !== null ? `${asset.latest_health_score}/100` : "—"}
                </span>
                <HealthBadge category={asset.latest_risk_category} />
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs font-medium text-slate-500">7-Day Failure Probability</div>
              <div className="mt-2 text-2xl font-bold text-slate-900">
                {asset.latest_failure_probability !== null
                  ? `${(asset.latest_failure_probability * 100).toFixed(1)}%`
                  : "Insufficient Data"}
              </div>
              <div className="mt-1 text-[11px] text-slate-400">
                Validated readings: {asset.valid_readings_count} (min {asset.min_readings_for_ml} for ML)
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs font-medium text-slate-500">Estimated Remaining Useful Life</div>
              <div className="mt-2 text-2xl font-bold text-slate-900">
                {rul?.estimated_remaining_days ? `${rul.estimated_remaining_days} days` : "Unavailable"}
              </div>
              <div className="mt-1 text-[11px] text-slate-400">{rul?.estimation_method || "Prognostics regression"}</div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs font-medium text-slate-500">Asset Metadata</div>
              <div className="mt-2 flex items-center gap-2">
                <StatusBadge status={asset.operational_status} />
                <span className="text-xs text-slate-600">SN: {asset.serial_number}</span>
              </div>
              <div className="mt-1 text-[11px] text-slate-400">Installed: {asset.install_date}</div>
            </div>
          </div>

          {/* 4 Sensor Trend Charts */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <TrendCard title="Temperature Trend" data={chartData} dataKey="temperature" color="#ef4444" unit="°C" />
            <TrendCard title="Vibration Trend" data={chartData} dataKey="vibration" color="#f59e0b" unit="mm/s" />
            <TrendCard title="Pressure Trend" data={chartData} dataKey="pressure" color="#3b82f6" unit="bar" />
            <TrendCard title="Power Consumption Trend" data={chartData} dataKey="power" color="#10b981" unit="kW" />
          </div>

          {/* SHAP Explainability & AI Recommendation */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <div className="mb-3 flex items-center gap-2">
                <BrainCircuit className="h-4 w-4 text-blue-600" />
                <h2 className="text-sm font-semibold text-slate-900">SHAP Feature Contribution Analysis</h2>
              </div>
              {shapChartData.length === 0 ? (
                <EmptyState
                  title="SHAP explanation unavailable"
                  description="At least 3 complete validated sensor readings are required before ML feature attributions are computed."
                />
              ) : (
                <>
                  <div className="h-52">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={shapChartData} layout="vertical" margin={{ left: 30 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis type="number" tick={{ fontSize: 10 }} />
                        <YAxis type="category" dataKey="name" width={140} tick={{ fontSize: 11 }} />
                        <Tooltip />
                        <Bar dataKey="shap" radius={[0, 4, 4, 0]}>
                          {shapChartData.map((entry) => (
                            <Cell
                              key={entry.name}
                              fill={entry.shap >= 0 ? "#ef4444" : "#10b981"}
                            />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                  <ul className="mt-3 space-y-1 text-xs text-slate-600">
                    {(explanation?.shap_explanation || []).slice(0, 4).map((f) => (
                      <li key={f.feature}>• {f.description}</li>
                    ))}
                  </ul>
                </>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <div className="mb-3 flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Wrench className="h-4 w-4 text-blue-600" />
                  <h2 className="text-sm font-semibold text-slate-900">AI Maintenance Recommendation</h2>
                </div>
                {explanation?.recommendation_source ? (
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-semibold uppercase text-slate-600">
                    Source: {explanation.recommendation_source}
                  </span>
                ) : null}
              </div>
              <p className="rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm leading-relaxed text-slate-700">
                {explanation?.recommendation ||
                  "Collecting baseline sensor history before generating AI maintenance guidance."}
              </p>
              {rul?.limitation_note ? (
                <p className="mt-3 text-[11px] text-slate-500">
                  <strong>Model Note:</strong> {rul.limitation_note}
                </p>
              ) : null}
            </div>
          </div>

          {/* Alerts, Work Orders & Maintenance History */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <h3 className="mb-3 flex items-center gap-1.5 text-sm font-semibold text-slate-900">
                <AlertTriangle className="h-4 w-4 text-amber-500" /> Associated Alerts ({alerts.length})
              </h3>
              {alerts.length === 0 ? (
                <p className="text-xs text-slate-500">No alerts recorded for this asset.</p>
              ) : (
                <div className="space-y-2">
                  {alerts.slice(0, 5).map((a) => (
                    <div key={a.id} className="rounded-lg border border-slate-100 bg-slate-50 p-2.5 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-slate-900">{a.alert_type}</span>
                        <SeverityBadge severity={a.severity} />
                      </div>
                      <p className="mt-1 text-slate-600">{a.description}</p>
                      <div className="mt-1 text-[10px] text-slate-400">
                        Occurrences: {a.occurrence_count} · Status: {a.status}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <h3 className="mb-3 text-sm font-semibold text-slate-900">Work Orders ({workOrders.length})</h3>
              {workOrders.length === 0 ? (
                <p className="text-xs text-slate-500">No work orders yet.</p>
              ) : (
                <div className="space-y-2">
                  {workOrders.slice(0, 5).map((wo) => (
                    <div key={wo.id} className="rounded-lg border border-slate-100 bg-slate-50 p-2.5 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-slate-900">{wo.work_order_code}</span>
                        <StatusBadge status={wo.status} />
                      </div>
                      <p className="mt-1 text-slate-700">{wo.title}</p>
                      <div className="mt-1 text-[10px] text-slate-400">
                        Technician: {wo.assigned_technician_name || "Unassigned"}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <h3 className="mb-3 text-sm font-semibold text-slate-900">Maintenance History ({history.length})</h3>
              {history.length === 0 ? (
                <p className="text-xs text-slate-500">No completed maintenance history yet.</p>
              ) : (
                <div className="space-y-2">
                  {history.map((h) => (
                    <div key={h.id} className="rounded-lg border border-slate-100 bg-slate-50 p-2.5 text-xs">
                      <div className="font-semibold text-slate-900">{h.work_order_code} · {new Date(h.maintenance_date).toLocaleDateString()}</div>
                      <p className="mt-1 text-slate-700">{h.work_performed}</p>
                      {h.parts_replaced ? (
                        <div className="mt-1 text-[10px] text-slate-500">Parts: {h.parts_replaced}</div>
                      ) : null}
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
