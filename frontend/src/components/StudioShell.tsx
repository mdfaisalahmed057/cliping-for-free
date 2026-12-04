"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Film,
  History,
  LayoutDashboard,
  PlusCircle,
  Send,
  Settings,
  Share2,
  Sliders,
  Sparkles,
} from "lucide-react";
import {
  apiFetch,
  getStoredUser,
  getToken,
  setSession,
  UserInfo,
} from "@/lib/api";

const LOCAL_OS_USER: UserInfo = {
  id: "local-os",
  email: "local@studio",
  name: "Local Studio",
  created_at: "",
};

const NAV_GROUPS = [
  {
    title: "Studio",
    items: [
      { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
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
  const [user, setUser] = useState<UserInfo>(LOCAL_OS_USER);
  const [checked, setChecked] = useState(false);

  const isLanding = pathname === "/";

  const syncLocalSession = async () => {
    const token = getToken();
    if (!token) {
      try {
        const local = await apiFetch<{ access_token: string; user: UserInfo }>(
          "/api/auth/local-session",
          { method: "POST" }
        );
        setSession(local.access_token, local.user);
        setUser(local.user);
      } catch {
        setUser(LOCAL_OS_USER);
      } finally {
        setChecked(true);
      }
      return;
    }

    const cached = getStoredUser();
    if (cached) setUser(cached);
    try {
      const me = await apiFetch<UserInfo>("/api/auth/me");
      setUser(me);
    } catch {
      setUser(cached || LOCAL_OS_USER);
    } finally {
      setChecked(true);
    }
  };

  useEffect(() => {
    if (isLanding) {
      setChecked(true);
      return;
    }
    syncLocalSession();
    const handler = () => syncLocalSession();
    window.addEventListener("clipping-auth-changed", handler);
    return () => window.removeEventListener("clipping-auth-changed", handler);
  }, [isLanding]);

  if (isLanding) {
    return <>{children}</>;
  }

  if (!checked) {
    return (
      <div className="min-h-screen bg-[#090909] flex items-center justify-center text-[#9A9AA2] text-sm">
        Loading studio...
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#090909] text-[#F5F5F7] flex flex-col md:flex-row">
      <aside className="w-full md:w-64 bg-[#101012] border-b md:border-b-0 md:border-r border-white/[0.08] flex flex-col shrink-0">
        <Link
          href="/"
          className="p-5 border-b border-white/[0.08] flex items-center gap-2.5 hover:bg-white/[0.02] transition"
        >
          <div className="w-8 h-8 rounded-lg bg-emerald-500/15 border border-emerald-500/35 flex items-center justify-center text-emerald-400">
            <Sparkles className="w-4 h-4" />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight text-[#F5F5F7]">
              Clipping <span className="text-emerald-400">Studio</span>
            </div>
            <div className="text-[11px] text-[#9AA39E]">AI Video & Publishing</div>
          </div>
        </Link>

        <nav className="flex-1 p-3 space-y-5 overflow-x-auto md:overflow-y-auto flex md:flex-col gap-2 md:gap-0">
          {NAV_GROUPS.map((group) => (
            <div key={group.title} className="space-y-1 flex md:block gap-1">
              <div className="hidden md:block px-3 pb-1 text-[10px] font-semibold uppercase tracking-wider text-[#666670]">
                {group.title}
              </div>
              {group.items.map((item) => {
                const Icon = item.icon;
                const active = pathname.startsWith(item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`flex items-center gap-3 px-3 py-2 rounded-xl text-sm font-medium transition whitespace-nowrap ${
                      active
                        ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 shadow-sm"
                        : "text-[#9AA39E] hover:text-[#F5F5F7] hover:bg-[#141816] border border-transparent"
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

        <div className="hidden md:block px-4 py-2.5 mx-3 mb-3 rounded-xl bg-[#161619] border border-white/[0.07]">
          <div className="flex items-center gap-2 text-[11px] text-[#F5F5F7]">
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
            OS Local Mode Active
          </div>
          <div className="text-[10px] font-mono text-[#71717A] mt-0.5 truncate">
            {user.name} · storage/clipping.db
          </div>
        </div>
      </aside>

      <main className="flex-1 min-w-0 p-6 md:p-8 max-w-7xl w-full mx-auto">
        {children}
      </main>
    </div>
  );
}
