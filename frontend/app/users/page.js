"use client";

import { useCallback, useEffect, useState } from "react";
import { UserPlus, X } from "lucide-react";
import AppShell from "../../components/AppShell";
import { EmptyState, ErrorState, LoadingState, StatusBadge, SuccessBanner } from "../../components/UiStates";
import { api } from "../../services/api";

export default function UsersPage() {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [showModal, setShowModal] = useState(false);
  const [form, setForm] = useState({ name: "", email: "", password: "", role: "TECHNICIAN" });

  const loadUsers = useCallback(async () => {
    setError("");
    try {
      const res = await api.getUsers();
      setUsers(res);
    } catch (err) {
      setError(err.message || "Failed to load users");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await api.createUser(form);
      setShowModal(false);
      setForm({ name: "", email: "", password: "", role: "TECHNICIAN" });
      setSuccess("User account created.");
      loadUsers();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleRoleChange = async (userId, role) => {
    try {
      await api.updateUserRole(userId, role);
      setSuccess("User role updated.");
      loadUsers();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <AppShell title="User & Role Administration" subtitle="Manage Admin, Maintenance Manager, and Technician accounts">
      <SuccessBanner message={success} onDismiss={() => setSuccess("")} />

      <div className="mb-4 flex justify-end">
        <button
          onClick={() => setShowModal(true)}
          className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700"
        >
          <UserPlus className="h-4 w-4" /> Create User
        </button>
      </div>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadUsers} />
      ) : users.length === 0 ? (
        <EmptyState title="No users found" />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {users.map((u) => (
                <tr key={u.id}>
                  <td className="px-4 py-3 font-semibold text-slate-900">{u.name}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">{u.email}</td>
                  <td className="px-4 py-3">
                    <select
                      value={u.role}
                      onChange={(e) => handleRoleChange(u.id, e.target.value)}
                      className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-semibold"
                    >
                      <option value="ADMIN">ADMIN</option>
                      <option value="MAINTENANCE_MANAGER">MAINTENANCE_MANAGER</option>
                      <option value="TECHNICIAN">TECHNICIAN</option>
                    </select>
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={u.is_active ? "ACTIVE" : "INACTIVE"} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {showModal ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-base font-bold">Create User Account</h3>
              <button onClick={() => setShowModal(false)}><X className="h-4 w-4 text-slate-500" /></button>
            </div>
            <form onSubmit={handleCreate} className="space-y-3 text-sm">
              <input required placeholder="Full Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              <input required type="email" placeholder="Email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              <input required type="password" minLength={8} placeholder="Password (min 8 chars)" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2">
                <option value="ADMIN">ADMIN</option>
                <option value="MAINTENANCE_MANAGER">MAINTENANCE_MANAGER</option>
                <option value="TECHNICIAN">TECHNICIAN</option>
              </select>
              <button type="submit" className="w-full rounded-lg bg-blue-600 py-2 font-semibold text-white hover:bg-blue-700">Create User</button>
            </form>
          </div>
        </div>
      ) : null}
    </AppShell>
  );
}
