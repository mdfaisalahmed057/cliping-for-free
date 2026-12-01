"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  CheckCircle2,
  Film,
  FolderKanban,
  PlusCircle,
  Send,
} from "lucide-react";
import { apiFetch } from "@/lib/api";

interface DashboardData {
  totals: {
    projects: number;
    clips: number;
    published: number;
    failed: number;
    connected_accounts: number;
  };
  recent_projects: Array<{
    id: string;
    title: string;
    status: string;
    progress_message: string;
    progress_pct: number;
    created_at: string;
  }>;
  recent_publishing: Array<{
    id: string;
    job_id: string;
    platform: string;
    account_name: string;
    status: string;
    external_url: string | null;
    error_message: string | null;
    updated_at: string;
  }>;
}

const STATUS_BADGE: Record<string, string> = {
  DONE: "bg-emerald-500/15 text-emerald-300 border-emerald-500/25",
  PUBLISHED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/25",
  PROCESSING: "bg-violet-500/15 text-violet-300 border-violet-500/25",
  UPLOADING: "bg-violet-500/15 text-violet-300 border-violet-500/25",
  PENDING: "bg-amber-500/15 text-amber-300 border-amber-500/25",
  FAILED: "bg-red-500/15 text-red-300 border-red-500/25",
  CANCELLED: "bg-zinc-500/15 text-zinc-400 border-zinc-500/25",
};

export default function DashboardPage() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch<DashboardData>("/api/dashboard/stats")
      .then(setData)
      .catch((e) => setError(e.message));
  }, []);

  const stats = [
    { label: "Total Projects", value: data?.totals.projects ?? 0, icon: FolderKanban },
    { label: "Generated Clips", value: data?.totals.clips ?? 0, icon: Film },
    { label: "Published Clips", value: data?.totals.published ?? 0, icon: CheckCircle2 },
    { label: "Failed Jobs", value: data?.totals.failed ?? 0, icon: AlertTriangle },
  ];

  return (
    <div className="space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[#F5F5F5]">
            Studio Dashboard
          </h1>
          <p className="text-sm text-[#999999] mt-1">
            Overview of your AI clipping projects and multi-platform publishing activity.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Link
            href="/publish"
            className="px-4 py-2.5 rounded-xl bg-[#171717] hover:bg-[#202020] border border-[#292929] text-sm font-medium text-[#F5F5F5] flex items-center gap-2 transition"
          >
            <Send className="w-4 h-4 text-violet-400" />
            Publishing Studio
          </Link>
          <Link
            href="/create"
            className="px-4 py-2.5 rounded-xl bg-violet-600 hover:bg-violet-500 text-sm font-medium text-white flex items-center gap-2 transition"
          >
            <PlusCircle className="w-4 h-4" />
            Create New Clips
          </Link>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {[
          { step: "1", title: "Create Clips", desc: "Upload big video, URL, or live stream", href: "/create" },
          { step: "2", title: "Edit in Studio", desc: "Add filters, animated subtitles, SFX & music", href: "/editor" },
          { step: "3", title: "Batch Publish", desc: "Post to multiple YouTube, IG & X accounts", href: "/publish" },
        ].map((item) => (
          <Link
            key={item.step}
            href={item.href}
            className="p-4 rounded-2xl bg-[#171717] hover:bg-[#1d1d1d] border border-[#292929] hover:border-violet-500/40 transition flex items-center gap-3.5 group"
          >
            <span className="w-8 h-8 rounded-xl bg-violet-600/20 border border-violet-500/30 text-violet-300 text-xs font-bold flex items-center justify-center shrink-0 group-hover:bg-violet-600 group-hover:text-white transition">
              {item.step}
            </span>
            <div className="min-w-0">
              <div className="text-sm font-semibold text-[#F5F5F5]">{item.title}</div>
              <div className="text-xs text-[#999999] truncate">{item.desc}</div>
            </div>
          </Link>
        ))}
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-red-500/10 border border-red-500/20 text-sm text-red-400">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {stats.map((s) => {
          const Icon = s.icon;
          return (
            <div
              key={s.label}
              className="bg-[#171717] border border-[#292929] rounded-2xl p-5 hover:border-[#3a3a3a] transition"
            >
              <div className="flex items-center justify-between text-[#999999] mb-3">
                <span className="text-xs font-medium uppercase tracking-wider">
                  {s.label}
                </span>
                <Icon className="w-4 h-4 text-violet-400" />
              </div>
              <div className="text-3xl font-semibold text-[#F5F5F5]">{s.value}</div>
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="bg-[#171717] border border-[#292929] rounded-2xl p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold text-[#F5F5F5]">
              Recently Processed Videos
            </h2>
            <Link href="/create" className="text-xs text-violet-400 hover:text-violet-300">
              + New Project
            </Link>
          </div>
          {!data || data.recent_projects.length === 0 ? (
            <div className="py-10 text-center text-sm text-[#999999]">
              No projects yet. Start by uploading a video or pasting a URL.
            </div>
          ) : (
            <div className="space-y-3">
              {data.recent_projects.map((p) => (
                <div
                  key={p.id}
                  className="p-3.5 rounded-xl bg-[#202020] border border-[#292929] flex items-center justify-between gap-4"
                >
                  <div className="min-w-0">
                    <div className="text-sm font-medium text-[#F5F5F5] truncate">
                      {p.title}
                    </div>
                    <div className="text-xs text-[#999999] truncate mt-0.5">
                      {p.progress_message}
                    </div>
                  </div>
                  <span
                    className={`px-2.5 py-1 rounded-full text-[11px] font-medium border shrink-0 ${
                      STATUS_BADGE[p.status] || STATUS_BADGE.PENDING
                    }`}
                  >
                    {p.status}
                  </span>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="bg-[#171717] border border-[#292929] rounded-2xl p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold text-[#F5F5F5]">
              Recent Publishing Activity
            </h2>
            <Link href="/history" className="text-xs text-violet-400 hover:text-violet-300">
              View All
            </Link>
          </div>
          {!data || data.recent_publishing.length === 0 ? (
            <div className="py-10 text-center text-sm text-[#999999]">
              No publishing jobs yet. Connect an account and publish a clip.
            </div>
          ) : (
            <div className="space-y-3">
              {data.recent_publishing.map((r) => (
                <div
                  key={r.id}
                  className="p-3.5 rounded-xl bg-[#202020] border border-[#292929] flex items-center justify-between gap-4"
                >
                  <div className="min-w-0">
                    <div className="text-sm font-medium text-[#F5F5F5] truncate">
                      {r.account_name || r.platform}
                    </div>
                    <div className="text-xs text-[#999999] truncate mt-0.5 capitalize">
                      {r.platform}
                      {r.error_message ? ` — ${r.error_message}` : ""}
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    {r.external_url && (
                      <a
                        href={r.external_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs text-violet-400 hover:underline"
                      >
                        Open
                      </a>
                    )}
                    <span
                      className={`px-2.5 py-1 rounded-full text-[11px] font-medium border ${
                        STATUS_BADGE[r.status] || STATUS_BADGE.PENDING
                      }`}
                    >
                      {r.status}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
