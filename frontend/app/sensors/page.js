"use client";

import { useCallback, useEffect, useState } from "react";
import { Send, Upload } from "lucide-react";
import AppShell from "../../components/AppShell";
import { EmptyState, ErrorState, LoadingState, StatusBadge, SuccessBanner } from "../../components/UiStates";
import { api } from "../../services/api";

export default function SensorsPage() {
  const [assets, setAssets] = useState([]);
  const [readings, setReadings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [form, setForm] = useState({
    asset_id: "",
    temperature: "68.5",
    vibration: "3.9",
    pressure: "8.2",
    power: "21.5",
    runtime_hours: "2800",
  });

  const [csvFile, setCsvFile] = useState(null);
  const [csvReport, setCsvReport] = useState(null);

  const loadData = useCallback(async () => {
    setError("");
    try {
      const [assetsRes, latestRes] = await Promise.all([
        api.getAssets(),
        api.getLatestReadings(40),
      ]);
      setAssets(assetsRes);
      setReadings(latestRes);
      if (assetsRes.length > 0 && !form.asset_id) {
        setForm((prev) => ({ ...prev, asset_id: String(assetsRes[0].id) }));
      }
    } catch (err) {
      setError(err.message || "Failed to load sensor monitoring feed");
    } finally {
      setLoading(false);
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleIngest = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    try {
      const res = await api.ingestReading({
        asset_id: Number(form.asset_id),
        temperature: form.temperature === "" ? null : Number(form.temperature),
        vibration: form.vibration === "" ? null : Number(form.vibration),
        pressure: form.pressure === "" ? null : Number(form.pressure),
        power: form.power === "" ? null : Number(form.power),
        runtime_hours: form.runtime_hours === "" ? null : Number(form.runtime_hours),
        timestamp: new Date().toISOString(),
        source: "api",
      });
      setSuccess(
        `Reading ingested (${res.reading.validation_status}). Risk: ${res.prediction?.risk_category || "N/A"}`
      );
      loadData();
    } catch (err) {
      setError(err.message);
      loadData();
    }
  };

  const handleCsvUpload = async (e) => {
    e.preventDefault();
    if (!csvFile) return;
    setError("");
    try {
      const report = await api.uploadCsv(csvFile);
      setCsvReport(report);
      setSuccess(`CSV processed: ${report.imported_records}/${report.total_records} imported.`);
      loadData();
    } catch (err) {
      setError(err.message);
    }
  };

  const assetMap = Object.fromEntries(assets.map((a) => [a.id, a]));

  return (
    <AppShell
      title="Sensor Monitoring & Ingestion"
      subtitle="Live telemetry feed, data-quality validation flags, manual API test, and CSV upload"
      onRealtimeEvent={() => loadData()}
    >
      <SuccessBanner message={success} onDismiss={() => setSuccess("")} />
      {error ? <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-700">{error}</div> : null}

      <div className="mb-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
        <form onSubmit={handleIngest} className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Send className="h-4 w-4 text-blue-600" /> Send Live Reading (REST Ingestion)
          </h2>
          <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-3">
            <select value={form.asset_id} onChange={(e) => setForm({ ...form, asset_id: e.target.value })} className="col-span-2 rounded-lg border border-slate-300 px-2.5 py-2 sm:col-span-3">
              {assets.map((a) => <option key={a.id} value={a.id}>{a.asset_code} · {a.name}</option>)}
            </select>
            <div>
              <label className="mb-1 block text-slate-500">Temp (°C)</label>
              <input value={form.temperature} onChange={(e) => setForm({ ...form, temperature: e.target.value })} className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5" />
            </div>
            <div>
              <label className="mb-1 block text-slate-500">Vibration (mm/s)</label>
              <input value={form.vibration} onChange={(e) => setForm({ ...form, vibration: e.target.value })} className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5" />
            </div>
            <div>
              <label className="mb-1 block text-slate-500">Pressure (bar)</label>
              <input value={form.pressure} onChange={(e) => setForm({ ...form, pressure: e.target.value })} className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5" />
            </div>
            <div>
              <label className="mb-1 block text-slate-500">Power (kW)</label>
              <input value={form.power} onChange={(e) => setForm({ ...form, power: e.target.value })} className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5" />
            </div>
            <div>
              <label className="mb-1 block text-slate-500">Runtime (hrs)</label>
              <input value={form.runtime_hours} onChange={(e) => setForm({ ...form, runtime_hours: e.target.value })} className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5" />
            </div>
            <div className="flex items-end">
              <button type="submit" className="w-full rounded-lg bg-blue-600 py-1.5 font-semibold text-white hover:bg-blue-700">Ingest</button>
            </div>
          </div>
          <p className="mt-2 text-[11px] text-slate-400">
            Leave a field blank to test missing-sensor handling, or enter -20°C on a Chiller to test quarantine validation.
          </p>
        </form>

        <form onSubmit={handleCsvUpload} className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Upload className="h-4 w-4 text-blue-600" /> Bulk CSV Telemetry Upload
          </h2>
          <p className="mb-3 text-xs text-slate-500">
            Expected columns: <code>asset_id,temperature,vibration,pressure,power,runtime_hours,timestamp</code>
          </p>
          <input
            type="file"
            accept=".csv"
            onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
            className="mb-3 block w-full text-xs text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-slate-100 file:px-3 file:py-1.5 file:font-semibold file:text-slate-700"
          />
          <button type="submit" disabled={!csvFile} className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50">
            Upload & Validate CSV
          </button>

          {csvReport ? (
            <div className="mt-3 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
              <div>Total: {csvReport.total_records} · Imported: {csvReport.imported_records} · Rejected: {csvReport.rejected_records}</div>
              {csvReport.rejection_reasons?.length > 0 ? (
                <ul className="mt-1 list-disc pl-4 text-rose-600">
                  {csvReport.rejection_reasons.slice(0, 4).map((r, i) => (
                    <li key={i}>Row {r.row}: {typeof r.reason === "string" ? r.reason : JSON.stringify(r.reason)}</li>
                  ))}
                </ul>
              ) : null}
            </div>
          ) : null}
        </form>
      </div>

      {loading ? (
        <LoadingState />
      ) : readings.length === 0 ? (
        <EmptyState title="No sensor telemetry yet" />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50 text-left font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Asset</th>
                <th className="px-4 py-3">Temp</th>
                <th className="px-4 py-3">Vib</th>
                <th className="px-4 py-3">Press</th>
                <th className="px-4 py-3">Power</th>
                <th className="px-4 py-3">Status & Quality</th>
                <th className="px-4 py-3">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {readings.map((r) => {
                const a = assetMap[r.asset_id];
                return (
                  <tr key={r.id}>
                    <td className="px-4 py-2.5 font-semibold text-slate-900">{a ? a.asset_code : `#${r.asset_id}`}</td>
                    <td className="px-4 py-2.5">{r.temperature ?? "—"}</td>
                    <td className="px-4 py-2.5">{r.vibration ?? "—"}</td>
                    <td className="px-4 py-2.5">{r.pressure ?? "—"}</td>
                    <td className="px-4 py-2.5">{r.power ?? "—"}</td>
                    <td className="px-4 py-2.5">
                      <StatusBadge status={r.validation_status} />
                      {r.rejection_reason ? <div className="mt-1 text-[11px] text-rose-600">{r.rejection_reason}</div> : null}
                      {r.data_quality_flags?.length > 0 && !r.rejection_reason ? (
                        <div className="mt-1 text-[11px] text-amber-600">{r.data_quality_flags.join(", ")}</div>
                      ) : null}
                    </td>
                    <td className="px-4 py-2.5 text-slate-500">{new Date(r.timestamp).toLocaleString()}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </AppShell>
  );
}
