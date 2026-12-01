"use client";

import React, { useEffect, useState } from "react";
import { Ban, ExternalLink, RefreshCw } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { PlatformBadge } from "@/components/BrandIcons";

interface PublishingJob {
  id: string;
  title: string;
  privacy_level: string;
  status: string;
  scheduled_for: string | null;
  created_at: string;
  results: Array<{
    id: string;
    platform: string;
    account_name: string;
    status: string;
    upload_progress: number;
    attempt_count: number;
    external_url: string | null;
    error_message: string | null;
  }>;
}

export default function PublishingHistoryPage() {
  const [jobs, setJobs] = useState<PublishingJob[]>([]);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    try {
      const res = await apiFetch<{ jobs: PublishingJob[] }>("/api/publish/jobs");
      setJobs(res.jobs);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    const timer = setInterval(load, 4000);
    return () => clearInterval(timer);
  }, []);

  const retryResult = async (resultId: string) => {
    await apiFetch(`/api/publish/results/${resultId}/retry`, { method: "POST" });
    load();
  };

  const cancelJob = async (jobId: string) => {
    await apiFetch(`/api/publish/jobs/${jobId}/cancel`, { method: "POST" });
    load();
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[#F5F5F5]">
            Publishing History
          </h1>
          <p className="text-sm text-[#999999] mt-1">
            Track multi-platform upload statuses, live post links, retries, and scheduled jobs.
          </p>
        </div>
        <button
          type="button"
          onClick={load}
          className="px-3.5 py-2 rounded-xl bg-[#171717] hover:bg-[#202020] border border-[#292929] text-xs font-medium text-[#F5F5F5] flex items-center gap-1.5"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          Refresh
        </button>
      </div>

      {loading ? (
        <div className="py-12 text-center text-sm text-[#999999]">Loading history...</div>
      ) : jobs.length === 0 ? (
        <div className="bg-[#171717] border border-[#292929] rounded-2xl p-12 text-center text-sm text-[#999999]">
          No publishing jobs found.
        </div>
      ) : (
        <div className="space-y-4">
          {jobs.map((job) => (
            <div
              key={job.id}
              className="bg-[#171717] border border-[#292929] rounded-2xl p-5 space-y-4"
            >
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <h3 className="text-base font-semibold text-[#F5F5F5]">{job.title}</h3>
                  <div className="text-xs text-[#999999] mt-0.5">
                    Created {new Date(job.created_at).toLocaleString()} · Privacy:{" "}
                    {job.privacy_level}
                    {job.scheduled_for
                      ? ` · Scheduled for ${new Date(job.scheduled_for).toLocaleString()}`
                      : ""}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <span className="px-2.5 py-1 rounded-full text-xs font-medium bg-[#202020] border border-[#292929] text-[#F5F5F5]">
                    {job.status}
                  </span>
                  {(job.status === "PENDING" || job.status === "PROCESSING") && (
                    <button
                      type="button"
                      onClick={() => cancelJob(job.id)}
                      className="p-1.5 rounded-lg bg-[#202020] hover:bg-red-500/20 text-[#999999] hover:text-red-400"
                      title="Cancel job"
                    >
                      <Ban className="w-4 h-4" />
                    </button>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {job.results.map((r) => (
                  <div
                    key={r.id}
                    className="p-3.5 rounded-xl bg-[#202020] border border-[#292929] flex items-center justify-between gap-3"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <PlatformBadge platform={r.platform} />
                      <div className="min-w-0">
                        <div className="text-sm font-medium text-[#F5F5F5] capitalize truncate">
                          {r.platform} · {r.account_name}
                        </div>
                        <div className="text-xs text-[#999999] mt-0.5">
                          Status: {r.status}
                          {r.status === "UPLOADING" ? ` (${r.upload_progress}%)` : ""}
                          {r.attempt_count > 1 ? ` · Attempt ${r.attempt_count}` : ""}
                        </div>
                        {r.error_message && (
                          <div className="text-xs text-red-400 mt-1 break-words">
                            {r.error_message}
                          </div>
                        )}
                      </div>
                    </div>

                    <div className="flex items-center gap-2 shrink-0">
                      {r.external_url && (
                        <a
                          href={r.external_url}
                          target="_blank"
                          rel="noreferrer"
                          className="px-2.5 py-1.5 rounded-lg bg-emerald-500/15 text-emerald-300 text-xs font-medium flex items-center gap-1 hover:bg-emerald-500/25"
                        >
                          <ExternalLink className="w-3.5 h-3.5" />
                          View
                        </a>
                      )}
                      {r.status === "FAILED" && (
                        <button
                          type="button"
                          onClick={() => retryResult(r.id)}
                          className="px-2.5 py-1.5 rounded-lg bg-violet-600 hover:bg-violet-500 text-white text-xs font-medium flex items-center gap-1"
                        >
                          <RefreshCw className="w-3.5 h-3.5" />
                          Retry
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

