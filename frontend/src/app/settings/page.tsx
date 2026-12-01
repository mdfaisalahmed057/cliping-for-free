"use client";

import React, { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

interface SettingsData {
  transcription: {
    provider: string;
    assemblyai_configured: boolean;
    whisper_model: string;
  };
  llm: {
    primary: string;
    fallbacks: string;
    openai_configured: boolean;
    openrouter_configured: boolean;
    anthropic_configured: boolean;
    google_configured: boolean;
    groq_configured: boolean;
  };
  limits: {
    max_upload_gb: number;
    max_video_duration_hours: number;
    live_stream_max_capture_minutes: number;
  };
  storage: {
    public_media_base_url: string | null;
    database_backend: string;
  };
  social_providers: Array<{
    platform: string;
    display_name: string;
    configured: boolean;
    setup_hint: string | null;
  }>;
}

export default function SettingsPage() {
  const [data, setData] = useState<SettingsData | null>(null);

  useEffect(() => {
    apiFetch<SettingsData>("/api/settings").then(setData).catch(() => {});
  }, []);

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[#F5F5F5]">
          Application Settings
        </h1>
        <p className="text-sm text-[#999999] mt-1">
          Environment-driven configuration status (secrets are kept on the backend and never exposed).
        </p>
      </div>

      {data && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="bg-[#171717] border border-[#292929] rounded-2xl p-6 space-y-3">
            <h2 className="text-base font-semibold text-[#F5F5F5]">
              AI & Transcription
            </h2>
            <div className="text-sm text-[#999999] space-y-1.5">
              <div>
                Transcription Provider:{" "}
                <span className="text-[#F5F5F5]">{data.transcription.provider}</span>
              </div>
              <div>
                AssemblyAI Key:{" "}
                <span className="text-[#F5F5F5]">
                  {data.transcription.assemblyai_configured ? "Configured" : "Not set"}
                </span>
              </div>
              <div>
                Primary LLM: <span className="text-[#F5F5F5]">{data.llm.primary}</span>
              </div>
              <div>
                Database Backend:{" "}
                <span className="text-[#F5F5F5] uppercase">
                  {data.storage.database_backend}
                </span>
              </div>
            </div>
          </div>

          <div className="bg-[#171717] border border-[#292929] rounded-2xl p-6 space-y-3">
            <h2 className="text-base font-semibold text-[#F5F5F5]">
              Big Video & Live Stream Limits
            </h2>
            <div className="text-sm text-[#999999] space-y-1.5">
              <div>
                Max Upload Size:{" "}
                <span className="text-[#F5F5F5]">{data.limits.max_upload_gb} GB</span>
              </div>
              <div>
                Max Video Duration:{" "}
                <span className="text-[#F5F5F5]">
                  {data.limits.max_video_duration_hours} hours
                </span>
              </div>
              <div>
                Max Live Stream Capture:{" "}
                <span className="text-[#F5F5F5]">
                  {data.limits.live_stream_max_capture_minutes} minutes
                </span>
              </div>
              <div>
                Public Media Base URL (Instagram):{" "}
                <span className="text-[#F5F5F5]">
                  {data.storage.public_media_base_url || "Not set"}
                </span>
              </div>
            </div>
          </div>
        </div>
      )}

      <div className="bg-[#171717] border border-[#292929] rounded-2xl p-6 space-y-2">
        <h2 className="text-base font-semibold text-[#F5F5F5]">About & Credits</h2>
        <p className="text-sm text-[#999999]">
          Based on{" "}
          <a
            href="https://supoclip.com"
            target="_blank"
            rel="noreferrer"
            className="text-violet-400 hover:underline"
          >
            SupoClip
          </a>{" "}
          video processing, reframing, and AI moment detection modules (SupoClip
          Noncommercial Source License v1.1). Multi-account publishing engine and X/Twitter
          adapter built standalone.
        </p>
      </div>
    </div>
  );
}

