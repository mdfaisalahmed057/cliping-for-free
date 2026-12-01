"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Film,
  History,
  LayoutDashboard,
  LogOut,
  PlusCircle,
  Send,
  Settings,
  Share2,
  Sliders,
  Sparkles,
} from "lucide-react";
import {
  apiFetch,
  clearSession,
  getStoredUser,
  getToken,
  setSession,
  UserInfo,
} from "@/lib/api";

const NAV_GROUPS = [
  {
    title: "Studio",
    items: [
      { href: "/", label: "Dashboard", icon: LayoutDashboard },
      { href: "/create", label: "Create Clips", icon: PlusCircle },
      { href: "/clips", label: "Clip Library", icon: Film },
      { href: "/editor", label: "Clip Editor", icon: Sliders },
    ],
  },
  {
    title: "Distribute",
    items: [
      { href: "/publish", label: "Publishing Studio", icon: Send },
      { href: "/accounts", label: "Connected Accounts", icon: Share2 },
      { href: "/history", label: "Publishing History", icon: History },
    ],
  },
  {
    title: "System",
    items: [{ href: "/settings", label: "Settings", icon: Settings }],
  },
];

export default function StudioShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [user, setUser] = useState<UserInfo | null>(null);
  const [checked, setChecked] = useState(false);

  // Auth form state
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [authError, setAuthError] = useState("");
  const [authLoading, setAuthLoading] = useState(false);

  const syncAuth = async () => {
    const token = getToken();
    if (!token) {
      try {
        const local = await apiFetch<{ access_token: string; user: UserInfo }>(
          "/api/auth/local-session",
          { method: "POST" }
        );
        setSession(local.access_token, local.user);
        setUser(local.user);
        setChecked(true);
        return;
      } catch {
        setUser(null);
        setChecked(true);
        return;
      }
    }
    const cached = getStoredUser();
    if (cached) setUser(cached);
    try {
      const me = await apiFetch<UserInfo>("/api/auth/me");
      setUser(me);
    } catch {
      setUser(null);
    } finally {
      setChecked(true);
    }
  };

  useEffect(() => {
    syncAuth();
    const handler = () => syncAuth();
    window.addEventListener("clipping-auth-changed", handler);
    return () => window.removeEventListener("clipping-auth-changed", handler);
  }, []);

  const handleAuthSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthError("");
    setAuthLoading(true);
    try {
      const endpoint = mode === "login" ? "/api/auth/login" : "/api/auth/register";
      const body =
        mode === "login" ? { email, password } : { email, name, password };
      const res = await apiFetch<{ access_token: string; user: UserInfo }>(
        endpoint,
        { method: "POST", body: JSON.stringify(body) }
      );
      setSession(res.access_token, res.user);
      setUser(res.user);
    } catch (err: any) {
      setAuthError(err.message || "Authentication failed");
    } finally {
      setAuthLoading(false);
    }
  };

  if (!checked) {
    return (
      <div className="min-h-screen bg-[#090909] flex items-center justify-center text-[#999999] text-sm">
        Loading studio...
      </div>
    );
  }

  if (!user) {
    return (
      <div className="min-h-screen bg-[#090909] flex items-center justify-center p-4">
        <div className="w-full max-w-md bg-[#171717] border border-[#292929] rounded-2xl p-8 shadow-2xl">
          <div className="flex items-center gap-2.5 mb-6">
            <div className="w-9 h-9 rounded-xl bg-violet-600/20 border border-violet-500/30 flex items-center justify-center text-violet-400">
              <Sparkles className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-lg font-semibold text-[#F5F5F5]">Clipping Studio</h1>
              <p className="text-xs text-[#999999]">AI Clipping & Multi-Platform Publishing</p>
            </div>
          </div>

          <div className="flex bg-[#101010] p-1 rounded-xl border border-[#292929] mb-6">
            <button
              type="button"
              onClick={() => setMode("login")}
              className={`flex-1 py-2 text-sm font-medium rounded-lg transition ${
                mode === "login"
                  ? "bg-[#202020] text-[#F5F5F5]"
                  : "text-[#999999] hover:text-[#F5F5F5]"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => setMode("register")}
              className={`flex-1 py-2 text-sm font-medium rounded-lg transition ${
                mode === "register"
                  ? "bg-[#202020] text-[#F5F5F5]"
                  : "text-[#999999] hover:text-[#F5F5F5]"
              }`}
            >
              Create Account
            </button>
          </div>

          <form onSubmit={handleAuthSubmit} className="space-y-4">
            {mode === "register" && (
              <div>
                <label className="block text-xs font-medium text-[#999999] mb-1.5">
                  Name
                </label>
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Creator Name"
                  className="w-full px-3.5 py-2.5 bg-[#202020] border border-[#292929] rounded-xl text-sm text-[#F5F5F5] focus:outline-none focus:border-violet-500"
                />
              </div>
            )}
            <div>
              <label className="block text-xs font-medium text-[#999999] mb-1.5">
                Email
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@studio.com"
                className="w-full px-3.5 py-2.5 bg-[#202020] border border-[#292929] rounded-xl text-sm text-[#F5F5F5] focus:outline-none focus:border-violet-500"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#999999] mb-1.5">
                Password
              </label>
              <input
                type="password"
                required
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full px-3.5 py-2.5 bg-[#202020] border border-[#292929] rounded-xl text-sm text-[#F5F5F5] focus:outline-none focus:border-violet-500"
              />
            </div>
            {authError && (
              <p className="text-xs text-red-400 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">
                {authError}
              </p>
            )}
            <button
              type="submit"
              disabled={authLoading}
              className="w-full py-2.5 rounded-xl bg-violet-600 hover:bg-violet-500 text-white text-sm font-medium transition disabled:opacity-50"
            >
              {authLoading
                ? "Please wait..."
                : mode === "login"
                ? "Sign In to Studio"
                : "Create Studio Account"}
            </button>
          </form>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#090909] text-[#F5F5F5] flex flex-col md:flex-row">
      <aside className="w-full md:w-64 bg-[#101010] border-b md:border-b-0 md:border-r border-[#292929] flex flex-col shrink-0">
        <div className="p-5 border-b border-[#292929] flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-violet-600/20 border border-violet-500/30 flex items-center justify-center text-violet-400">
            <Sparkles className="w-4 h-4" />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight text-[#F5F5F5]">
              Clipping Studio
            </div>
            <div className="text-[11px] text-[#999999]">AI Video & Publishing</div>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-5 overflow-x-auto md:overflow-y-auto flex md:flex-col gap-2 md:gap-0">
          {NAV_GROUPS.map((group) => (
            <div key={group.title} className="space-y-1 flex md:block gap-1">
              <div className="hidden md:block px-3 pb-1 text-[10px] font-semibold uppercase tracking-wider text-[#666666]">
                {group.title}
              </div>
              {group.items.map((item) => {
                const Icon = item.icon;
                const active =
                  item.href === "/"
                    ? pathname === "/"
                    : pathname.startsWith(item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`flex items-center gap-3 px-3 py-2 rounded-xl text-sm font-medium transition whitespace-nowrap ${
                      active
                        ? "bg-violet-600/15 text-violet-300 border border-violet-500/25 shadow-sm"
                        : "text-[#999999] hover:text-[#F5F5F5] hover:bg-[#171717] border border-transparent"
                    }`}
                  >
                    <Icon className="w-4 h-4 shrink-0" />
                    <span>{item.label}</span>
                  </Link>
                );
              })}
            </div>
          ))}
        </nav>

        <div className="hidden md:block px-4 py-2.5 mx-3 mb-2 rounded-xl bg-[#171717] border border-[#292929]">
          <div className="flex items-center gap-2 text-[11px] text-[#F5F5F5]">
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
            Local Storage Active
          </div>
          <div className="text-[10px] text-[#777777] mt-0.5 truncate">
            storage/clipping.db
          </div>
        </div>

        <div className="p-4 border-t border-[#292929] flex items-center justify-between gap-2">
          <div className="min-w-0">
            <div className="text-xs font-medium text-[#F5F5F5] truncate">{user.name}</div>
            <div className="text-[11px] text-[#999999] truncate">{user.email}</div>
          </div>
          <button
            type="button"
            onClick={() => {
              clearSession();
              setUser(null);
            }}
            title="Sign out"
            className="p-2 rounded-lg text-[#999999] hover:text-[#F5F5F5] hover:bg-[#202020] transition"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </aside>

      <main className="flex-1 min-w-0 p-6 md:p-8 max-w-7xl w-full mx-auto">
        {children}
      </main>
    </div>
  );
}

