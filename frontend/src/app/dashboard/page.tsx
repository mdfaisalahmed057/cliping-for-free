"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowUpRight,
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
  DONE: "bg-emerald-500/12 text-emerald-300 border-emerald-500/25",
  PUBLISHED: "bg-emerald-500/12 text-emerald-300 border-emerald-500/25",
  PROCESSING: "bg-violet-500/12 text-violet-300 border-violet-500/25",
  UPLOADING: "bg-violet-500/12 text-violet-300 border-violet-500/25",
  PENDING: "bg-amber-500/12 text-amber-300 border-amber-500/25",
  FAILED: "bg-red-500/12 text-red-300 border-red-500/25",
  CANCELLED: "bg-zinc-500/12 text-zinc-400 border-zinc-500/25",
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
          <h1 className="text-2xl font-semibold tracking-tight text-[#F5F5F7]">
            Studio Dashboard
          </h1>
          <p className="text-sm text-[#9A9AA2] mt-1">
            Overview of your AI clipping projects and multi-platform publishing activity.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Link
            href="/publish"
            className="px-4 py-2.5 rounded-xl bg-[#111413] hover:bg-[#171B19] border border-white/[0.08] hover:border-white/[0.14] text-sm font-medium text-[#F5F5F7] flex items-center gap-2 transition"
          >
            <Send className="w-4 h-4 text-emerald-400" />
            Publishing Studio
          </Link>
          <Link
            href="/create"
            className="px-4 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-sm font-semibold text-black flex items-center gap-2 transition shadow-lg shadow-emerald-500/20"
          >
            <PlusCircle className="w-4 h-4" />
            Create New Clips
          </Link>
        </div>
      </div>

      {/* Studio Hero Banner with Top Show Curve + Preview Image */}
      <div className="relative rounded-2xl bg-[#0D0F0E] border border-white/[0.08] overflow-hidden p-5 sm:p-6">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 left-1/2 -translate-x-1/2 w-[620px] h-[220px] rounded-full opacity-40 blur-[80px]"
          style={{
            background:
              "radial-gradient(circle, rgba(16,185,129,0.3) 0%, transparent 70%)",
          }}
        />
        <svg
          aria-hidden="true"
          viewBox="0 0 800 120"
          fill="none"
          className="pointer-events-none absolute top-0 left-1/2 -translate-x-1/2 w-full max-w-3xl opacity-65"
        >
          <path
            d="M0 110 C 200 15, 600 15, 800 110"
            stroke="rgba(52,211,153,0.45)"
            strokeWidth="1.25"
          />
        </svg>

        <div className="relative z-10 grid grid-cols-1 lg:grid-cols-12 gap-5 items-center">
          <div className="lg:col-span-7 space-y-2">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-emerald-500/10 border border-emerald-500/25 text-[11px] font-mono text-emerald-300">
              OS Local Studio
            </span>
            <h2 className="text-lg sm:text-xl font-semibold tracking-tight text-[#F5F5F7]">
              Ready to turn long-form footage into{" "}
              <span className="text-emerald-400">9:16 vertical clips</span>
            </h2>
            <p className="text-xs sm:text-sm text-[#9AA39E] max-w-xl">
              Upload local files, paste URLs, or capture live streams — all processing,
              captions, and OAuth tokens stay on your machine.
            </p>
          </div>
          <div className="lg:col-span-5">
            <div className="relative rounded-xl overflow-hidden border border-white/[0.1] aspect-[16/9] bg-[#060707]">
              <img
                src="/hero-studio.jpg"
                alt="Clipping Studio preview"
                className="w-full h-full object-cover opacity-95"
              />
              <div className="pointer-events-none absolute inset-x-0 bottom-0 h-10 bg-gradient-to-t from-[#060707]/85 to-transparent" />
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-3.5">
        {[
          { step: "01", title: "Create Clips", desc: "Upload big video, URL, or live stream", href: "/create" },
          { step: "02", title: "Edit in Studio", desc: "Add filters, animated subtitles, SFX & music", href: "/editor" },
          { step: "03", title: "Batch Publish", desc: "Post to multiple YouTube, IG & X accounts", href: "/publish" },
        ].map((item) => (
          <Link
            key={item.step}
            href={item.href}
            className="p-4 rounded-2xl bg-[#0D0F0E] hover:bg-[#131715] border border-white/[0.08] hover:border-emerald-500/35 transition flex items-center justify-between gap-3.5 group"
          >
            <div className="flex items-center gap-3.5 min-w-0">
              <span className="w-9 h-9 rounded-xl bg-emerald-500/15 border border-emerald-500/25 text-emerald-300 font-mono text-xs font-semibold flex items-center justify-center shrink-0 group-hover:bg-emerald-500 group-hover:text-black transition">
                {item.step}
              </span>
              <div className="min-w-0">
                <div className="text-sm font-semibold text-[#F5F5F7]">{item.title}</div>
                <div className="text-xs text-[#9AA39E] truncate">{item.desc}</div>
              </div>
            </div>
            <ArrowUpRight className="w-4 h-4 text-[#666E6A] group-hover:text-emerald-300 shrink-0 transition" />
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
              className="bg-[#0D0F0E] border border-white/[0.08] rounded-2xl p-5 hover:border-emerald-500/25 transition"
            >
              <div className="flex items-center justify-between text-[#9AA39E] mb-3">
                <span className="text-[11px] font-medium uppercase tracking-wider">
                  {s.label}
                </span>
                <Icon className="w-4 h-4 text-emerald-400" />
              </div>
              <div className="text-3xl font-semibold tracking-tight tabular-nums text-[#F5F5F7]">
                {s.value}
              </div>
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="bg-[#141416] border border-white/[0.08] rounded-2xl p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold text-[#F5F5F7]">
              Recently Processed Videos
            </h2>
            <Link href="/create" className="text-xs text-violet-400 hover:text-violet-300 font-medium">
              + New Project
            </Link>
          </div>
          {!data || data.recent_projects.length === 0 ? (
            <div className="py-10 text-center text-sm text-[#9A9AA2]">
              No projects yet. Start by uploading a video or pasting a URL.
            </div>
          ) : (
            <div className="space-y-3">
              {data.recent_projects.map((p) => (
                <div
                  key={p.id}
                  className="p-3.5 rounded-xl bg-[#1C1C1F] border border-white/[0.06] flex items-center justify-between gap-4"
                >
                  <div className="min-w-0">
                    <div className="text-sm font-medium text-[#F5F5F7] truncate">
                      {p.title}
                    </div>
                    <div className="text-xs text-[#9A9AA2] truncate mt-0.5">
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

        <section className="bg-[#141416] border border-white/[0.08] rounded-2xl p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold text-[#F5F5F7]">
              Recent Publishing Activity
            </h2>
            <Link href="/history" className="text-xs text-violet-400 hover:text-violet-300 font-medium">
              View All
            </Link>
          </div>
          {!data || data.recent_publishing.length === 0 ? (
            <div className="py-10 text-center text-sm text-[#9A9AA2]">
              No publishing jobs yet. Connect an account and publish a clip.
            </div>
          ) : (
            <div className="space-y-3">
              {data.recent_publishing.map((r) => (
                <div
                  key={r.id}
                  className="p-3.5 rounded-xl bg-[#1C1C1F] border border-white/[0.06] flex items-center justify-between gap-4"
                >
                  <div className="min-w-0">
                    <div className="text-sm font-medium text-[#F5F5F7] truncate">
                      {r.account_name || r.platform}
                    </div>
                    <div className="text-xs text-[#9A9AA2] truncate mt-0.5 capitalize">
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
