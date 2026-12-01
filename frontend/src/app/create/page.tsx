"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  CheckCircle2,
  Link2,
  Loader2,
  Radio,
  Sparkles,
  UploadCloud,
} from "lucide-react";
import { apiFetch, mediaUrl, uploadFileInChunks } from "@/lib/api";

type SourceMode = "file" | "url" | "live_stream";

interface GeneratedClip {
  id: string;
  title: string;
  description: string;
  hashtags: string[];
  filename: string;
  duration_seconds: number;
  aspect_ratio: string;
  virality_score: number;
  hook_title: string;
}

interface ProjectStatus {
  id: string;
  title: string;
  status: string;
  progress_message: string;
  progress_pct: number;
  summary: string;
  error_message: string | null;
  clips: GeneratedClip[];
}

function extractYoutubeId(value: string): string | null {
  const m = value.match(/(?:v=|youtu\.be\/|live\/|shorts\/|embed\/)([A-Za-z0-9_-]{11})/);
  return m ? m[1] : null;
}

export default function CreateClipsPage() {
  const [sourceMode, setSourceMode] = useState<SourceMode>("file");
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [url, setUrl] = useState("");
  const [title, setTitle] = useState("");
  const [quality, setQuality] = useState("");
  const [liveCaptureSeconds, setLiveCaptureSeconds] = useState(300);
  const [liveFromStart, setLiveFromStart] = useState(false);

  const [maxClips, setMaxClips] = useState(5);
  const [clipLength, setClipLength] = useState("auto");
  const [maxSeconds, setMaxSeconds] = useState("");
  const [outputFormat, setOutputFormat] = useState("vertical");
  const [addSubtitles, setAddSubtitles] = useState(true);
  const [reuseTranscript, setReuseTranscript] = useState(false);
  const [instructions, setInstructions] = useState("");

  const [uploadPct, setUploadPct] = useState<number | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [project, setProject] = useState<ProjectStatus | null>(null);

  useEffect(() => {
    if (!project || project.status === "DONE" || project.status === "FAILED") {
      return;
    }
    const timer = setInterval(async () => {
      try {
        const updated = await apiFetch<ProjectStatus>(`/api/jobs/${project.id}`);
        setProject(updated);
      } catch {
        // ignore transient poll error
      }
    }, 1500);
    return () => clearInterval(timer);
  }, [project]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    setProject(null);

    try {
      let uploadedFilePath: string | undefined;
      let originalFilename: string | undefined;

      if (sourceMode === "file") {
        if (!file) throw new Error("Please select a video file to upload.");
        setUploadPct(0);
        const uploaded = await uploadFileInChunks(file, (pct) => setUploadPct(pct));
        uploadedFilePath = uploaded.file_path;
        originalFilename = uploaded.filename;
        setUploadPct(null);
      } else if (!url.trim()) {
        throw new Error("Please enter a valid URL.");
      }

      const res = await apiFetch<{ project_id: string }>("/api/jobs", {
        method: "POST",
        body: JSON.stringify({
          source_mode: sourceMode,
          title: title.trim() || undefined,
          url: sourceMode !== "file" ? url.trim() : undefined,
          uploaded_file_path: uploadedFilePath,
          original_filename: originalFilename,
          quality: quality.trim() || undefined,
          live_capture_seconds: liveCaptureSeconds,
          live_from_start: liveFromStart,
          max_clips: maxClips,
          clip_length: clipLength,
          max_seconds: maxSeconds ? Number(maxSeconds) : undefined,
          output_format: outputFormat,
          add_subtitles: addSubtitles,
          reuse_transcript: reuseTranscript,
          instructions: instructions.trim() || undefined,
        }),
      });

      const initial = await apiFetch<ProjectStatus>(`/api/jobs/${res.project_id}`);
      setProject(initial);
    } catch (err: any) {
      setError(err.message || "Failed to start clip generation");
      setUploadPct(null);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[#F5F5F5]">
          Create Clips
        </h1>
        <p className="text-sm text-[#999999] mt-1">
          Upload multi-GB videos, paste a YouTube/VOD URL, or capture a live stream to generate vertical 9:16 clips.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          <div className="bg-[#171717] border border-[#292929] rounded-2xl p-6 space-y-5">
            <h2 className="text-base font-semibold text-[#F5F5F5]">1. Video Source</h2>

            <div className="grid grid-cols-3 gap-3">
              {[
                { id: "file", label: "Big Video Upload", sub: "Up to 15 GB (chunked)", icon: UploadCloud },
                { id: "url", label: "Video URL", sub: "YouTube, Twitch, Kick", icon: Link2 },
                { id: "live_stream", label: "Live Stream URL", sub: "Bounded capture / VOD", icon: Radio },
              ].map((tab) => {
                const Icon = tab.icon;
                const active = sourceMode === tab.id;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setSourceMode(tab.id as SourceMode)}
                    className={`p-3.5 rounded-xl border text-left transition ${
                      active
                        ? "bg-violet-600/15 border-violet-500/40 text-[#F5F5F5]"
                        : "bg-[#202020] border-[#292929] text-[#999999] hover:text-[#F5F5F5]"
                    }`}
                  >
                    <Icon className={`w-4 h-4 mb-2 ${active ? "text-violet-400" : ""}`} />
                    <div className="text-sm font-medium">{tab.label}</div>
                    <div className="text-[11px] opacity-80 mt-0.5">{tab.sub}</div>
                  </button>
                );
              })}
            </div>

            <div>
              <label className="block text-xs font-medium text-[#999999] mb-1.5">
                Project Title (optional)
              </label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Founder Podcast Ep. 42"
                className="w-full px-3.5 py-2.5 bg-[#202020] border border-[#292929] rounded-xl text-sm text-[#F5F5F5] focus:outline-none focus:border-violet-500"
              />
            </div>

            {sourceMode === "file" ? (
              <div
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragging(true);
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragging(false);
                  const dropped = e.dataTransfer.files?.[0];
                  if (dropped) setFile(dropped);
                }}
                className={`border-2 border-dashed rounded-2xl p-6 text-center transition ${
                  dragging
                    ? "border-violet-500 bg-violet-500/10"
                    : "border-[#292929] bg-[#202020]/60 hover:border-[#3d3d3d]"
                }`}
              >
                <UploadCloud className="w-8 h-8 text-violet-400 mx-auto mb-2" />
                <p className="text-sm font-medium text-[#F5F5F5]">
                  Drag & drop a video file here, or click to browse
                </p>
                <p className="text-xs text-[#999999] mt-1 mb-4">
                  Supports MP4, MOV, MKV, WEBM, AVI up to 15 GB (chunked upload)
                </p>
                <label className="inline-block px-4 py-2 rounded-xl bg-[#171717] hover:bg-[#292929] border border-[#292929] text-xs font-medium text-[#F5F5F5] cursor-pointer transition">
                  Choose Video File
                  <input
                    type="file"
                    accept="video/*"
                    onChange={(e) => setFile(e.target.files?.[0] || null)}
                    className="hidden"
                  />
                </label>
                {file && (
                  <p className="text-xs text-violet-300 mt-3">
                    Selected: <span className="font-medium">{file.name}</span> (
                    {(file.size / (1024 * 1024)).toFixed(1)} MB)
                  </p>
                )}
              </div>
            ) : (
              <div className="space-y-4">
                <div>
                  <label className="block text-xs font-medium text-[#999999] mb-1.5">
                    {sourceMode === "live_stream"
                      ? "Live Stream URL (YouTube Live, Twitch, Kick, HLS .m3u8, RTMP)"
                      : "Video URL (YouTube, Twitch VOD, Kick VOD)"}
                  </label>
                  <input
                    type="url"
                    required
                    value={url}
                    onChange={(e) => setUrl(e.target.value)}
                    placeholder={
                      sourceMode === "live_stream"
                        ? "https://www.youtube.com/live/..."
                        : "https://www.youtube.com/watch?v=..."
                    }
                    className="w-full px-3.5 py-2.5 bg-[#202020] border border-[#292929] rounded-xl text-sm text-[#F5F5F5] focus:outline-none focus:border-violet-500"
                  />
                  {extractYoutubeId(url) && (
                    <div className="mt-3 flex items-center gap-3 p-2.5 rounded-xl bg-[#202020] border border-[#292929]">
                      <img
                        src={`https://i.ytimg.com/vi/${extractYoutubeId(url)}/hqdefault.jpg`}
                        alt="YouTube video preview"
                        className="w-28 h-16 object-cover rounded-lg"
                      />
                      <div className="text-xs text-[#999999]">
                        <div className="text-[#F5F5F5] font-medium">YouTube source detected</div>
                        <div>ID: {extractYoutubeId(url)}</div>
                      </div>
                    </div>
                  )}
                </div>

                {sourceMode === "live_stream" ? (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 p-4 rounded-xl bg-[#202020] border border-[#292929]">
                    <div>
                      <label className="block text-xs font-medium text-[#999999] mb-1.5">
                        Capture Duration (seconds)
                      </label>
                      <input
                        type="number"
                        min={30}
                        max={1800}
                        value={liveCaptureSeconds}
                        onChange={(e) => setLiveCaptureSeconds(Number(e.target.value))}
                        className="w-full px-3 py-2 bg-[#171717] border border-[#292929] rounded-lg text-sm text-[#F5F5F5]"
                      />
                    </div>
                    <div className="flex items-center pt-5">
                      <label className="flex items-center gap-2 text-sm text-[#F5F5F5] cursor-pointer">
                        <input
                          type="checkbox"
                          checked={liveFromStart}
                          onChange={(e) => setLiveFromStart(e.target.checked)}
                          className="rounded border-[#292929] accent-violet-500"
                        />
                        Capture from stream start (DVR)
                      </label>
                    </div>
                  </div>
                ) : (
                  <div>
                    <label className="block text-xs font-medium text-[#999999] mb-1.5">
                      Max Download Quality (optional, e.g. 720, 1080)
                    </label>
                    <input
                      type="text"
                      value={quality}
                      onChange={(e) => setQuality(e.target.value)}
                      placeholder="1080"
                      className="w-full px-3.5 py-2.5 bg-[#202020] border border-[#292929] rounded-xl text-sm text-[#F5F5F5]"
                    />
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="bg-[#171717] border border-[#292929] rounded-2xl p-6 space-y-5">
            <h2 className="text-base font-semibold text-[#F5F5F5]">
              2. AI & Framing Options
            </h2>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium text-[#999999] mb-1.5">
                  Max Clips
                </label>
                <input
                  type="number"
                  min={1}
                  max={20}
                  value={maxClips}
                  onChange={(e) => setMaxClips(Number(e.target.value))}
                  className="w-full px-3.5 py-2.5 bg-[#202020] border border-[#292929] rounded-xl text-sm text-[#F5F5F5]"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-[#999999] mb-1.5">
                  Clip Duration Preset
                </label>
                <select
                  value={clipLength}
                  onChange={(e) => setClipLength(e.target.value)}
                  className="w-full px-3.5 py-2.5 bg-[#202020] border border-[#292929] rounded-xl text-sm text-[#F5F5F5]"
                >
                  <option value="auto">Auto (AI decides)</option>
                  <option value="short">Short (15–35s)</option>
                  <option value="medium">Medium (35–60s)</option>
                  <option value="long">Long (60–120s)</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-[#999999] mb-1.5">
                  Aspect Ratio & Layout
                </label>
                <select
                  value={outputFormat}
                  onChange={(e) => setOutputFormat(e.target.value)}
                  className="w-full px-3.5 py-2.5 bg-[#202020] border border-[#292929] rounded-xl text-sm text-[#F5F5F5]"
                >
                  <option value="vertical">Vertical 9:16 (Auto Face/Reframe)</option>
                  <option value="vertical_fit">Vertical 9:16 (Blurred Fit)</option>
                  <option value="vertical_pan">Vertical 9:16 (Active Speaker Pan)</option>
                  <option value="vertical_split">Vertical 9:16 (2-Speaker Split)</option>
                  <option value="original">Original Aspect Ratio</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-[#999999] mb-1.5">
                  Hard Max Seconds (optional)
                </label>
                <input
                  type="number"
                  min={5}
                  value={maxSeconds}
                  onChange={(e) => setMaxSeconds(e.target.value)}
                  placeholder="auto"
                  className="w-full px-3.5 py-2.5 bg-[#202020] border border-[#292929] rounded-xl text-sm text-[#F5F5F5]"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#999999] mb-1.5">
                AI Focus Instructions (optional)
              </label>
              <textarea
                rows={2}
                value={instructions}
                onChange={(e) => setInstructions(e.target.value)}
                placeholder="e.g., Focus on contrarian startup advice and emotional stories"
                className="w-full px-3.5 py-2.5 bg-[#202020] border border-[#292929] rounded-xl text-sm text-[#F5F5F5]"
              />
            </div>

            <div className="flex flex-wrap gap-6">
              <label className="flex items-center gap-2 text-sm text-[#F5F5F5] cursor-pointer">
                <input
                  type="checkbox"
                  checked={addSubtitles}
                  onChange={(e) => setAddSubtitles(e.target.checked)}
                  className="accent-violet-500"
                />
                Burn-in word-level subtitles & hook
              </label>
              <label className="flex items-center gap-2 text-sm text-[#F5F5F5] cursor-pointer">
                <input
                  type="checkbox"
                  checked={reuseTranscript}
                  onChange={(e) => setReuseTranscript(e.target.checked)}
                  className="accent-violet-500"
                />
                Reuse cached transcript if available
              </label>
            </div>
          </div>
        </div>

        <div className="space-y-6">
          <div className="bg-[#171717] border border-[#292929] rounded-2xl p-6 space-y-4">
            <h2 className="text-base font-semibold text-[#F5F5F5]">Pipeline Status</h2>

            {uploadPct !== null && (
              <div className="space-y-1.5">
                <div className="flex justify-between text-xs text-[#999999]">
                  <span>Uploading chunks...</span>
                  <span>{uploadPct}%</span>
                </div>
                <div className="h-2 bg-[#202020] rounded-full overflow-hidden">
                  <div
                    className="h-full bg-violet-500 transition-all"
                    style={{ width: `${uploadPct}%` }}
                  />
                </div>
              </div>
            )}

            {error && (
              <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/20 text-xs text-red-400">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={submitting || (project?.status === "PROCESSING")}
              className="w-full py-3 rounded-xl bg-violet-600 hover:bg-violet-500 text-white text-sm font-medium flex items-center justify-center gap-2 transition disabled:opacity-50"
            >
              {submitting || project?.status === "PROCESSING" ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Processing...
                </>
              ) : (
                <>
                  <Sparkles className="w-4 h-4" />
                  Generate Clips
                </>
              )}
            </button>

            {project && (
              <div className="pt-2 space-y-3 border-t border-[#292929]">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-[#999999]">Status</span>
                  <span className="font-medium text-[#F5F5F5]">{project.status}</span>
                </div>
                <div className="text-xs text-[#999999]">{project.progress_message}</div>
                <div className="h-2 bg-[#202020] rounded-full overflow-hidden">
                  <div
                    className="h-full bg-violet-500 transition-all"
                    style={{ width: `${project.progress_pct}%` }}
                  />
                </div>
                {project.error_message && (
                  <p className="text-xs text-red-400">{project.error_message}</p>
                )}
              </div>
            )}
          </div>
        </div>
      </form>

      {project && project.clips.length > 0 && (
        <div className="space-y-4">
          <div className="flex items-center gap-2 text-emerald-400 text-sm font-medium">
            <CheckCircle2 className="w-4 h-4" />
            Generated {project.clips.length} clip(s)
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {project.clips.map((clip) => (
              <div
                key={clip.id}
                className="bg-[#171717] border border-[#292929] rounded-2xl overflow-hidden flex flex-col"
              >
                <video
                  src={mediaUrl(`/api/clips/${clip.id}/file`)}
                  controls
                  preload="metadata"
                  className="w-full aspect-[9/16] max-h-80 bg-black object-contain"
                />
                <div className="p-4 flex-1 flex flex-col justify-between gap-3">
                  <div>
                    <div className="text-sm font-semibold text-[#F5F5F5] line-clamp-2">
                      {clip.title}
                    </div>
                    <div className="text-xs text-[#999999] mt-1">
                      {clip.duration_seconds}s · Virality {clip.virality_score}/100
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <a
                      href={mediaUrl(`/api/clips/${clip.id}/file?download=true`)}
                      className="flex-1 py-2 text-center rounded-xl bg-[#202020] hover:bg-[#292929] text-xs font-medium text-[#F5F5F5] transition"
                    >
                      Download
                    </a>
                    <Link
                      href={`/publish?clipId=${clip.id}`}
                      className="flex-1 py-2 text-center rounded-xl bg-violet-600 hover:bg-violet-500 text-xs font-medium text-white transition"
                    >
                      Publish
                    </Link>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

