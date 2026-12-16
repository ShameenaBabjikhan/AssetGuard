"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import AppShell from "../../components/AppShell";
import { EmptyState, ErrorState, HealthBadge, LoadingState } from "../../components/UiStates";
import { api } from "../../services/api";

export default function PredictionsPage() {
  const [predictions, setPredictions] = useState([]);
  const [assetsMap, setAssetsMap] = useState({});
  const [modelMeta, setModelMeta] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadData = useCallback(async () => {
    setError("");
    try {
      const [preds, assets, metrics] = await Promise.all([
        api.getPredictions(),
        api.getAssets(),
        api.getModelMetrics(),
      ]);
      const map = {};
      assets.forEach((a) => { map[a.id] = a; });
      setAssetsMap(map);
      setPredictions(preds);
      setModelMeta(metrics?.metadata || null);
    } catch (err) {
      setError(err.message || "Failed to load AI predictions");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  return (
    <AppShell
      title="AI Failure Predictions & Model Benchmarks"
      subtitle="Live trained classifier outputs, RUL regression estimates, and leakage-free evaluation metrics"
      onRealtimeEvent={() => loadData()}
    >
      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadData} />
      ) : (
        <div className="space-y-6">
          {modelMeta ? (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <div className="rounded-xl border border-slate-200 bg-white p-5">
                <h2 className="text-sm font-semibold text-slate-900">
                  Failure Classifier Comparison ({modelMeta.classifier?.selected_algorithm} Selected)
                </h2>
                <p className="mt-1 text-xs text-slate-500">
                  {modelMeta.split_strategy} · Horizon: {modelMeta.prediction_horizon}
                </p>
                <div className="mt-3 overflow-x-auto">
                  <table className="min-w-full text-xs">
                    <thead>
                      <tr className="border-b border-slate-200 text-left text-slate-500">
                        <th className="py-2">Model</th>
                        <th className="py-2">Accuracy</th>
                        <th className="py-2">Precision</th>
                        <th className="py-2">Recall</th>
                        <th className="py-2">F1</th>
                        <th className="py-2">ROC-AUC</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {Object.entries(modelMeta.classifier?.comparison || {}).map(([name, m]) => (
                        <tr key={name} className={name === modelMeta.classifier?.selected_algorithm ? "bg-blue-50/60 font-semibold" : ""}>
                          <td className="py-2">{name}</td>
                          <td className="py-2">{(m.accuracy * 100).toFixed(2)}%</td>
                          <td className="py-2">{(m.precision * 100).toFixed(2)}%</td>
                          <td className="py-2">{(m.recall * 100).toFixed(2)}%</td>
                          <td className="py-2">{(m.f1_score * 100).toFixed(2)}%</td>
                          <td className="py-2">{m.roc_auc.toFixed(4)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-5">
                <h2 className="text-sm font-semibold text-slate-900">
                  RUL Prognostics Regression ({modelMeta.rul_model?.selected_algorithm})
                </h2>
                <p className="mt-1 text-xs text-slate-500">{modelMeta.rul_model?.estimation_method}</p>
                <div className="mt-3 overflow-x-auto">
                  <table className="min-w-full text-xs">
                    <thead>
                      <tr className="border-b border-slate-200 text-left text-slate-500">
                        <th className="py-2">Regressor</th>
                        <th className="py-2">MAE (Days)</th>
                        <th className="py-2">RMSE (Days)</th>
                        <th className="py-2">R² Score</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {Object.entries(modelMeta.rul_model?.comparison || {}).map(([name, m]) => (
                        <tr key={name} className={name === modelMeta.rul_model?.selected_algorithm ? "bg-blue-50/60 font-semibold" : ""}>
                          <td className="py-2">{name}</td>
                          <td className="py-2">{m.mae_days}</td>
                          <td className="py-2">{m.rmse_days}</td>
                          <td className="py-2">{m.r2_score}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="mt-3 text-[11px] text-slate-500">{modelMeta.rul_model?.assumptions_and_limitations}</p>
              </div>
            </div>
          ) : null}

          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="mb-4 text-sm font-semibold text-slate-900">Latest Predictions by Asset</h2>
            {predictions.length === 0 ? (
              <EmptyState title="No predictions generated yet" />
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-sm">
                  <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-2.5">Asset</th>
                      <th className="px-4 py-2.5">Health Band</th>
                      <th className="px-4 py-2.5">Failure Prob</th>
                      <th className="px-4 py-2.5">Est. RUL</th>
                      <th className="px-4 py-2.5">Top SHAP Risk Driver</th>
                      <th className="px-4 py-2.5 text-right">Details</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {predictions.map((p) => {
                      const asset = assetsMap[p.asset_id];
                      const topShap = (p.shap_explanation || []).find((f) => f.impact === "increased_risk");
                      return (
                        <tr key={p.id} className="hover:bg-slate-50">
                          <td className="px-4 py-3 text-xs font-semibold text-slate-900">
                            {asset ? `${asset.asset_code} · ${asset.name}` : `Asset #${p.asset_id}`}
                          </td>
                          <td className="px-4 py-3">
                            <HealthBadge category={p.risk_category} score={p.health_score} />
                          </td>
                          <td className="px-4 py-3 text-xs font-semibold">
                            {p.failure_probability !== null ? `${(p.failure_probability * 100).toFixed(1)}%` : "—"}
                          </td>
                          <td className="px-4 py-3 text-xs">
                            {p.rul_days ? `${p.rul_days} days` : "Unavailable"}
                          </td>
                          <td className="px-4 py-3 text-xs text-slate-600">
                            {topShap ? topShap.description : p.rul_method}
                          </td>
                          <td className="px-4 py-3 text-right">
                            <Link href={`/assets/${p.asset_id}`} className="text-xs font-semibold text-blue-600 hover:underline">
                              Inspect
                            </Link>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}
    </AppShell>
  );
}
