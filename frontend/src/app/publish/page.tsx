"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import {
  Calendar,
  CheckCircle2,
  CheckSquare,
  Loader2,
  Send,
  Square,
  UploadCloud,
  XCircle,
} from "lucide-react";
import { apiFetch, mediaUrl, uploadFileInChunks } from "@/lib/api";
import { PlatformBadge } from "@/components/BrandIcons";

interface ClipItem {
  id: string;
  title: string;
  description: string;
  hashtags: string[];
  duration_seconds: number;
  has_thumbnail: boolean;
}

interface SocialAccount {
  id: string;
  platform: string;
  display_name: string;
  username: string | null;
  avatar_url: string | null;
  needs_reauth: boolean;
}

interface PublishJob {
  id: string;
  title: string;
  status: string;
  results: Array<{
    id: string;
    platform: string;
    account_name: string;
    status: string;
    upload_progress: number;
    external_url: string | null;
    error_message: string | null;
  }>;
}

function PublishingStudioInner() {
  const params = useSearchParams();
  const initialClipId = params.get("clipId") || "";
  const initialClipIdsParam = params.get("clipIds") || "";

  const [clips, setClips] = useState<ClipItem[]>([]);
  const [accounts, setAccounts] = useState<SocialAccount[]>([]);

  const [videoMode, setVideoMode] = useState<"clip" | "upload">("clip");
  const [selectedClipIds, setSelectedClipIds] = useState<string[]>([]);
  const [uploadFiles, setUploadFiles] = useState<File[]>([]);
  const [uploadPct, setUploadPct] = useState<number | null>(null);

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [hashtags, setHashtags] = useState("shorts, viral");
  const [privacy, setPrivacy] = useState("private");
  const [useClipThumb, setUseClipThumb] = useState(true);

  const [selectedAccountIds, setSelectedAccountIds] = useState<string[]>([]);
  const [scheduleMode, setScheduleMode] = useState<"now" | "later">("now");
  const [scheduledFor, setScheduledFor] = useState("");
  const [staggerMinutes, setStaggerMinutes] = useState(0);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [activeJobs, setActiveJobs] = useState<PublishJob[]>([]);

  useEffect(() => {
    Promise.all([
      apiFetch<{ clips: ClipItem[] }>("/api/clips"),
      apiFetch<{ accounts: SocialAccount[] }>("/api/social/accounts"),
    ])
      .then(([cRes, aRes]) => {
        setClips(cRes.clips);
        setAccounts(aRes.accounts);
        if (initialClipIdsParam) {
          const ids = initialClipIdsParam.split(",").filter(Boolean);
          setSelectedClipIds(ids);
        } else {
          const pick = initialClipId
            ? cRes.clips.find((c) => c.id === initialClipId)
            : cRes.clips[0];
          if (pick) {
            setSelectedClipIds([pick.id]);
            setTitle(pick.title);
            setDescription(pick.description);
            setHashtags((pick.hashtags || []).join(", "));
          }
        }
      })
      .catch((e) => setError(e.message));
  }, [initialClipId, initialClipIdsParam]);

  useEffect(() => {
    if (activeJobs.length === 0) return;
    const allTerminal = activeJobs.every((job) =>
      job.results.every((r) => ["PUBLISHED", "FAILED", "CANCELLED"].includes(r.status))
    );
    if (allTerminal) return;
    const t = setInterval(async () => {
      try {
        const updated = await Promise.all(
          activeJobs.map((j) => apiFetch<PublishJob>(`/api/publish/jobs/${j.id}`))
        );
        setActiveJobs(updated);
      } catch {
        // ignore transient
      }
    }, 1500);
    return () => clearInterval(t);
  }, [activeJobs]);

  const toggleClip = (id: string) => {
    setSelectedClipIds((prev) => {
      const next = prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id];
      if (next.length === 1) {
        const c = clips.find((item) => item.id === next[0]);
        if (c) {
          setTitle(c.title);
          setDescription(c.description);
          setHashtags((c.hashtags || []).join(", "));
        }
      }
      return next;
    });
  };

  const toggleAccount = (id: string) => {
    setSelectedAccountIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (selectedAccountIds.length === 0) {
      setError("Select at least one destination account.");
      return;
    }

    setSubmitting(true);
    try {
      const parsedTags = hashtags
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean);
      const schedIso =
        scheduleMode === "later" && scheduledFor
          ? new Date(scheduledFor).toISOString()
          : undefined;

      if (videoMode === "upload") {
        if (uploadFiles.length === 0) throw new Error("Choose at least one video file.");
        const uploadedPaths: string[] = [];
        for (let i = 0; i < uploadFiles.length; i++) {
          setUploadPct(0);
          const up = await uploadFileInChunks(uploadFiles[i], (p) => setUploadPct(p));
          uploadedPaths.push(up.file_path);
        }
        setUploadPct(null);

        if (uploadedPaths.length === 1) {
          const job = await apiFetch<PublishJob>("/api/publish", {
            method: "POST",
            body: JSON.stringify({
              uploaded_file_path: uploadedPaths[0],
              title: title || uploadFiles[0].name,
              description,
              hashtags: parsedTags,
              privacy_level: privacy,
              account_ids: selectedAccountIds,
              scheduled_for: schedIso,
              idempotency_key: crypto.randomUUID(),
              use_clip_thumbnail: false,
            }),
          });
          setActiveJobs([job]);
        } else {
          const batch = await apiFetch<{ jobs: PublishJob[] }>("/api/publish/batch", {
            method: "POST",
            body: JSON.stringify({
              uploaded_file_paths: uploadedPaths,
              title_override: title.trim() || undefined,
              description_override: description.trim() || undefined,
              hashtags: parsedTags,
              privacy_level: privacy,
              account_ids: selectedAccountIds,
              scheduled_for: schedIso,
              stagger_minutes: staggerMinutes,
              use_clip_thumbnail: false,
            }),
          });
          setActiveJobs(batch.jobs);
        }
      } else {
        if (selectedClipIds.length === 0) throw new Error("Select at least one clip.");
        if (selectedClipIds.length === 1) {
          const job = await apiFetch<PublishJob>("/api/publish", {
            method: "POST",
            body: JSON.stringify({
              clip_id: selectedClipIds[0],
              title,
              description,
              hashtags: parsedTags,
              privacy_level: privacy,
              account_ids: selectedAccountIds,
              scheduled_for: schedIso,
              idempotency_key: crypto.randomUUID(),
              use_clip_thumbnail: useClipThumb,
            }),
          });
          setActiveJobs([job]);
        } else {
          const batch = await apiFetch<{ jobs: PublishJob[] }>("/api/publish/batch", {
            method: "POST",
            body: JSON.stringify({
              clip_ids: selectedClipIds,
              title_override: title.trim() || undefined,
              description_override: description.trim() || undefined,
              hashtags: parsedTags,
              privacy_level: privacy,
              account_ids: selectedAccountIds,
              scheduled_for: schedIso,
              stagger_minutes: staggerMinutes,
              use_clip_thumbnail: useClipThumb,
            }),
          });
          setActiveJobs(batch.jobs);
        }
      }
    } catch (err: any) {
      setError(err.message || "Publishing failed");
      setUploadPct(null);
    } finally {
      setSubmitting(false);
    }
  };

  const selectedAccounts = accounts.filter((a) => selectedAccountIds.includes(a.id));
  const isBatch =
    (videoMode === "clip" && selectedClipIds.length > 1) ||
    (videoMode === "upload" && uploadFiles.length > 1);
  const previewClip =
    videoMode === "clip" && selectedClipIds.length === 1
      ? clips.find((c) => c.id === selectedClipIds[0])
      : null;

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[#F5F5F5]">
          Publishing Studio
        </h1>
        <p className="text-sm text-[#999999] mt-1">
          Select one or multiple videos to publish to a single platform or across all connected accounts.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          <div className="bg-[#171717] border border-[#292929] rounded-2xl p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-[#F5F5F5]">
                1. Select Video(s)
              </h2>
              <span className="text-xs text-violet-300">
                {videoMode === "clip"
                  ? `${selectedClipIds.length} clip(s) selected`
                  : `${uploadFiles.length} file(s) selected`}
              </span>
            </div>

            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setVideoMode("clip")}
                className={`px-4 py-2 rounded-xl text-xs font-medium border transition ${
                  videoMode === "clip"
                    ? "bg-violet-600/15 border-violet-500/40 text-white"
                    : "bg-[#202020] border-[#292929] text-[#999999]"
                }`}
              >
                Clip Library (Multi-Select)
              </button>
              <button
                type="button"
                onClick={() => setVideoMode("upload")}
                className={`px-4 py-2 rounded-xl text-xs font-medium border transition ${
                  videoMode === "upload"
                    ? "bg-violet-600/15 border-violet-500/40 text-white"
                    : "bg-[#202020] border-[#292929] text-[#999999]"
                }`}
              >
                Upload Multiple Videos
              </button>
            </div>

            {videoMode === "clip" ? (
              <div className="space-y-3">
                {clips.length === 0 ? (
                  <p className="text-xs text-[#999999]">
                    No generated clips yet.{" "}
                    <Link href="/create" className="text-violet-400 underline">
                      Create clips first
                    </Link>
                    .
                  </p>
                ) : (
                  <div className="max-h-60 overflow-y-auto space-y-2 pr-1">
                    {clips.map((c) => {
                      const checked = selectedClipIds.includes(c.id);
                      return (
                        <button
                          key={c.id}
                          type="button"
                          onClick={() => toggleClip(c.id)}
                          className={`w-full p-3 rounded-xl border text-left flex items-center justify-between gap-3 transition ${
                            checked
                              ? "bg-violet-600/15 border-violet-500/40"
                              : "bg-[#202020] border-[#292929] hover:border-[#3a3a3a]"
                          }`}
                        >
                          <div className="flex items-center gap-3 min-w-0">
                            {checked ? (
                              <CheckSquare className="w-4 h-4 text-violet-400 shrink-0" />
                            ) : (
                              <Square className="w-4 h-4 text-[#666] shrink-0" />
                            )}
                            <div className="min-w-0">
                              <div className="text-sm font-medium text-[#F5F5F5] truncate">
                                {c.title}
                              </div>
                              <div className="text-xs text-[#999999]">
                                {c.duration_seconds}s
                              </div>
                            </div>
                          </div>
                        </button>
                      );
                    })}
                  </div>
                )}

                {previewClip && (
                  <div className="flex items-center gap-4 p-3 rounded-xl bg-[#202020] border border-[#292929]">
                    <video
                      src={mediaUrl(`/api/clips/${previewClip.id}/file`)}
                      controls
                      className="w-20 h-32 rounded-lg bg-black object-contain"
                    />
                    <div className="text-xs text-[#999999] space-y-1.5">
                      <div className="text-sm font-medium text-[#F5F5F5]">
                        {previewClip.title}
                      </div>
                      {previewClip.has_thumbnail && (
                        <label className="flex items-center gap-2 text-[#F5F5F5] cursor-pointer pt-1">
                          <input
                            type="checkbox"
                            checked={useClipThumb}
                            onChange={(e) => setUseClipThumb(e.target.checked)}
                            className="accent-violet-500"
                          />
                          Attach auto-generated thumbnail (YouTube)
                        </label>
                      )}
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <div>
                <label className="flex items-center gap-2 text-xs text-[#999999] mb-2">
                  <UploadCloud className="w-4 h-4 text-violet-400" />
                  Select one or multiple MP4/MOV files
                </label>
                <input
                  type="file"
                  multiple
                  accept="video/*"
                  onChange={(e) => setUploadFiles(Array.from(e.target.files || []))}
                  className="w-full text-sm text-[#999999] file:mr-4 file:py-2 file:px-4 file:rounded-xl file:border-0 file:bg-[#202020] file:text-[#F5F5F5]"
                />
                {uploadFiles.length > 0 && (
                  <div className="mt-2 space-y-1">
                    {uploadFiles.map((f, i) => (
                      <div key={i} className="text-xs text-violet-300">
                        • {f.name} ({(f.size / (1024 * 1024)).toFixed(1)} MB)
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="bg-[#171717] border border-[#292929] rounded-2xl p-6 space-y-4">
            <h2 className="text-base font-semibold text-[#F5F5F5]">
              2. Post Metadata {isBatch ? "(Optional override for batch)" : ""}
            </h2>
            <div>
              <label className="block text-xs text-[#999999] mb-1">
                {isBatch ? "Shared Title Override (leave blank to use each clip's own title)" : "Title"}
              </label>
              <input
                type="text"
                required={!isBatch}
                maxLength={100}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Catchy title for your Short / Reel / Post"
                className="w-full px-3.5 py-2.5 bg-[#202020] border border-[#292929] rounded-xl text-sm text-[#F5F5F5]"
              />
            </div>
            <div>
              <label className="block text-xs text-[#999999] mb-1">
                {isBatch ? "Shared Description Override (optional)" : "Description / Caption"}
              </label>
              <textarea
                rows={3}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Write your caption..."
                className="w-full px-3.5 py-2.5 bg-[#202020] border border-[#292929] rounded-xl text-sm text-[#F5F5F5]"
              />
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs text-[#999999] mb-1">
                  Hashtags (comma separated)
                </label>
                <input
                  type="text"
                  value={hashtags}
                  onChange={(e) => setHashtags(e.target.value)}
                  className="w-full px-3.5 py-2.5 bg-[#202020] border border-[#292929] rounded-xl text-sm text-[#F5F5F5]"
                />
              </div>
              <div>
                <label className="block text-xs text-[#999999] mb-1">
                  Privacy (YouTube)
                </label>
                <select
                  value={privacy}
                  onChange={(e) => setPrivacy(e.target.value)}
                  className="w-full px-3.5 py-2.5 bg-[#202020] border border-[#292929] rounded-xl text-sm text-[#F5F5F5]"
                >
                  <option value="private">Private</option>
                  <option value="unlisted">Unlisted</option>
                  <option value="public">Public</option>
                </select>
              </div>
            </div>
          </div>

          <div className="bg-[#171717] border border-[#292929] rounded-2xl p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-[#F5F5F5]">
                3. Destination Accounts
              </h2>
              <Link href="/accounts" className="text-xs text-violet-400 hover:underline">
                + Manage Accounts
              </Link>
            </div>
            {accounts.length === 0 ? (
              <p className="text-sm text-[#999999]">
                No connected accounts yet.{" "}
                <Link href="/accounts" className="text-violet-400 underline">
                  Connect YouTube, Instagram, or X
                </Link>
                .
              </p>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {accounts.map((acc) => {
                  const selected = selectedAccountIds.includes(acc.id);
                  return (
                    <button
                      key={acc.id}
                      type="button"
                      onClick={() => toggleAccount(acc.id)}
                      className={`p-3.5 rounded-xl border text-left flex items-center justify-between transition ${
                        selected
                          ? "bg-violet-600/15 border-violet-500/40"
                          : "bg-[#202020] border-[#292929] hover:border-[#3a3a3a]"
                      }`}
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <PlatformBadge platform={acc.platform} />
                        <div className="min-w-0">
                          <div className="text-sm font-medium text-[#F5F5F5] truncate">
                            {acc.display_name}
                          </div>
                          <div className="text-xs text-[#999999] capitalize">
                            {acc.platform} {acc.username ? `· ${acc.username}` : ""}
                          </div>
                        </div>
                      </div>
                      <span
                        className={`w-4 h-4 rounded border flex items-center justify-center text-[10px] ${
                          selected
                            ? "bg-violet-600 border-violet-500 text-white"
                            : "border-[#444]"
                        }`}
                      >
                        {selected ? "✓" : ""}
                      </span>
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        <div className="space-y-6">
          <div className="bg-[#171717] border border-[#292929] rounded-2xl p-6 space-y-5">
            <h2 className="text-base font-semibold text-[#F5F5F5]">
              4. Schedule & Publish
            </h2>

            <div className="flex bg-[#101010] p-1 rounded-xl border border-[#292929]">
              <button
                type="button"
                onClick={() => setScheduleMode("now")}
                className={`flex-1 py-2 text-xs font-medium rounded-lg ${
                  scheduleMode === "now"
                    ? "bg-[#202020] text-[#F5F5F5]"
                    : "text-[#999999]"
                }`}
              >
                Publish Now
              </button>
              <button
                type="button"
                onClick={() => setScheduleMode("later")}
                className={`flex-1 py-2 text-xs font-medium rounded-lg flex items-center justify-center gap-1 ${
                  scheduleMode === "later"
                    ? "bg-[#202020] text-[#F5F5F5]"
                    : "text-[#999999]"
                }`}
              >
                <Calendar className="w-3.5 h-3.5" />
                Schedule
              </button>
            </div>

            {scheduleMode === "later" && (
              <input
                type="datetime-local"
                required
                value={scheduledFor}
                onChange={(e) => setScheduledFor(e.target.value)}
                className="w-full px-3 py-2 bg-[#202020] border border-[#292929] rounded-xl text-sm text-[#F5F5F5]"
              />
            )}

            {isBatch && (
              <div>
                <label className="block text-xs text-[#999999] mb-1">
                  Stagger interval between videos (minutes, 0 = all at once)
                </label>
                <input
                  type="number"
                  min={0}
                  max={10080}
                  value={staggerMinutes}
                  onChange={(e) => setStaggerMinutes(Number(e.target.value))}
                  className="w-full px-3 py-2 bg-[#202020] border border-[#292929] rounded-xl text-sm text-[#F5F5F5]"
                />
              </div>
            )}

            <div className="p-3.5 rounded-xl bg-[#202020] border border-[#292929] space-y-1.5">
              <div className="text-xs font-medium text-[#999999]">
                Selected Destinations ({selectedAccounts.length})
              </div>
              {selectedAccounts.length === 0 ? (
                <div className="text-xs text-[#666]">None selected</div>
              ) : (
                selectedAccounts.map((a) => (
                  <div key={a.id} className="text-xs text-[#F5F5F5] capitalize">
                    • {a.platform}: {a.display_name}
                  </div>
                ))
              )}
            </div>

            {uploadPct !== null && (
              <div className="text-xs text-violet-300">
                Uploading video: {uploadPct}%
              </div>
            )}

            {error && (
              <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/20 text-xs text-red-400">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-3 rounded-xl bg-violet-600 hover:bg-violet-500 text-white text-sm font-medium flex items-center justify-center gap-2 transition disabled:opacity-50"
            >
              {submitting ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Submitting...
                </>
              ) : (
                <>
                  <Send className="w-4 h-4" />
                  {isBatch
                    ? `Publish ${
                        videoMode === "clip" ? selectedClipIds.length : uploadFiles.length
                      } Videos`
                    : scheduleMode === "later"
                    ? "Schedule Publish"
                    : "Publish Now"}
                </>
              )}
            </button>

            {activeJobs.length > 0 && (
              <div className="pt-4 border-t border-[#292929] space-y-4">
                <div className="text-xs font-semibold text-[#F5F5F5]">
                  Batch Results ({activeJobs.length} job{activeJobs.length > 1 ? "s" : ""})
                </div>
                {activeJobs.map((job) => (
                  <div key={job.id} className="space-y-2">
                    <div className="text-xs font-medium text-violet-300 truncate">
                      {job.title} ({job.status})
                    </div>
                    {job.results.map((r) => (
                      <div
                        key={r.id}
                        className="p-2.5 rounded-xl bg-[#202020] border border-[#292929] space-y-1"
                      >
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-medium text-[#F5F5F5] capitalize">
                            {r.platform} · {r.account_name}
                          </span>
                          <span className="text-[#999999]">{r.status}</span>
                        </div>
                        {r.status === "UPLOADING" && (
                          <div className="h-1.5 bg-[#171717] rounded-full overflow-hidden">
                            <div
                              className="h-full bg-violet-500 transition-all"
                              style={{ width: `${r.upload_progress}%` }}
                            />
                          </div>
                        )}
                        {r.status === "PUBLISHED" && r.external_url && (
                          <a
                            href={r.external_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 text-xs text-emerald-400 hover:underline"
                          >
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            View Live Post
                          </a>
                        )}
                        {r.error_message && (
                          <div className="flex items-start gap-1 text-[11px] text-red-400">
                            <XCircle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                            <span>{r.error_message}</span>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </form>
    </div>
  );
}

export default function PublishingStudioPage() {
  return (
    <Suspense fallback={<div className="text-sm text-[#999999]">Loading studio...</div>}>
      <PublishingStudioInner />
    </Suspense>
  );
}
