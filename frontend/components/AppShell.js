"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  Activity,
  AlertOctagon,
  BrainCircuit,
  ClipboardList,
  Cpu,
  LayoutDashboard,
  LogOut,
  Menu,
  Radio,
  ShieldCheck,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../hooks/useAuth";
import { useWebSocket } from "../hooks/useWebSocket";
import { LoadingState } from "./UiStates";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard, roles: ["ADMIN", "MAINTENANCE_MANAGER", "TECHNICIAN"] },
  { href: "/assets", label: "Assets", icon: Cpu, roles: ["ADMIN", "MAINTENANCE_MANAGER", "TECHNICIAN"] },
  { href: "/sensors", label: "Sensor Monitoring", icon: Activity, roles: ["ADMIN", "MAINTENANCE_MANAGER"] },
  { href: "/predictions", label: "AI Predictions", icon: BrainCircuit, roles: ["ADMIN", "MAINTENANCE_MANAGER"] },
  { href: "/alerts", label: "Alerts", icon: AlertOctagon, roles: ["ADMIN", "MAINTENANCE_MANAGER"] },
  { href: "/work-orders", label: "Work Orders", icon: ClipboardList, roles: ["ADMIN", "MAINTENANCE_MANAGER", "TECHNICIAN"] },
  { href: "/users", label: "Users & Roles", icon: Users, roles: ["ADMIN"] },
];

export default function AppShell({ title, subtitle, onRealtimeEvent, children }) {
  const { user, loading, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);

  const { connected } = useWebSocket((evt) => {
    if (onRealtimeEvent) onRealtimeEvent(evt);
  });

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [loading, user, router]);

  if (loading || !user) {
    return (
      <div className="mx-auto max-w-4xl p-8">
        <LoadingState label="Verifying session..." />
      </div>
    );
  }

  const visibleNav = NAV_ITEMS.filter((item) => item.roles.includes(user.role));

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 flex-col border-r border-[#2A2D36] bg-[#1C1E24] text-zinc-100 lg:flex">
        <div className="flex items-center gap-2.5 border-b border-[#2A2D36] px-5 py-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#0D9488] text-white">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-bold tracking-tight">AssetGuard AI</div>
            <div className="text-[11px] text-zinc-400">Predictive Maintenance</div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 px-3 py-4">
          {visibleNav.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${
                  active
                    ? "bg-[#0D9488] text-white"
                    : "text-zinc-300 hover:bg-[#252830] hover:text-white"
                }`}
              >
                <Icon className="h-4 w-4" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-[#2A2D36] p-4">
          <div className="mb-3 rounded-lg bg-[#252830] p-3">
            <div className="truncate text-xs font-semibold text-white">{user.name}</div>
            <div className="truncate text-[11px] text-zinc-400">{user.email}</div>
            <div className="mt-1.5 inline-block rounded bg-[#0D9488]/20 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-[#2DD4BF]">
              {user.role.replace("_", " ")}
            </div>
          </div>
          <button
            onClick={logout}
            className="flex w-full items-center justify-center gap-2 rounded-lg border border-[#323642] px-3 py-2 text-xs font-medium text-zinc-300 hover:bg-[#252830] hover:text-white"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/60" onClick={() => setMobileOpen(false)} />
          <aside className="relative z-10 flex w-64 flex-col bg-[#1C1E24] text-zinc-100">
            <div className="flex items-center justify-between border-b border-[#2A2D36] px-5 py-4">
              <span className="text-sm font-bold">AssetGuard AI</span>
              <button onClick={() => setMobileOpen(false)} className="text-zinc-400 hover:text-white">
                <X className="h-5 w-5" />
              </button>
            </div>
            <nav className="flex-1 space-y-1 px-3 py-4">
              {visibleNav.map((item) => {
                const Icon = item.icon;
                const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setMobileOpen(false)}
                    className={`flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium ${
                      active ? "bg-[#0D9488] text-white" : "text-zinc-300 hover:bg-[#252830]"
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                    <span>{item.label}</span>
                  </Link>
                );
              })}
            </nav>
            <div className="border-t border-[#2A2D36] p-4">
              <button
                onClick={logout}
                className="flex w-full items-center justify-center gap-2 rounded-lg border border-[#323642] px-3 py-2 text-xs font-medium text-zinc-300"
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign Out
              </button>
            </div>
          </aside>
        </div>
      ) : null}

      {/* Main Content */}
      <div className="flex flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="rounded-lg border border-slate-200 p-1.5 text-slate-600 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <h1 className="text-lg font-bold text-slate-900">{title}</h1>
              {subtitle ? <p className="text-xs text-slate-500">{subtitle}</p> : null}
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium ${
                connected
                  ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                  : "border-slate-200 bg-slate-100 text-slate-500"
              }`}
            >
              <Radio className={`h-3.5 w-3.5 ${connected ? "animate-pulse text-emerald-600" : "text-slate-400"}`} />
              <span className="hidden sm:inline">{connected ? "Live Telemetry" : "Reconnecting"}</span>
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}
