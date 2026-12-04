"use client";

import React, { useEffect, useState } from "react";
import {
  CheckCircle2,
  Film,
  Pause,
  Play,
  Scissors,
  Send,
  Sparkles,
  Volume2,
  X,
} from "lucide-react";
import { BorderBeam } from "./BorderBeam";

const CHAPTERS = [
  {
    id: "ingest",
    step: "01",
    label: "Ingest & Live Capture",
    duration: "0:00 – 0:15",
    headline: "Drop a YouTube URL, live stream, or 15 GB file",
    detail: "Chunked 10 MB uploads & bounded live stream capture run directly on your machine.",
    metric: "15.4 GB · 4K60",
    captions: ["Pasting stream URL...", "Downloading source...", "Extracting 48kHz audio..."],
  },
  {
    id: "score",
    step: "02",
    label: "AI Virality Scoring",
    duration: "0:15 – 0:30",
    headline: "AssemblyAI + PydanticAI rank peak hook moments",
    detail: "Word-level timestamps identify high-retention hooks, pacing shifts, and quotable insights.",
    metric: "Virality 96 / 100",
    captions: ["Hook detected at 04:12", "Retention spike +38%", "3 viral segments queued"],
  },
  {
    id: "reframe",
    step: "03",
    label: "9:16 YuNet Reframe",
    duration: "0:30 – 0:45",
    headline: "Face-tracked vertical framing & burned-in captions",
    detail: "OpenCV YuNet keeps speakers centered in 9:16 while styling word-by-word subtitles.",
    metric: "1080 × 1920 · 9:16",
    captions: ["Tracking active speaker", "Applying Studio Pop captions", "Mixing -14 LUFS audio"],
  },
  {
    id: "publish",
    step: "04",
    label: "Multi-Account Publish",
    duration: "0:45 – 1:00",
    headline: "Schedule & ship to YouTube, Instagram, and X",
    detail: "Independent per-destination job tracking with encrypted OAuth tokens stored locally.",
    metric: "3 / 3 Published",
    captions: ["YouTube Shorts · PUBLISHED", "Instagram Reels · PUBLISHED", "X Video · PUBLISHED"],
  },
];

function StudioMotionReel({
  activeIdx,
  playing,
  onSelectChapter,
}: {
  activeIdx: number;
  playing: boolean;
  onSelectChapter: (i: number) => void;
}) {
  const chapter = CHAPTERS[activeIdx];

  return (
    <div className="relative w-full h-full bg-[#0C0C0E] flex flex-col justify-between p-4 sm:p-6 select-none overflow-hidden">
      {/* Subtle studio grid */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 opacity-[0.18]"
        style={{
          backgroundImage:
            "radial-gradient(rgba(255,255,255,0.14) 1px, transparent 1px)",
          backgroundSize: "24px 24px",
        }}
      />

      {/* Top Studio Chrome */}
      <div className="relative z-10 flex items-center justify-between gap-3 border-b border-white/[0.08] pb-3">
        <div className="flex items-center gap-2.5">
          <div className="flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-zinc-700" />
            <span className="w-2.5 h-2.5 rounded-full bg-zinc-700" />
            <span className="w-2.5 h-2.5 rounded-full bg-zinc-700" />
          </div>
          <span className="text-[11px] font-mono text-[#9A9AA2] hidden sm:inline">
            clipping-studio://pipeline-preview
          </span>
        </div>
        <div className="flex items-center gap-2">
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/25 text-[11px] font-mono text-emerald-300">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
            LOCAL ENGINE
          </span>
          <span className="px-2.5 py-1 rounded-full bg-violet-500/10 border border-violet-500/25 text-[11px] font-mono text-violet-300">
            {chapter.metric}
          </span>
        </div>
      </div>

      {/* Center Stage: 16:9 Source -> 9:16 Vertical Output */}
      <div className="relative z-10 grid grid-cols-1 md:grid-cols-12 gap-4 my-4 items-center">
        {/* Left: Source Timeline & Virality Graph */}
        <div className="md:col-span-7 rounded-xl bg-[#141417] border border-white/[0.08] p-4 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-xs font-medium text-[#F5F5F7]">
              <Film className="w-3.5 h-3.5 text-violet-400" />
              <span>{chapter.headline}</span>
            </div>
            <span className="text-[11px] font-mono text-[#9A9AA2]">{chapter.duration}</span>
          </div>

          <p className="text-xs text-[#9A9AA2] leading-relaxed">{chapter.detail}</p>

          {/* Animated Waveform & Playhead */}
          <div className="relative h-20 rounded-lg bg-[#0B0B0D] border border-white/[0.06] px-3 flex items-center gap-1 overflow-hidden">
            {Array.from({ length: 36 }).map((_, i) => {
              const height = 22 + ((i * 19 + activeIdx * 13) % 68);
              const isHot = i >= 10 && i <= 22;
              return (
                <div
                  key={i}
                  style={{
                    height: `${height}%`,
                    animation: playing
                      ? `waveform-bar ${1.1 + (i % 5) * 0.2}s ease-in-out infinite`
                      : "none",
                    animationDelay: `${i * 0.04}s`,
                  }}
                  className={`flex-1 rounded-full transition-colors ${
                    isHot ? "bg-violet-400/80" : "bg-zinc-700/70"
                  }`}
                />
              );
            })}
            {/* Highlighted Clip Window */}
            <div className="absolute inset-y-1.5 left-[28%] right-[36%] rounded-md border border-violet-400/60 bg-violet-500/10 pointer-events-none" />
            {playing && (
              <div className="animate-playhead absolute inset-y-0 w-0.5 bg-white/80 shadow-[0_0_8px_rgba(255,255,255,0.6)] pointer-events-none" />
            )}
          </div>

          {/* Pipeline Status Pills */}
          <div className="flex flex-wrap gap-2">
            {chapter.captions.map((cap, idx) => (
              <span
                key={cap}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-mono border ${
                  idx === 0
                    ? "bg-violet-500/12 text-violet-200 border-violet-500/30"
                    : "bg-[#1A1A1E] text-[#9A9AA2] border-white/[0.06]"
                }`}
              >
                <CheckCircle2 className="w-3 h-3 text-emerald-400" />
                {cap}
              </span>
            ))}
          </div>
        </div>

        {/* Right: 9:16 Vertical Preview */}
        <div className="md:col-span-5 flex justify-center">
          <div className="relative w-44 sm:w-48 aspect-[9/16] max-h-[250px] rounded-2xl bg-gradient-to-b from-[#1B1B22] to-[#0E0E12] border border-white/[0.12] p-3 flex flex-col justify-between shadow-2xl overflow-hidden">
            <div className="flex items-center justify-between text-[10px] font-mono text-[#9A9AA2]">
              <span className="px-1.5 py-0.5 rounded bg-black/50 border border-white/10">
                9:16
              </span>
              <span className="flex items-center gap-1 text-emerald-300">
                <Volume2 className="w-3 h-3" /> -14 LUFS
              </span>
            </div>

            {/* Simulated Speaker Subject + YuNet Tracking Box */}
            <div className="relative flex-1 my-2 rounded-xl bg-[#131318] border border-white/[0.06] flex items-center justify-center overflow-hidden">
              <div className="w-16 h-16 rounded-full bg-violet-500/15 border border-violet-400/30 flex items-center justify-center">
                <Scissors className="w-6 h-6 text-violet-300" />
              </div>
              <div className="absolute inset-4 border border-dashed border-violet-400/45 rounded-lg pointer-events-none" />
              <span className="absolute top-2 left-2 text-[9px] font-mono text-violet-300 bg-violet-950/80 px-1.5 py-0.5 rounded">
                YuNet Face Lock
              </span>
            </div>

            {/* Burned-in Word-Level Subtitle */}
            <div className="text-center py-1.5 px-2 rounded-lg bg-black/75 border border-white/10">
              <span className="text-xs font-bold tracking-tight text-white">
                SHIP{" "}
                <span className="text-violet-300 bg-violet-500/20 px-1 rounded">
                  VIRAL CLIPS
                </span>{" "}
                LOCALLY
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Bottom Chapter Scrubber */}
      <div className="relative z-10 grid grid-cols-2 sm:grid-cols-4 gap-2 pt-2 border-t border-white/[0.08]">
        {CHAPTERS.map((c, idx) => {
          const active = idx === activeIdx;
          return (
            <button
              key={c.id}
              type="button"
              onClick={() => onSelectChapter(idx)}
              className={`text-left px-3 py-2 rounded-xl border transition ${
                active
                  ? "bg-violet-600/15 border-violet-500/35 text-[#F5F5F7]"
                  : "bg-[#141417] border-white/[0.06] text-[#9A9AA2] hover:text-[#F5F5F7] hover:border-white/[0.12]"
              }`}
            >
              <div className="flex items-center justify-between text-[10px] font-mono">
                <span className={active ? "text-violet-300" : "text-[#666670]"}>
                  {c.step}
                </span>
                <span>{c.duration}</span>
              </div>
              <div className="text-xs font-medium truncate mt-0.5">{c.label}</div>
            </button>
          );
        })}
      </div>
    </div>
  );
}

export function HeroVideoDialog({ className = "" }: { className?: string }) {
  const [isOpen, setIsOpen] = useState(false);
  const [activeIdx, setActiveIdx] = useState(0);
  const [playing, setPlaying] = useState(true);

  useEffect(() => {
    if (!playing) return;
    const timer = setInterval(() => {
      setActiveIdx((prev) => (prev + 1) % CHAPTERS.length);
    }, 4200);
    return () => clearInterval(timer);
  }, [playing]);

  return (
    <>
      {/* Inline Main Video Showcase */}
      <div className={`relative group ${className}`}>
        <div className="relative rounded-2xl bg-[#111113] border border-white/[0.1] overflow-hidden shadow-[0_24px_80px_-20px_rgba(0,0,0,0.9)]">
          <BorderBeam size={280} duration={12} borderWidth={1.5} />

          <div className="min-h-[380px] sm:min-h-[430px]">
            <StudioMotionReel
              activeIdx={activeIdx}
              playing={playing}
              onSelectChapter={(i) => {
                setActiveIdx(i);
                setPlaying(false);
              }}
            />
          </div>

          {/* Floating Play / Expand Overlay Button */}
          <div className="absolute top-14 right-5 z-20 flex items-center gap-2">
            <button
              type="button"
              onClick={() => setPlaying((p) => !p)}
              className="px-3 py-1.5 rounded-full bg-[#18181B]/90 hover:bg-[#27272A] border border-white/[0.12] text-xs font-medium text-[#F5F5F7] flex items-center gap-1.5 backdrop-blur-md transition"
            >
              {playing ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
              {playing ? "Pause Reel" : "Play Reel"}
            </button>
            <button
              type="button"
              onClick={() => setIsOpen(true)}
              className="px-3.5 py-1.5 rounded-full bg-violet-600 hover:bg-violet-500 text-xs font-medium text-white flex items-center gap-1.5 shadow-lg shadow-violet-600/25 transition"
            >
              <Sparkles className="w-3.5 h-3.5" />
              Expand Walkthrough
            </button>
          </div>
        </div>
      </div>

      {/* Fullscreen Modal Dialog */}
      {isOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-md p-4 sm:p-6 animate-sub-fade"
          role="dialog"
          aria-modal="true"
          aria-label="Clipping Studio Interactive Walkthrough"
        >
          <div className="relative w-full max-w-5xl rounded-2xl bg-[#0E0E11] border border-white/[0.14] overflow-hidden shadow-2xl">
            <div className="flex items-center justify-between px-5 py-3.5 border-b border-white/[0.08] bg-[#121216]">
              <div className="flex items-center gap-2 text-sm font-medium text-[#F5F5F7]">
                <Send className="w-4 h-4 text-violet-400" />
                Clipping Studio — Interactive Product Reel
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setPlaying((p) => !p)}
                  className="px-3 py-1.5 rounded-lg bg-white/[0.05] hover:bg-white/[0.1] text-xs text-[#F5F5F7] flex items-center gap-1.5 transition"
                >
                  {playing ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
                  {playing ? "Pause" : "Auto-Play"}
                </button>
                <button
                  type="button"
                  onClick={() => setIsOpen(false)}
                  aria-label="Close walkthrough"
                  className="p-1.5 rounded-lg text-[#9A9AA2] hover:text-white hover:bg-white/[0.08] transition"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>

            <div className="min-h-[440px]">
              <StudioMotionReel
                activeIdx={activeIdx}
                playing={playing}
                onSelectChapter={(i) => {
                  setActiveIdx(i);
                  setPlaying(false);
                }}
              />
            </div>
          </div>
        </div>
      )}
    </>
  );
}
