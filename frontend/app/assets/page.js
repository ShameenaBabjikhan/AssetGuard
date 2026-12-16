"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Building2, Plus, Search, X } from "lucide-react";
import AppShell from "../../components/AppShell";
import { EmptyState, ErrorState, HealthBadge, LoadingState, StatusBadge, SuccessBanner } from "../../components/UiStates";
import { useAuth } from "../../hooks/useAuth";
import { api } from "../../services/api";

const ASSET_TYPES = ["Chiller", "Pump", "Generator", "AHU", "Elevator"];

export default function AssetsPage() {
  const { user } = useAuth();
  const [assets, setAssets] = useState([]);
  const [buildings, setBuildings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [buildingFilter, setBuildingFilter] = useState("");
  const [healthFilter, setHealthFilter] = useState("");

  const [showAssetModal, setShowAssetModal] = useState(false);
  const [showBuildingModal, setShowBuildingModal] = useState(false);

  const [assetForm, setAssetForm] = useState({
    asset_code: "",
    name: "",
    asset_type: "Chiller",
    building_id: "",
    location: "",
    manufacturer: "",
    model: "",
    serial_number: "",
    install_date: "2025-01-15",
  });

  const [buildingForm, setBuildingForm] = useState({
    name: "",
    code: "",
    address: "",
    city: "",
    floors: 5,
  });

  const loadData = useCallback(async () => {
    setError("");
    try {
      const [assetsData, buildingsData] = await Promise.all([
        api.getAssets({
          search,
          asset_type: typeFilter,
          building_id: buildingFilter,
          health_category: healthFilter,
        }),
        api.getBuildings(),
      ]);
      setAssets(assetsData);
      setBuildings(buildingsData);
      if (buildingsData.length > 0 && !assetForm.building_id) {
        setAssetForm((prev) => ({ ...prev, building_id: String(buildingsData[0].id) }));
      }
    } catch (err) {
      setError(err.message || "Failed to load assets");
    } finally {
      setLoading(false);
    }
  }, [search, typeFilter, buildingFilter, healthFilter]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleCreateAsset = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await api.createAsset({
        ...assetForm,
        building_id: Number(assetForm.building_id),
      });
      setShowAssetModal(false);
      setSuccess(`Asset ${assetForm.asset_code.toUpperCase()} registered successfully.`);
      setAssetForm({
        asset_code: "",
        name: "",
        asset_type: "Chiller",
        building_id: buildings[0] ? String(buildings[0].id) : "",
        location: "",
        manufacturer: "",
        model: "",
        serial_number: "",
        install_date: "2025-01-15",
      });
      loadData();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleCreateBuilding = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await api.createBuilding({ ...buildingForm, floors: Number(buildingForm.floors) });
      setShowBuildingModal(false);
      setSuccess(`Building ${buildingForm.code.toUpperCase()} registered.`);
      setBuildingForm({ name: "", code: "", address: "", city: "", floors: 5 });
      loadData();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <AppShell
      title="Asset Register"
      subtitle="Monitor chillers, pumps, generators, AHUs, and elevators across buildings"
      onRealtimeEvent={() => loadData()}
    >
      <SuccessBanner message={success} onDismiss={() => setSuccess("")} />

      <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search code, name, location..."
              className="rounded-lg border border-slate-300 py-1.5 pl-9 pr-3 text-sm focus:border-blue-500 focus:outline-none"
            />
          </div>
          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
          >
            <option value="">All Categories</option>
            {ASSET_TYPES.map((t) => (
              <option key={t} value={t}>{t}</option>
            ))}
          </select>
          <select
            value={buildingFilter}
            onChange={(e) => setBuildingFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
          >
            <option value="">All Buildings</option>
            {buildings.map((b) => (
              <option key={b.id} value={b.id}>{b.name}</option>
            ))}
          </select>
          <select
            value={healthFilter}
            onChange={(e) => setHealthFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
          >
            <option value="">All Health Bands</option>
            <option value="GOOD">Good</option>
            <option value="WATCH">Watch</option>
            <option value="CRITICAL">Critical</option>
            <option value="INSUFFICIENT_DATA">Insufficient Data</option>
          </select>
        </div>

        {user?.role === "ADMIN" ? (
          <div className="flex items-center gap-2">
            <button
              onClick={() => setShowBuildingModal(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Building2 className="h-4 w-4" /> Register Building
            </button>
            <button
              onClick={() => setShowAssetModal(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
            >
              <Plus className="h-4 w-4" /> Register Asset
            </button>
          </div>
        ) : null}
      </div>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadData} />
      ) : assets.length === 0 ? (
        <EmptyState title="No assets match your filters" description="Try clearing filters or registering a new physical asset." />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-4 py-3">Asset</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Building & Location</th>
                <th className="px-4 py-3">Health Band</th>
                <th className="px-4 py-3">Failure Prob</th>
                <th className="px-4 py-3">Est. RUL</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {assets.map((asset) => (
                <tr key={asset.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3">
                    <div className="font-semibold text-slate-900">{asset.asset_code}</div>
                    <div className="text-xs text-slate-500">{asset.name}</div>
                  </td>
                  <td className="px-4 py-3 text-xs font-medium text-slate-700">{asset.asset_type}</td>
                  <td className="px-4 py-3">
                    <div className="text-xs font-medium text-slate-800">{asset.building_name || `Building #${asset.building_id}`}</div>
                    <div className="text-[11px] text-slate-500">{asset.location}</div>
                  </td>
                  <td className="px-4 py-3">
                    <HealthBadge category={asset.latest_risk_category} score={asset.latest_health_score} />
                    {asset.is_data_stale ? (
                      <div className="mt-1 text-[10px] font-semibold text-amber-600">Delayed telemetry</div>
                    ) : null}
                  </td>
                  <td className="px-4 py-3 text-xs font-semibold text-slate-800">
                    {asset.latest_failure_probability !== null && asset.latest_failure_probability !== undefined
                      ? `${(asset.latest_failure_probability * 100).toFixed(1)}%`
                      : "—"}
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-700">
                    {asset.latest_rul_days ? `${asset.latest_rul_days} days` : "Insufficient data"}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={asset.operational_status} />
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Link
                      href={`/assets/${asset.id}`}
                      className="inline-flex rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-blue-600 hover:bg-blue-50"
                    >
                      Inspect
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Register Building Modal */}
      {showBuildingModal ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-base font-bold">Register Building</h3>
              <button onClick={() => setShowBuildingModal(false)}><X className="h-4 w-4 text-slate-500" /></button>
            </div>
            <form onSubmit={handleCreateBuilding} className="space-y-3 text-sm">
              <input required placeholder="Building Name" value={buildingForm.name} onChange={(e) => setBuildingForm({ ...buildingForm, name: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              <div className="grid grid-cols-2 gap-3">
                <input required placeholder="Code (e.g. BLD-C)" value={buildingForm.code} onChange={(e) => setBuildingForm({ ...buildingForm, code: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
                <input required type="number" min="1" placeholder="Floors" value={buildingForm.floors} onChange={(e) => setBuildingForm({ ...buildingForm, floors: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              </div>
              <input required placeholder="Address" value={buildingForm.address} onChange={(e) => setBuildingForm({ ...buildingForm, address: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              <input required placeholder="City" value={buildingForm.city} onChange={(e) => setBuildingForm({ ...buildingForm, city: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              <button type="submit" className="w-full rounded-lg bg-blue-600 py-2 font-semibold text-white hover:bg-blue-700">Save Building</button>
            </form>
          </div>
        </div>
      ) : null}

      {/* Register Asset Modal */}
      {showAssetModal ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-lg rounded-xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-base font-bold">Register Physical Asset</h3>
              <button onClick={() => setShowAssetModal(false)}><X className="h-4 w-4 text-slate-500" /></button>
            </div>
            <form onSubmit={handleCreateAsset} className="space-y-3 text-sm">
              <div className="grid grid-cols-2 gap-3">
                <input required placeholder="Asset Code (e.g. CH-003)" value={assetForm.asset_code} onChange={(e) => setAssetForm({ ...assetForm, asset_code: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
                <select value={assetForm.asset_type} onChange={(e) => setAssetForm({ ...assetForm, asset_type: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2">
                  {ASSET_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
                </select>
              </div>
              <input required placeholder="Asset Name" value={assetForm.name} onChange={(e) => setAssetForm({ ...assetForm, name: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              <div className="grid grid-cols-2 gap-3">
                <select required value={assetForm.building_id} onChange={(e) => setAssetForm({ ...assetForm, building_id: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2">
                  {buildings.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
                </select>
                <input required placeholder="Location (e.g. Basement B1)" value={assetForm.location} onChange={(e) => setAssetForm({ ...assetForm, location: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <input required placeholder="Manufacturer" value={assetForm.manufacturer} onChange={(e) => setAssetForm({ ...assetForm, manufacturer: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
                <input required placeholder="Model" value={assetForm.model} onChange={(e) => setAssetForm({ ...assetForm, model: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <input required placeholder="Serial Number" value={assetForm.serial_number} onChange={(e) => setAssetForm({ ...assetForm, serial_number: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
                <input required type="date" value={assetForm.install_date} onChange={(e) => setAssetForm({ ...assetForm, install_date: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              </div>
              <button type="submit" className="w-full rounded-lg bg-blue-600 py-2 font-semibold text-white hover:bg-blue-700">Create Asset</button>
            </form>
          </div>
        </div>
      ) : null}
    </AppShell>
  );
}
