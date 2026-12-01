"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Sliders } from "lucide-react";
import { apiFetch, mediaUrl } from "@/lib/api";

interface ClipItem {
  id: string;
  title: string;
  duration_seconds: number;
  created_at: string;
}

export default function EditorIndexPage() {
  const [clips, setClips] = useState<ClipItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<{ clips: ClipItem[] }>("/api/clips")
      .then((res) => setClips(res.clips))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[#F5F5F5]">
          Clip Editor
        </h1>
        <p className="text-sm text-[#999999] mt-1">
          Choose a clip from your library to add color filters, custom subtitle colors, SFX, and background music.
        </p>
      </div>

      {loading ? (
        <div className="py-12 text-center text-sm text-[#999999]">Loading clips...</div>
      ) : clips.length === 0 ? (
        <div className="bg-[#171717] border border-[#292929] rounded-2xl p-10 text-center text-sm text-[#999999]">
          No clips yet.{" "}
          <Link href="/create" className="text-violet-400 underline">
            Create clips first
          </Link>
          .
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {clips.map((c) => (
            <Link
              key={c.id}
              href={`/editor/${c.id}`}
              className="bg-[#171717] border border-[#292929] hover:border-violet-500/50 rounded-2xl overflow-hidden flex flex-col transition group"
            >
              <video
                src={mediaUrl(`/api/clips/${c.id}/file`)}
                preload="metadata"
                className="w-full aspect-[9/16] max-h-64 bg-black object-contain"
              />
              <div className="p-4 flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <div className="text-sm font-medium text-[#F5F5F5] truncate">
                    {c.title}
                  </div>
                  <div className="text-xs text-[#999999]">{c.duration_seconds}s</div>
                </div>
                <span className="px-3 py-1.5 rounded-xl bg-violet-600/20 text-violet-300 text-xs font-medium flex items-center gap-1.5 group-hover:bg-violet-600 group-hover:text-white transition">
                  <Sliders className="w-3.5 h-3.5" />
                  Open
                </span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

