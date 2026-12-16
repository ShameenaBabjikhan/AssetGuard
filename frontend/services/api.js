const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

function getToken() {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("assetguard_token");
}

async function request(path, options = {}) {
  const token = getToken();
  const headers = { ...(options.headers || {}) };

  if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  const contentType = res.headers.get("content-type") || "";
  const data = contentType.includes("application/json") ? await res.json() : await res.text();

  if (!res.ok) {
    const detail =
      typeof data === "object" && data !== null
        ? typeof data.detail === "string"
          ? data.detail
          : data.detail?.reason || data.detail?.message || JSON.stringify(data.detail)
        : data || `Request failed (${res.status})`;
    const error = new Error(detail);
    error.status = res.status;
    throw error;
  }

  return data;
}

export const api = {
  // Auth
  login: (email, password) =>
    request("/api/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),
  register: (payload) =>
    request("/api/auth/register", { method: "POST", body: JSON.stringify(payload) }),
  me: () => request("/api/auth/me"),

  // Users
  getUsers: () => request("/api/users"),
  getTechnicians: () => request("/api/users/technicians"),
  createUser: (payload) =>
    request("/api/users", { method: "POST", body: JSON.stringify(payload) }),
  updateUserRole: (userId, role) =>
    request(`/api/users/${userId}/role`, { method: "PATCH", body: JSON.stringify({ role }) }),

  // Buildings
  getBuildings: () => request("/api/buildings"),
  createBuilding: (payload) =>
    request("/api/buildings", { method: "POST", body: JSON.stringify(payload) }),

  // Assets
  getAssets: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") qs.set(k, String(v));
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request(`/api/assets${suffix}`);
  },
  getAsset: (id) => request(`/api/assets/${id}`),
  createAsset: (payload) =>
    request("/api/assets", { method: "POST", body: JSON.stringify(payload) }),
  updateAssetStatus: (id, operational_status) =>
    request(`/api/assets/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ operational_status }),
    }),
  getAssetReadings: (id, limit = 80) => request(`/api/assets/${id}/readings?limit=${limit}`),
  getAssetHistory: (id) => request(`/api/assets/${id}/maintenance-history`),

  // Sensor Ingestion
  ingestReading: (payload) =>
    request("/api/readings/ingest", { method: "POST", body: JSON.stringify(payload) }),
  uploadCsv: (file) => {
    const formData = new FormData();
    formData.append("file", file);
    return request("/api/readings/upload", { method: "POST", body: formData });
  },
  getLatestReadings: (limit = 40) => request(`/api/readings/latest?limit=${limit}`),

  // Predictions & AI
  getPredictions: () => request("/api/predictions"),
  getPredictionExplanation: (assetId) => request(`/api/predictions/${assetId}/explanation`),
  getPredictionRul: (assetId) => request(`/api/predictions/${assetId}/rul`),
  runPrediction: (assetId) => request(`/api/predictions/${assetId}/run`, { method: "POST" }),
  getModelMetrics: () => request("/api/predictions/model/metrics"),

  // Alerts
  getAlerts: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v) qs.set(k, String(v));
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request(`/api/alerts${suffix}`);
  },
  resolveAlert: (id) => request(`/api/alerts/${id}/resolve`, { method: "PATCH" }),

  // Work Orders & Maintenance History
  getWorkOrders: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v) qs.set(k, String(v));
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request(`/api/work-orders${suffix}`);
  },
  createWorkOrder: (payload) =>
    request("/api/work-orders", { method: "POST", body: JSON.stringify(payload) }),
  assignWorkOrder: (id, technician_id) =>
    request(`/api/work-orders/${id}/assign`, {
      method: "PATCH",
      body: JSON.stringify({ technician_id }),
    }),
  updateWorkOrderStatus: (id, status) =>
    request(`/api/work-orders/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),
  completeWorkOrder: (id, payload) =>
    request(`/api/work-orders/${id}/complete`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getMaintenanceHistory: () => request("/api/maintenance-history"),

  // Dashboards
  getAdminDashboard: () => request("/api/dashboard/admin"),
  getManagerDashboard: () => request("/api/dashboard/manager"),
  getTechnicianDashboard: () => request("/api/dashboard/technician"),
};
