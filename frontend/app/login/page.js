"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import {
  Activity,
  BrainCircuit,
  ClipboardCheck,
  Eye,
  EyeOff,
  Lock,
  Mail,
  Shield,
  ShieldCheck,
  User as UserIcon,
  Wrench,
} from "lucide-react";
import { useAuth } from "../../hooks/useAuth";

const ROLE_OPTIONS = [
  { value: "ADMIN", label: "Admin" },
  { value: "MAINTENANCE_MANAGER", label: "Maintenance Manager" },
  { value: "TECHNICIAN", label: "Technician" },
];

export default function LoginPage() {
  const { login, register } = useAuth();
  const router = useRouter();

  const [mode, setMode] = useState("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("TECHNICIAN");
  const [showPassword, setShowPassword] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email.trim(), password);
        router.push("/dashboard");
      } else {
        await register(name.trim(), email.trim(), password, role);
        const roleLabel = ROLE_OPTIONS.find((r) => r.value === role)?.label || role;
        setSuccess(`Account created as ${roleLabel}. Please sign in with your email and password.`);
        setMode("login");
        setPassword("");
      }
    } catch (err) {
      setError(err.message || "Authentication failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="grid min-h-screen grid-cols-1 bg-[#F4F6F8] lg:grid-cols-12">
      {/* Left Column: Attractive About AssetGuard AI Panel (Deep Charcoal Graphite + Teal) */}
      <section className="flex flex-col justify-between bg-[#1C1E24] px-8 py-10 text-white lg:col-span-6 lg:px-14 lg:py-12">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#0D9488] text-white shadow-sm">
            <ShieldCheck className="h-6 w-6" />
          </div>
          <div>
            <div className="text-lg font-bold tracking-tight text-white">AssetGuard AI</div>
            <div className="text-xs font-medium text-[#2DD4BF]">Predictive Maintenance Platform</div>
          </div>
        </div>

        <div className="my-10 max-w-xl space-y-6 lg:my-0">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-[#2F333D] bg-[#252830] px-3 py-1 text-xs font-medium text-[#2DD4BF]">
              <Activity className="h-3.5 w-3.5" /> About AssetGuard AI
            </span>
            <h1 className="mt-4 text-3xl font-bold leading-tight tracking-tight text-white sm:text-4xl">
              Predict Failures Early.
              <br />
              Keep Facilities Running.
            </h1>
            <p className="mt-3 text-sm leading-relaxed text-zinc-300 sm:text-base">
              AssetGuard AI continuously monitors chillers, pumps, generators, air handling units,
              and elevators. Incoming sensor readings are validated, scored by a trained Machine
              Learning model, explained with SHAP, and routed into actionable maintenance work orders
              before equipment breaks down.
            </p>
          </div>

          {/* Core Capabilities */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="rounded-xl border border-[#2D313B] bg-[#252830] p-4">
              <Activity className="h-5 w-5 text-[#2DD4BF]" />
              <div className="mt-2.5 text-xs font-semibold text-white">Sensor Validation</div>
              <div className="mt-1 text-[11px] leading-relaxed text-zinc-400">
                Detects missing, delayed, and physically invalid telemetry automatically.
              </div>
            </div>
            <div className="rounded-xl border border-[#2D313B] bg-[#252830] p-4">
              <BrainCircuit className="h-5 w-5 text-[#2DD4BF]" />
              <div className="mt-2.5 text-xs font-semibold text-white">ML + SHAP + RUL</div>
              <div className="mt-1 text-[11px] leading-relaxed text-zinc-400">
                Failure risk, remaining useful life, and transparent feature drivers.
              </div>
            </div>
            <div className="rounded-xl border border-[#2D313B] bg-[#252830] p-4">
              <ClipboardCheck className="h-5 w-5 text-[#2DD4BF]" />
              <div className="mt-2.5 text-xs font-semibold text-white">Smart Workflows</div>
              <div className="mt-1 text-[11px] leading-relaxed text-zinc-400">
                Grouped alerts escalate directly to assigned technician repairs.
              </div>
            </div>
          </div>

          {/* Role Overview */}
          <div className="rounded-xl border border-[#2D313B] bg-[#252830]/70 p-4">
            <div className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-zinc-400">
              Role-Based Access
            </div>
            <div className="grid grid-cols-1 gap-2.5 text-xs sm:grid-cols-3">
              <div className="flex items-start gap-2">
                <Shield className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#2DD4BF]" />
                <div>
                  <div className="font-semibold text-white">Admin</div>
                  <div className="text-[11px] text-zinc-400">Buildings, assets, thresholds &amp; users</div>
                </div>
              </div>
              <div className="flex items-start gap-2">
                <Activity className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#2DD4BF]" />
                <div>
                  <div className="font-semibold text-white">Manager</div>
                  <div className="text-[11px] text-zinc-400">AI risks, alerts &amp; work assignments</div>
                </div>
              </div>
              <div className="flex items-start gap-2">
                <Wrench className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#2DD4BF]" />
                <div>
                  <div className="font-semibold text-white">Technician</div>
                  <div className="text-[11px] text-zinc-400">Field repairs &amp; maintenance logs</div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <p className="text-xs text-zinc-400">
          AssetGuard AI · Intelligent Asset Health Monitoring &amp; Predictive Maintenance
        </p>
      </section>

      {/* Right Column: Manual Sign In / Role-Based Registration */}
      <section className="flex items-center justify-center px-4 py-10 lg:col-span-6 lg:px-12">
        <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-lg">
          <div className="mb-6">
            <h2 className="text-xl font-bold text-slate-900">
              {mode === "login" ? "Sign in to AssetGuard AI" : "Register a New Account"}
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              {mode === "login"
                ? "Enter your email and password manually to access your role dashboard."
                : "Fill in your details and choose your operational role."}
            </p>
          </div>

          <div className="mb-5 grid grid-cols-2 rounded-lg bg-slate-100 p-1 text-xs font-semibold">
            <button
              type="button"
              onClick={() => {
                setMode("login");
                setError("");
                setSuccess("");
              }}
              className={`rounded-md py-2 transition ${
                mode === "login" ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-700"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode("register");
                setError("");
                setSuccess("");
              }}
              className={`rounded-md py-2 transition ${
                mode === "register" ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-700"
              }`}
            >
              Register
            </button>
          </div>

          {error ? (
            <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {error}
            </div>
          ) : null}
          {success ? (
            <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-700">
              {success}
            </div>
          ) : null}

          <form onSubmit={handleSubmit} autoComplete="off" className="space-y-4">
            {mode === "register" ? (
              <>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Full Name</label>
                  <div className="relative">
                    <UserIcon className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                    <input
                      type="text"
                      required
                      minLength={2}
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      placeholder="Enter your full name"
                      className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-[#0D9488] focus:outline-none"
                    />
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Select Role</label>
                  <select
                    value={role}
                    onChange={(e) => setRole(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-[#0D9488] focus:outline-none"
                  >
                    {ROLE_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>
              </>
            ) : null}

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Email Address</label>
              <div className="relative">
                <Mail className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  type="email"
                  name="email"
                  required
                  autoComplete="off"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Enter your email"
                  className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-[#0D9488] focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Password</label>
              <div className="relative">
                <Lock className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  type={showPassword ? "text" : "password"}
                  name="password"
                  required
                  minLength={8}
                  autoComplete="new-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-9 text-sm focus:border-[#0D9488] focus:outline-none"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  className="absolute right-3 top-2.5 text-slate-400 hover:text-slate-700"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-lg bg-[#0D9488] py-2.5 text-sm font-semibold text-white transition hover:bg-[#0F766E] disabled:opacity-60"
            >
              {submitting
                ? "Authenticating..."
                : mode === "login"
                ? "Sign In"
                : "Create Account"}
            </button>
          </form>
        </div>
      </section>
    </div>
  );
}
