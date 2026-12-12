"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  CheckCircle2,
  Download,
  Film,
  GripVertical,
  Loader2,
  Music,
  Palette,
  Pause,
  Play,
  Plus,
  RotateCcw,
  Send,
  Sparkles,
  Trash2,
  Type,
  Upload,
  Volume2,
  Wand2,
} from "lucide-react";
import { API_BASE, apiFetch, getToken, mediaUrl } from "@/lib/api";

interface AudioAsset {
  filename: string;
  label: string;
  category: string;
  kind: "sfx" | "music";
  source: "bundled" | "user";
  url: string;
}

interface FilterPreset {
  brightness: number;
  contrast: number;
  saturation: number;
  vignette: boolean;
  warmth: number;
}

interface AssetsPayload {
  presets: Record<string, FilterPreset>;
  fonts: string[];
  sfx: AudioAsset[];
  music: AudioAsset[];
}

interface SfxCueState {
  id: string;
  filename: string;
  label: string;
  source: "bundled" | "user";
  time_seconds: number;
  volume: number;
}

interface VisualCueState {
  id: string;
  kind: string;
  label: string;
  filename: string;
  url: string;
  preview_url?: string;
  start_seconds: number;
  end_seconds: number;
  opacity: number;
}

const ENHANCE_STYLES = [
  { id: "spiral", label: "Spiral" },
  { id: "layercut", label: "Layercut" },
  { id: "billboard", label: "Billboard" },
  { id: "eclipse", label: "Eclipse" },
  { id: "aurora", label: "Aurora" },
  { id: "explainer", label: "Explainer" },
  { id: "retro", label: "Retro" },
  { id: "wine", label: "Wine" },
] as const;

function pickDefaultBgm(clip: any, musicList: AudioAsset[]): AudioAsset | null {
  if (!musicList.length) return null;
  const text = `${clip?.title || ""} ${clip?.hook_title || ""}`.toLowerCase();
  const score = Number(clip?.virality_score || 0);
  if (score >= 80 || /crazy|insane|fight|win|secret|viral|hype/.test(text)) {
    return (
      musicList.find((m) => m.filename.includes("hype-fearless")) ||
      musicList.find((m) => m.filename.includes("hype-")) ||
      musicList[0]
    );
  }
  return (
    musicList.find((m) => m.filename.includes("hype-royalty")) ||
    musicList.find((m) => m.filename.includes("montagem")) ||
    musicList[0]
  );
}

function generateTranscriptSfxCues(
  transcript: string,
  duration: number,
  sfxList: AudioAsset[]
): SfxCueState[] {
  if (!sfxList.length || duration <= 1) return [];

  const findSfx = (patterns: string[], fallbackIdx = 0): AudioAsset => {
    for (const pat of patterns) {
      const hit = sfxList.find(
        (s) =>
          s.filename.toLowerCase().includes(pat) ||
          s.label.toLowerCase().includes(pat) ||
          s.category.toLowerCase().includes(pat)
      );
      if (hit) return hit;
    }
    return sfxList[fallbackIdx % sfxList.length];
  };

  const clean = transcript.trim();
  // Split into clauses/sentences, or word windows if no punctuation
  let segments = clean
    .split(/(?<=[.!?])\s+|\s*[,;—–]\s*/)
    .map((s) => s.trim())
    .filter(Boolean);

  if (segments.length < 3 && clean) {
    const words = clean.split(/\s+/);
    segments = [];
    const chunkSize = Math.max(3, Math.ceil(words.length / Math.min(6, Math.max(3, Math.round(duration / 4)))));
    for (let i = 0; i < words.length; i += chunkSize) {
      segments.push(words.slice(i, i + chunkSize).join(" "));
    }
  }

  if (!segments.length) {
    segments = ["Opening hook", "Key point", "Payoff"];
  }

  const maxCues = Math.min(7, Math.max(3, Math.floor(duration / 3.2)));
  const minGap = Math.max(1.8, duration / (maxCues + 1));
  const cues: SfxCueState[] = [];
  let lastTime = -minGap;

  segments.forEach((seg, idx) => {
    if (cues.length >= maxCues) return;
    const lower = seg.toLowerCase();
    const approxTime = Number(
      Math.max(0.25, Math.min(duration - 0.6, (idx / Math.max(1, segments.length)) * duration)).toFixed(2)
    );
    if (approxTime - lastTime < minGap) return;

    let chosen: AudioAsset | null = null;
    const vol = 0.4;

    if (idx === 0 || /\b(secret|crazy|insane|never|stop|wait|listen|warning|shocking)\b/.test(lower)) {
      chosen = findSfx(["impact", "boom", "riser"], 0);
    } else if (/\?|\b(why|how|truth|actually|realize|key|important|remember)\b/.test(lower)) {
      chosen = findSfx(["ding", "alert", "chime"], 1);
    } else if (/\b(but|however|then|next|suddenly|meanwhile|finally|now)\b/.test(lower)) {
      chosen = findSfx(["whoosh", "transition", "swoosh"], 2);
    } else if (/\d+|%|\b(percent|million|billion|ai|code|fast|quick|hack|tool)\b/.test(lower)) {
      chosen = findSfx(["zap", "glitch", "pop", "ui"], 3);
    } else if (/\b(win|best|success|growth|amazing|easy|done|result|ship)\b/.test(lower)) {
      chosen = findSfx(["success", "chime", "ding"], 4);
    } else if (idx === segments.length - 1 || cues.length === 0) {
      chosen = findSfx(["pop", "shutter", "whoosh"], cues.length);
    }

    if (chosen) {
      cues.push({
        id: crypto.randomUUID(),
        filename: chosen.filename,
        label: chosen.label,
        source: chosen.source,
        time_seconds: approxTime,
        volume: vol,
      });
      lastTime = approxTime;
    }
  });

  // Ensure at least 3 varied cues if transcript was sparse
  if (cues.length < 3 && duration >= 4) {
    const anchors = [0.3, Number((duration * 0.45).toFixed(2)), Number((duration * 0.8).toFixed(2))];
    const fallbacks = [
      findSfx(["impact", "boom"], 0),
      findSfx(["whoosh", "transition"], 1),
      findSfx(["success", "ding", "pop"], 2),
    ];
    anchors.forEach((t, i) => {
      if (cues.length < 3 && !cues.some((c) => Math.abs(c.time_seconds - t) < 1.5)) {
        const asset = fallbacks[i];
        cues.push({
          id: crypto.randomUUID(),
          filename: asset.filename,
          label: asset.label,
          source: asset.source,
          time_seconds: t,
          volume: 0.78,
        });
      }
    });
  }

  return cues.sort((a, b) => a.time_seconds - b.time_seconds);
}

export default function ClipEditorPage() {
  const params = useParams();
  const router = useRouter();
  const clipId = String(params.clipId || "");
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const bgmAudioRef = useRef<HTMLAudioElement | null>(null);
  const previewAudioRef = useRef<HTMLAudioElement | null>(null);
  const activeSfxAudiosRef = useRef<Set<HTMLAudioElement>>(new Set());
  const triggeredCuesRef = useRef<Set<string>>(new Set());
  const sfxTrackRef = useRef<HTMLDivElement | null>(null);
  const lastTimeRef = useRef<number>(0);

  const [clip, setClip] = useState<any>(null);
  const [assets, setAssets] = useState<AssetsPayload | null>(null);
  const [activeTab, setActiveTab] = useState<"filters" | "subtitles" | "sfx" | "music">("filters");
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(15);
  const [isPlaying, setIsPlaying] = useState(false);

  // Filter state
  const [preset, setPreset] = useState("original");
  const [brightness, setBrightness] = useState(0);
  const [contrast, setContrast] = useState(1);
  const [saturation, setSaturation] = useState(1);
  const [warmth, setWarmth] = useState(0);
  const [sharpness, setSharpness] = useState(0);
  const [vignette, setVignette] = useState(false);

  // Subtitle state
  const [subEnabled, setSubEnabled] = useState(true);
  const [subText, setSubText] = useState("");
  const [subColor, setSubColor] = useState("#FFFFFF");
  const [subHighlight, setSubHighlight] = useState("#FACC15");
  const [subOutline, setSubOutline] = useState("#000000");
  const [subFont, setSubFont] = useState("Inter");
  const [subSize, setSubSize] = useState(54);
  const [subPos, setSubPos] = useState<"bottom" | "center" | "top">("bottom");
  const [subAnimation, setSubAnimation] = useState<"pop" | "karaoke" | "fade" | "slide_up" | "none">("pop");

  // Audio state
  const [voiceVolume, setVoiceVolume] = useState(1.0);
  const [selectedBgm, setSelectedBgm] = useState<AudioAsset | null>(null);
  const [bgmVolume, setBgmVolume] = useState(0.25);
  const [sfxSearch, setSfxSearch] = useState("");
  const [sfxCategory, setSfxCategory] = useState("all");
  const [sfxCues, setSfxCues] = useState<SfxCueState[]>([]);
  const [visualCues, setVisualCues] = useState<VisualCueState[]>([]);
  const [enhanceStyle, setEnhanceStyle] = useState<string>("spiral");
  const [enhancing, setEnhancing] = useState(false);
  const [selectedCueId, setSelectedCueId] = useState<string | null>(null);
  const [draggingCueId, setDraggingCueId] = useState<string | null>(null);
  const [playingPreviewKey, setPlayingPreviewKey] = useState<string | null>(null);
  const [enhanceNotice, setEnhanceNotice] = useState("");

  const [rendering, setRendering] = useState(false);
  const [error, setError] = useState("");
  const [renderedId, setRenderedId] = useState<string | null>(null);

  const loadAssets = async () => {
    const a = await apiFetch<AssetsPayload>("/api/editor/assets");
    setAssets(a);
  };

  useEffect(() => {
    if (!clipId) return;
    Promise.all([apiFetch(`/api/clips/${clipId}`), apiFetch<AssetsPayload>("/api/editor/assets")])
      .then(([cData, aData]) => {
        setClip(cData);
        setDuration(Number(cData.duration_seconds || 15));
        setSubText(
          cData.transcript_text || cData.reasoning || cData.title || "Your custom subtitle text"
        );
        setAssets(aData);
        const defBgm = pickDefaultBgm(cData, aData.music);
        if (defBgm) setSelectedBgm(defBgm);
      })
      .catch((e) => setError(e.message));
  }, [clipId]);

  useEffect(() => {
    const bgmEl = bgmAudioRef.current;
    if (!bgmEl) return;
    if (!selectedBgm || renderedId) {
      bgmEl.pause();
      bgmEl.removeAttribute("src");
      return;
    }
    bgmEl.src = mediaUrl(selectedBgm.url);
    bgmEl.volume = bgmVolume;
    if (videoRef.current && !videoRef.current.paused) {
      bgmEl.currentTime = videoRef.current.currentTime % (bgmEl.duration || 60);
      bgmEl.play().catch(() => {});
    }
  }, [selectedBgm, renderedId]);

  useEffect(() => {
    if (bgmAudioRef.current) bgmAudioRef.current.volume = bgmVolume;
  }, [bgmVolume]);

  useEffect(() => {
    if (videoRef.current) videoRef.current.volume = Math.min(1, Math.max(0, voiceVolume));
  }, [voiceVolume]);

  const applyPreset = (name: string) => {
    setPreset(name);
    const p = assets?.presets[name];
    if (!p) return;
    setBrightness(p.brightness);
    setContrast(p.contrast);
    setSaturation(p.saturation);
    setVignette(p.vignette);
    setWarmth(p.warmth);
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
      if (e.code === "Space") {
        e.preventDefault();
        togglePlayPause();
      } else if ((e.code === "Delete" || e.code === "Backspace") && selectedCueId) {
        setSfxCues((prev) => prev.filter((c) => c.id !== selectedCueId));
        setSelectedCueId(null);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [selectedCueId]);

  const stopAllSfx = () => {
    activeSfxAudiosRef.current.forEach((a) => {
      a.pause();
      a.currentTime = 0;
    });
    activeSfxAudiosRef.current.clear();
  };

  const stopPreviewAudio = () => {
    const p = previewAudioRef.current;
    if (p) {
      p.pause();
      p.currentTime = 0;
    }
    setPlayingPreviewKey(null);
  };

  useEffect(() => {
    return () => {
      stopAllSfx();
      stopPreviewAudio();
      bgmAudioRef.current?.pause();
    };
  }, []);

  const autoEnhance = async () => {
    setError("");
    setEnhancing(true);
    try {
      const transcriptSource =
        clip?.transcript_text || subText || clip?.reasoning || clip?.title || "";

      const res = await apiFetch<{
        style: string;
        label: string;
        preset: string;
        preset_values: FilterPreset;
        subtitles: {
          enabled: boolean;
          text: string;
          text_color: string;
          highlight_color: string;
          font_name: string;
          animation: "pop" | "karaoke" | "fade" | "slide_up" | "none";
        };
        sfx_cues?: SfxCueState[];
        visual_cues: VisualCueState[];
      }>(`/api/editor/auto-enhance/${clipId}`, {
        method: "POST",
        body: JSON.stringify({
          style: enhanceStyle,
          transcript: transcriptSource,
        }),
      });

      setPreset(res.preset);
      setBrightness(res.preset_values.brightness);
      setContrast(res.preset_values.contrast);
      setSaturation(res.preset_values.saturation);
      setVignette(res.preset_values.vignette);
      setWarmth(res.preset_values.warmth);
      setSharpness(0.3);

      setSubEnabled(res.subtitles.enabled);
      if (res.subtitles.text) setSubText(res.subtitles.text);
      setSubColor(res.subtitles.text_color);
      setSubHighlight(res.subtitles.highlight_color);
      setSubFont(res.subtitles.font_name);
      setSubAnimation(res.subtitles.animation);

      setVisualCues(res.visual_cues || []);

      if (!selectedBgm && assets?.music.length) {
        setSelectedBgm(pickDefaultBgm(clip, assets.music));
      }
      setBgmVolume(0.24);

      const syncedSfx =
        res.sfx_cues && res.sfx_cues.length > 0
          ? res.sfx_cues
          : generateTranscriptSfxCues(transcriptSource, duration, assets?.sfx || []);
      if (syncedSfx.length > 0) {
        setSfxCues(syncedSfx);
        setSelectedCueId(syncedSfx[0].id);
        triggeredCuesRef.current.clear();
      }

      setEnhanceNotice(
        `${res.label} Auto-Enhance: ${res.visual_cues.length} motion FX synced with ${syncedSfx.length} SFX`
      );
    } catch (err: any) {
      setError(err?.message || "Auto-Enhance failed");
    } finally {
      setEnhancing(false);
    }
  };

  const resetAll = () => {
    stopAllSfx();
    stopPreviewAudio();
    triggeredCuesRef.current.clear();
    applyPreset("original");
    setSharpness(0);
    setSubEnabled(true);
    setSubAnimation("pop");
    setVoiceVolume(1.0);
    setSelectedBgm(pickDefaultBgm(clip, assets?.music || []));
    setBgmVolume(0.25);
    setSfxCues([]);
    setVisualCues([]);
    setSelectedCueId(null);
    setRenderedId(null);
    setEnhanceNotice("");
  };

  const togglePlayPause = () => {
    const v = videoRef.current;
    if (!v) return;
    if (v.paused) {
      stopPreviewAudio();
      v.play().catch(() => {});
    } else {
      v.pause();
    }
  };

  const seekTo = (t: number) => {
    const clamped = Math.max(0, Math.min(duration, t));
    stopAllSfx();
    triggeredCuesRef.current.clear();
    lastTimeRef.current = clamped;
    if (videoRef.current) videoRef.current.currentTime = clamped;
    setCurrentTime(clamped);
  };

  const previewAudio = (asset: AudioAsset) => {
    const p = previewAudioRef.current;
    if (!p) return;
    const key = `${asset.source}:${asset.filename}`;
    if (playingPreviewKey === key && !p.paused) {
      stopPreviewAudio();
      return;
    }

    // Prevent overlapping playback: pause video, BGM, and any active SFX
    if (videoRef.current && !videoRef.current.paused) {
      videoRef.current.pause();
    }
    bgmAudioRef.current?.pause();
    stopAllSfx();

    p.pause();
    p.src = mediaUrl(asset.url);
    p.load();
    p.currentTime = 0;
    p.volume = asset.kind === "music" ? Math.max(0.35, bgmVolume) : 0.85;
    setPlayingPreviewKey(key);
    p.play().catch((err) => {
      setPlayingPreviewKey(null);
      setError(err?.message || "Unable to play audio preview");
    });
  };

  const uploadAudio = async (kind: "sfx" | "music", file: File) => {
    const form = new FormData();
    form.append("kind", kind);
    form.append("file", file);
    const token = getToken();
    const res = await fetch(`${API_BASE}/api/editor/assets/upload`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: form,
    });
    if (!res.ok) throw new Error("Audio upload failed");
    await loadAssets();
  };

  const addSfxAtTime = (asset: AudioAsset, timeSec: number) => {
    const id = crypto.randomUUID();
    const clamped = Number(Math.max(0, Math.min(duration - 0.1, timeSec)).toFixed(2));
    setSfxCues((prev) => [
      ...prev,
      {
        id,
        filename: asset.filename,
        label: asset.label,
        source: asset.source,
        time_seconds: clamped,
        volume: 0.85,
      },
    ]);
    setSelectedCueId(id);
    previewAudio(asset);
  };

  const handleTrackDrop = (e: React.DragEvent<HTMLDivElement>, targetTrack: "sfx" | "music") => {
    e.preventDefault();
    const raw = e.dataTransfer.getData("application/json");
    if (!raw) return;
    try {
      const data = JSON.parse(raw);
      if (targetTrack === "sfx" && data.type === "sfx" && sfxTrackRef.current) {
        const rect = sfxTrackRef.current.getBoundingClientRect();
        const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
        addSfxAtTime(data.asset, ratio * duration);
      } else if (targetTrack === "sfx" && data.type === "move_cue" && sfxTrackRef.current) {
        const rect = sfxTrackRef.current.getBoundingClientRect();
        const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
        const newTime = Number((ratio * duration).toFixed(2));
        setSfxCues((prev) =>
          prev.map((c) => (c.id === data.cueId ? { ...c, time_seconds: newTime } : c))
        );
        setDraggingCueId(null);
      } else if (targetTrack === "music" && data.type === "music") {
        setSelectedBgm(data.asset);
        previewAudio(data.asset);
      }
    } catch {
      // ignore invalid drag
    }
  };

  const handleVideoTimeUpdate = (e: React.SyntheticEvent<HTMLVideoElement>) => {
    const vid = e.currentTarget;
    const now = vid.currentTime;
    const prev = lastTimeRef.current;
    setCurrentTime(now);

    // Handle natural loop/restart
    if (now < prev - 0.5) {
      triggeredCuesRef.current.clear();
      stopAllSfx();
    }

    if (!vid.paused && !renderedId && now >= prev && now - prev < 0.6) {
      for (const cue of sfxCues) {
        if (
          !triggeredCuesRef.current.has(cue.id) &&
          cue.time_seconds >= prev &&
          cue.time_seconds <= now + 0.05
        ) {
          triggeredCuesRef.current.add(cue.id);
          const audio = new Audio(
            mediaUrl(`/api/editor/assets/sfx/${cue.source}/${cue.filename}`)
          );
          audio.volume = Math.min(1, cue.volume);
          activeSfxAudiosRef.current.add(audio);
          audio.addEventListener("ended", () => {
            activeSfxAudiosRef.current.delete(audio);
          });
          audio.play().catch(() => {
            activeSfxAudiosRef.current.delete(audio);
          });
        }
      }
    }
    lastTimeRef.current = now;
  };

  const subtitleChunkInfo = useMemo(() => {
    if (!subEnabled || !subText.trim()) return { words: [] as string[], chunkIdx: 0, activeWordIdx: 0 };
    const words = subText.trim().split(/\s+/);
    const chunks: string[][] = [];
    for (let i = 0; i < words.length; i += 4) {
      chunks.push(words.slice(i, i + 4));
    }
    if (!chunks.length) return { words: [] as string[], chunkIdx: 0, activeWordIdx: 0 };
    const dur = Math.max(1, duration);
    const progress = (currentTime / dur) * chunks.length;
    const chunkIdx = Math.min(chunks.length - 1, Math.floor(progress));
    const chunkWords = chunks[chunkIdx];
    const within = progress - chunkIdx;
    const activeWordIdx = Math.min(chunkWords.length - 1, Math.floor(within * chunkWords.length));
    return { words: chunkWords, chunkIdx, activeWordIdx };
  }, [subEnabled, subText, currentTime, duration]);

  const cssFilter = useMemo(() => {
    if (renderedId) return "none";
    const b = 1 + brightness;
    const sepia = warmth > 0 ? warmth * 1.2 : 0;
    const hue = warmth < 0 ? warmth * 120 : 0;
    return `brightness(${b.toFixed(2)}) contrast(${contrast.toFixed(2)}) saturate(${saturation.toFixed(2)}) sepia(${sepia.toFixed(2)}) hue-rotate(${hue.toFixed(0)}deg)`;
  }, [brightness, contrast, saturation, warmth, renderedId]);

  const sfxCategories = useMemo(() => {
    const cats = new Set<string>(["all"]);
    (assets?.sfx || []).forEach((s) => cats.add(s.category));
    return Array.from(cats);
  }, [assets]);

  const filteredSfx = useMemo(() => {
    const list = assets?.sfx || [];
    const q = sfxSearch.trim().toLowerCase();
    return list.filter((s) => {
      if (sfxCategory !== "all" && s.category !== sfxCategory) return false;
      if (!q) return true;
      return s.label.toLowerCase().includes(q) || s.category.toLowerCase().includes(q);
    });
  }, [assets, sfxSearch, sfxCategory]);

  const handleRender = async () => {
    setError("");
    setRendering(true);
    try {
      const res = await apiFetch<{ id: string }>(`/api/editor/render/${clipId}`, {
        method: "POST",
        body: JSON.stringify({
          title: `${clip?.title || "Clip"} (Edited)`,
          preset,
          brightness,
          contrast,
          saturation,
          vignette,
          sharpness,
          warmth,
          voice_volume: voiceVolume,
          bgm_source: selectedBgm?.source,
          bgm_filename: selectedBgm?.filename,
          bgm_volume: bgmVolume,
          sfx_cues: sfxCues.map((c) => ({
            source: c.source,
            filename: c.filename,
            time_seconds: c.time_seconds,
            volume: c.volume,
          })),
          visual_cues: visualCues.map((vc) => ({
            filename: vc.filename,
            start_seconds: vc.start_seconds,
            end_seconds: vc.end_seconds,
            opacity: vc.opacity,
          })),
          subtitles: {
            enabled: subEnabled,
            text: subText,
            text_color: subColor,
            highlight_color: subHighlight,
            outline_color: subOutline,
            font_name: subFont,
            font_size: subSize,
            position: subPos,
            animation: subAnimation,
          },
        }),
      });
      setRenderedId(res.id);
      if (bgmAudioRef.current) bgmAudioRef.current.pause();
    } catch (err: any) {
      setError(err.message || "Render failed");
    } finally {
      setRendering(false);
    }
  };

  const selectedCue = sfxCues.find((c) => c.id === selectedCueId) || null;
  const subAnimClass =
    subAnimation === "pop"
      ? "animate-sub-pop"
      : subAnimation === "fade"
      ? "animate-sub-fade"
      : subAnimation === "slide_up"
      ? "animate-sub-slide"
      : "";

  return (
    <div className="space-y-4">
      <audio
        ref={previewAudioRef}
        className="hidden"
        onEnded={() => setPlayingPreviewKey(null)}
        onError={() => setPlayingPreviewKey(null)}
      />
      <audio ref={bgmAudioRef} loop className="hidden" />

      {enhanceNotice && (
        <div className="px-4 py-2.5 rounded-xl bg-amber-500/10 border border-amber-500/25 text-xs text-amber-200 flex items-center justify-between gap-3">
          <span>{enhanceNotice}</span>
          <button
            type="button"
            onClick={() => setEnhanceNotice("")}
            className="text-amber-300/80 hover:text-amber-100 text-[11px]"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* TOP STUDIO HEADER */}
      <div className="flex flex-wrap items-center justify-between gap-3 bg-[#171717] border border-[#292929] rounded-2xl px-4 py-3">
        <div className="flex items-center gap-3">
          <Link
            href="/clips"
            className="p-2 rounded-xl bg-[#202020] border border-[#292929] text-[#999999] hover:text-[#F5F5F5]"
          >
            <ArrowLeft className="w-4 h-4" />
          </Link>
          <div>
            <h1 className="text-base font-semibold text-[#F5F5F5]">
              CapCut-Style Clip Studio
            </h1>
            <p className="text-xs text-[#999999] truncate max-w-md">
              {clip ? clip.title : "Loading clip..."} — Drag & drop SFX or Music onto the timeline below
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={enhanceStyle}
            onChange={(e) => setEnhanceStyle(e.target.value)}
            aria-label="Auto-Enhance Style"
            className="px-2.5 py-2 rounded-xl bg-[#202020] border border-[#292929] text-xs font-medium text-[#F5F5F5] focus:outline-none focus:border-emerald-500"
          >
            {ENHANCE_STYLES.map((st) => (
              <option key={st.id} value={st.id}>
                Style: {st.label}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={autoEnhance}
            disabled={enhancing}
            className="px-3 py-2 rounded-xl bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/35 text-xs font-medium text-emerald-300 flex items-center gap-1.5 disabled:opacity-50"
          >
            {enhancing ? (
              <>
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                Enhancing...
              </>
            ) : (
              <>
                <Wand2 className="w-3.5 h-3.5" />
                Auto-Enhance
              </>
            )}
          </button>
          <button
            type="button"
            onClick={resetAll}
            className="px-3 py-2 rounded-xl bg-[#202020] hover:bg-[#292929] border border-[#292929] text-xs font-medium text-[#999999] flex items-center gap-1.5"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Reset
          </button>
          <button
            type="button"
            onClick={handleRender}
            disabled={rendering}
            className="px-4 py-2 rounded-xl bg-violet-600 hover:bg-violet-500 text-xs font-medium text-white flex items-center gap-1.5 disabled:opacity-50"
          >
            {rendering ? (
              <>
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                Exporting...
              </>
            ) : (
              <>
                <Sparkles className="w-3.5 h-3.5" />
                Export & Save Clip
              </>
            )}
          </button>
          {renderedId && (
            <>
              <a
                href={mediaUrl(`/api/clips/${renderedId}/file?download=true`)}
                className="px-3 py-2 rounded-xl bg-[#202020] hover:bg-[#292929] border border-[#292929] text-xs font-medium text-[#F5F5F5] flex items-center gap-1.5"
              >
                <Download className="w-3.5 h-3.5" />
                Download
              </a>
              <Link
                href={`/publish?clipId=${renderedId}`}
                className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-xs font-medium text-white flex items-center gap-1.5"
              >
                <Send className="w-3.5 h-3.5" />
                Publish
              </Link>
            </>
          )}
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/20 text-xs text-red-400">
          {error}
        </div>
      )}

      {renderedId && (
        <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/25 text-xs text-emerald-300 flex items-center justify-between">
          <span className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4" />
            Exported! Now previewing the final rendered clip with burned-in filters, animations, BGM, and SFX.
          </span>
          <button type="button" onClick={() => setRenderedId(null)} className="underline font-medium">
            Return to Editor Draft
          </button>
        </div>
      )}

      {/* MIDDLE SPLIT: LEFT CONFIG/ASSETS + RIGHT LARGE VIDEO PREVIEW */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* LEFT CONFIG PANEL */}
        <div className="lg:col-span-5 bg-[#171717] border border-[#292929] rounded-2xl flex flex-col overflow-hidden h-[540px]">
          <div className="grid grid-cols-4 border-b border-[#292929] bg-[#101010] shrink-0">
            {[
              { id: "filters", label: "Filters", icon: Palette },
              { id: "subtitles", label: "Subtitles", icon: Type },
              { id: "sfx", label: `SFX (${assets?.sfx.length || 47})`, icon: Volume2 },
              { id: "music", label: "Music", icon: Music },
            ].map((t) => {
              const Icon = t.icon;
              const active = activeTab === t.id;
              return (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setActiveTab(t.id as any)}
                  className={`py-3 px-2 text-xs font-medium flex flex-col items-center gap-1 border-b-2 transition ${
                    active
                      ? "border-violet-500 text-violet-300 bg-[#171717]"
                      : "border-transparent text-[#999999] hover:text-[#F5F5F5]"
                  }`}
                >
                  <Icon className="w-4 h-4" />
                  <span>{t.label}</span>
                </button>
              );
            })}
          </div>

          <div className="p-4 space-y-4 overflow-y-auto flex-1">
            {activeTab === "filters" && (
              <>
                <div>
                  <div className="text-xs font-medium text-[#999999] mb-2">Color Presets</div>
                  <div className="grid grid-cols-3 gap-2">
                    {Object.keys(assets?.presets || {}).map((name) => (
                      <button
                        key={name}
                        type="button"
                        onClick={() => applyPreset(name)}
                        className={`py-2 px-2 rounded-xl text-xs font-medium capitalize border transition ${
                          preset === name
                            ? "bg-violet-600/20 border-violet-500 text-violet-200"
                            : "bg-[#202020] border-[#292929] text-[#999999] hover:text-[#F5F5F5]"
                        }`}
                      >
                        {name.replace("_", " ")}
                      </button>
                    ))}
                  </div>
                </div>
                <div className="space-y-3">
                  {[
                    { label: "Brightness", val: brightness, set: setBrightness, min: -0.4, max: 0.4, step: 0.02 },
                    { label: "Contrast", val: contrast, set: setContrast, min: 0.6, max: 1.8, step: 0.05 },
                    { label: "Saturation", val: saturation, set: setSaturation, min: 0, max: 2.2, step: 0.05 },
                    { label: "Warmth / Cool", val: warmth, set: setWarmth, min: -0.25, max: 0.25, step: 0.02 },
                    { label: "Sharpness", val: sharpness, set: setSharpness, min: 0, max: 1.5, step: 0.1 },
                  ].map((s) => (
                    <div key={s.label}>
                      <div className="flex justify-between text-xs mb-1">
                        <span className="text-[#999999]">{s.label}</span>
                        <span className="text-[#F5F5F5]">{s.val.toFixed(2)}</span>
                      </div>
                      <input
                        type="range"
                        min={s.min}
                        max={s.max}
                        step={s.step}
                        value={s.val}
                        onChange={(e) => s.set(Number(e.target.value))}
                        className="w-full accent-violet-500"
                      />
                    </div>
                  ))}
                  <label className="flex items-center gap-2 text-xs text-[#F5F5F5] cursor-pointer">
                    <input
                      type="checkbox"
                      checked={vignette}
                      onChange={(e) => setVignette(e.target.checked)}
                      className="accent-violet-500"
                    />
                    Cinematic Vignette
                  </label>
                </div>
              </>
            )}

            {activeTab === "subtitles" && (
              <div className="space-y-4">
                <label className="flex items-center gap-2 text-sm font-medium text-[#F5F5F5] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={subEnabled}
                    onChange={(e) => setSubEnabled(e.target.checked)}
                    className="accent-violet-500"
                  />
                  Enable animated subtitles
                </label>

                <div>
                  <label className="block text-xs text-[#999999] mb-1">Animation Style</label>
                  <div className="grid grid-cols-3 gap-2">
                    {[
                      { id: "pop", label: "Pop Bounce" },
                      { id: "karaoke", label: "Karaoke" },
                      { id: "slide_up", label: "Slide Up" },
                      { id: "fade", label: "Fade" },
                      { id: "none", label: "Static" },
                    ].map((anim) => (
                      <button
                        key={anim.id}
                        type="button"
                        onClick={() => setSubAnimation(anim.id as any)}
                        className={`py-2 px-2 rounded-xl text-xs font-medium border transition ${
                          subAnimation === anim.id
                            ? "bg-violet-600/20 border-violet-500 text-violet-200"
                            : "bg-[#202020] border-[#292929] text-[#999999]"
                        }`}
                      >
                        {anim.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <label className="block text-xs text-[#999999] mb-1">Subtitle Text</label>
                  <textarea
                    rows={3}
                    value={subText}
                    onChange={(e) => setSubText(e.target.value)}
                    className="w-full px-3 py-2 bg-[#202020] border border-[#292929] rounded-xl text-xs text-[#F5F5F5]"
                  />
                </div>

                <div className="grid grid-cols-3 gap-2">
                  <div>
                    <label className="block text-[11px] text-[#999999] mb-1">Text</label>
                    <input
                      type="color"
                      value={subColor}
                      onChange={(e) => setSubColor(e.target.value)}
                      className="w-full h-8 rounded-lg bg-[#202020] border border-[#292929] cursor-pointer"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] text-[#999999] mb-1">Highlight</label>
                    <input
                      type="color"
                      value={subHighlight}
                      onChange={(e) => setSubHighlight(e.target.value)}
                      className="w-full h-8 rounded-lg bg-[#202020] border border-[#292929] cursor-pointer"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] text-[#999999] mb-1">Outline</label>
                    <input
                      type="color"
                      value={subOutline}
                      onChange={(e) => setSubOutline(e.target.value)}
                      className="w-full h-8 rounded-lg bg-[#202020] border border-[#292929] cursor-pointer"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs text-[#999999] mb-1">Font</label>
                    <select
                      value={subFont}
                      onChange={(e) => setSubFont(e.target.value)}
                      className="w-full px-3 py-2 bg-[#202020] border border-[#292929] rounded-xl text-xs text-[#F5F5F5]"
                    >
                      {(assets?.fonts || ["Inter"]).map((f) => (
                        <option key={f} value={f}>{f}</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs text-[#999999] mb-1">Position</label>
                    <select
                      value={subPos}
                      onChange={(e) => setSubPos(e.target.value as any)}
                      className="w-full px-3 py-2 bg-[#202020] border border-[#292929] rounded-xl text-xs text-[#F5F5F5]"
                    >
                      <option value="bottom">Bottom</option>
                      <option value="center">Center</option>
                      <option value="top">Top</option>
                    </select>
                  </div>
                </div>

                <div>
                  <div className="flex justify-between text-xs mb-1">
                    <span className="text-[#999999]">Font Size</span>
                    <span className="text-[#F5F5F5]">{subSize}px</span>
                  </div>
                  <input
                    type="range"
                    min={28}
                    max={96}
                    value={subSize}
                    onChange={(e) => setSubSize(Number(e.target.value))}
                    className="w-full accent-violet-500"
                  />
                </div>
              </div>
            )}

            {activeTab === "sfx" && (
              <div className="space-y-3">
                <div className="text-[11px] text-violet-300 bg-violet-500/10 border border-violet-500/20 rounded-xl px-3 py-2">
                  Tip: Drag any sound effect below and drop it onto the <strong>SFX Track</strong> in the timeline!
                </div>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={sfxSearch}
                    onChange={(e) => setSfxSearch(e.target.value)}
                    placeholder="Search 47+ SFX (whoosh, boom, pop...)"
                    className="flex-1 px-3 py-2 bg-[#202020] border border-[#292929] rounded-xl text-xs text-[#F5F5F5]"
                  />
                  <label className="px-3 py-2 rounded-xl bg-[#202020] hover:bg-[#292929] border border-[#292929] text-xs text-[#F5F5F5] cursor-pointer flex items-center gap-1">
                    <Upload className="w-3.5 h-3.5" />
                    Upload
                    <input
                      type="file"
                      accept="audio/*"
                      className="hidden"
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        if (f) uploadAudio("sfx", f).catch((err) => setError(err.message));
                      }}
                    />
                  </label>
                </div>

                <div className="flex flex-wrap gap-1.5">
                  {sfxCategories.map((cat) => (
                    <button
                      key={cat}
                      type="button"
                      onClick={() => setSfxCategory(cat)}
                      className={`px-2.5 py-1 rounded-lg text-[11px] font-medium capitalize border transition ${
                        sfxCategory === cat
                          ? "bg-violet-600/20 border-violet-500 text-violet-200"
                          : "bg-[#202020] border-[#292929] text-[#999999] hover:text-[#F5F5F5]"
                      }`}
                    >
                      {cat.replace("_", " ")}
                    </button>
                  ))}
                </div>

                <div className="space-y-1.5">
                  {filteredSfx.map((s) => (
                    <div
                      key={`${s.source}-${s.filename}`}
                      draggable
                      onDragStart={(e) => {
                        e.dataTransfer.setData(
                          "application/json",
                          JSON.stringify({ type: "sfx", asset: s })
                        );
                      }}
                      className="p-2.5 rounded-xl bg-[#202020] hover:border-violet-500/40 border border-[#292929] flex items-center justify-between gap-2 cursor-grab active:cursor-grabbing"
                    >
                      <div className="flex items-center gap-2 min-w-0">
                        <GripVertical className="w-3.5 h-3.5 text-[#666] shrink-0" />
                        <div className="min-w-0">
                          <div className="text-xs font-medium text-[#F5F5F5] truncate">{s.label}</div>
                          <div className="text-[10px] text-[#999999] capitalize">{s.category}</div>
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5 shrink-0">
                        <button
                          type="button"
                          onClick={() => previewAudio(s)}
                          aria-label={
                            playingPreviewKey === `${s.source}:${s.filename}`
                              ? `Pause ${s.label}`
                              : `Play ${s.label}`
                          }
                          className={`p-1.5 rounded-lg transition ${
                            playingPreviewKey === `${s.source}:${s.filename}`
                              ? "bg-violet-600 text-white"
                              : "bg-[#171717] hover:bg-[#292929] text-[#F5F5F5]"
                          }`}
                        >
                          {playingPreviewKey === `${s.source}:${s.filename}` ? (
                            <Pause className="w-3 h-3" />
                          ) : (
                            <Play className="w-3 h-3" />
                          )}
                        </button>
                        <button
                          type="button"
                          onClick={() => addSfxAtTime(s, currentTime)}
                          className="px-2 py-1 rounded-lg bg-violet-600/20 hover:bg-violet-600 text-violet-300 hover:text-white text-[11px] font-medium flex items-center gap-1"
                        >
                          <Plus className="w-3 h-3" />
                          Add
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {activeTab === "music" && (
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs text-violet-300">
                    Drag onto Music Track or click to select
                  </span>
                  <label className="px-3 py-1.5 rounded-xl bg-[#202020] hover:bg-[#292929] border border-[#292929] text-xs text-[#F5F5F5] cursor-pointer flex items-center gap-1">
                    <Upload className="w-3.5 h-3.5" />
                    Upload
                    <input
                      type="file"
                      accept="audio/*"
                      className="hidden"
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        if (f) uploadAudio("music", f).catch((err) => setError(err.message));
                      }}
                    />
                  </label>
                </div>

                <div className="space-y-3 p-3 rounded-xl bg-[#202020] border border-[#292929]">
                  <div>
                    <div className="flex justify-between text-xs mb-1">
                      <span className="text-[#999999]">Original Voice</span>
                      <span className="text-[#F5F5F5]">{Math.round(voiceVolume * 100)}%</span>
                    </div>
                    <input
                      type="range"
                      min={0}
                      max={1.5}
                      step={0.05}
                      value={voiceVolume}
                      onChange={(e) => setVoiceVolume(Number(e.target.value))}
                      className="w-full accent-violet-500"
                    />
                  </div>
                  <div>
                    <div className="flex justify-between text-xs mb-1">
                      <span className="text-[#999999]">Background Music</span>
                      <span className="text-[#F5F5F5]">{Math.round(bgmVolume * 100)}%</span>
                    </div>
                    <input
                      type="range"
                      min={0}
                      max={1}
                      step={0.02}
                      value={bgmVolume}
                      onChange={(e) => setBgmVolume(Number(e.target.value))}
                      className="w-full accent-violet-500"
                    />
                  </div>
                </div>

                <div className="flex flex-wrap gap-1.5">
                  {sfxCategories.map((cat) => (
                    <button
                      key={cat}
                      type="button"
                      onClick={() => setSfxCategory(cat)}
                      className={`px-2.5 py-1 rounded-lg text-[11px] font-medium capitalize border transition ${
                        sfxCategory === cat
                          ? "bg-violet-600/20 border-violet-500 text-violet-200"
                          : "bg-[#202020] border-[#292929] text-[#999999] hover:text-[#F5F5F5]"
                      }`}
                    >
                      {cat.replace("_", " ")}
                    </button>
                  ))}
                </div>

                <div className="space-y-1.5">
                  <button
                    type="button"
                    onClick={() => setSelectedBgm(null)}
                    className={`w-full p-2.5 rounded-xl border text-left text-xs ${
                      !selectedBgm
                        ? "bg-violet-600/15 border-violet-500/40 text-white"
                        : "bg-[#202020] border-[#292929] text-[#999999]"
                    }`}
                  >
                    No Background Music
                  </button>
                  {(assets?.music || []).map((m) => {
                    const active =
                      selectedBgm?.filename === m.filename && selectedBgm?.source === m.source;
                    return (
                      <div
                        key={`${m.source}-${m.filename}`}
                        draggable
                        onDragStart={(e) => {
                          e.dataTransfer.setData(
                            "application/json",
                            JSON.stringify({ type: "music", asset: m })
                          );
                        }}
                        className={`p-2.5 rounded-xl border flex items-center justify-between gap-2 cursor-grab active:cursor-grabbing ${
                          active
                            ? "bg-violet-600/15 border-violet-500/40"
                            : "bg-[#202020] border-[#292929]"
                        }`}
                      >
                        <button
                          type="button"
                          onClick={() => setSelectedBgm(m)}
                          className="flex items-center gap-2 text-left min-w-0 flex-1"
                        >
                          <GripVertical className="w-3.5 h-3.5 text-[#666] shrink-0" />
                          <span className="text-xs font-medium text-[#F5F5F5] truncate">{m.label}</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => previewAudio(m)}
                          aria-label={
                            playingPreviewKey === `${m.source}:${m.filename}`
                              ? `Pause ${m.label}`
                              : `Play ${m.label}`
                          }
                          className={`p-1.5 rounded-lg transition ${
                            playingPreviewKey === `${m.source}:${m.filename}`
                              ? "bg-violet-600 text-white"
                              : "bg-[#171717] hover:bg-[#292929] text-[#F5F5F5]"
                          }`}
                        >
                          {playingPreviewKey === `${m.source}:${m.filename}` ? (
                            <Pause className="w-3 h-3" />
                          ) : (
                            <Play className="w-3 h-3" />
                          )}
                        </button>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        </div>

        {/* RIGHT LARGE PREVIEW PLAYER */}
        <div className="lg:col-span-7 bg-[#101010] border border-[#292929] rounded-2xl p-4 flex flex-col items-center justify-center gap-3 h-[540px]">
          <div className="relative h-[440px] aspect-[9/16] bg-black rounded-2xl overflow-hidden border border-[#292929] shadow-2xl">
            {(renderedId || clip) && (
              <video
                ref={videoRef}
                key={renderedId || clipId}
                src={mediaUrl(`/api/clips/${renderedId || clipId}/file`)}
                onLoadedMetadata={(e) => {
                  if (e.currentTarget.duration) setDuration(e.currentTarget.duration);
                }}
                onPlay={() => {
                  setIsPlaying(true);
                  stopPreviewAudio();
                  if (!renderedId && selectedBgm && bgmAudioRef.current) {
                    const bgmDur = Number.isFinite(bgmAudioRef.current.duration) && bgmAudioRef.current.duration > 0
                      ? bgmAudioRef.current.duration
                      : 60;
                    bgmAudioRef.current.currentTime =
                      (videoRef.current?.currentTime || 0) % bgmDur;
                    bgmAudioRef.current.play().catch(() => {});
                  }
                }}
                onPause={() => {
                  setIsPlaying(false);
                  bgmAudioRef.current?.pause();
                  stopAllSfx();
                }}
                onEnded={() => {
                  setIsPlaying(false);
                  bgmAudioRef.current?.pause();
                  stopAllSfx();
                  triggeredCuesRef.current.clear();
                }}
                onSeeked={(e) => {
                  lastTimeRef.current = e.currentTarget.currentTime;
                  triggeredCuesRef.current.clear();
                  stopAllSfx();
                  if (bgmAudioRef.current) {
                    const bgmDur = Number.isFinite(bgmAudioRef.current.duration) && bgmAudioRef.current.duration > 0
                      ? bgmAudioRef.current.duration
                      : 60;
                    bgmAudioRef.current.currentTime =
                      e.currentTarget.currentTime % bgmDur;
                  }
                }}
                onTimeUpdate={handleVideoTimeUpdate}
                onClick={togglePlayPause}
                style={{ filter: cssFilter }}
                className="w-full h-full object-contain cursor-pointer"
              />
            )}
            {!renderedId && vignette && (
              <div
                className="pointer-events-none absolute inset-0"
                style={{
                  background: "radial-gradient(circle, transparent 50%, rgba(0,0,0,0.65) 100%)",
                }}
              />
            )}
            {!renderedId &&
              visualCues
                .filter((vc) => currentTime >= vc.start_seconds && currentTime <= vc.end_seconds)
                .map((vc) => {
                  const isFull =
                    vc.kind === "fluted_steps" ||
                    vc.kind === "search_click" ||
                    vc.kind === "diagram_reveal" ||
                    vc.kind === "stat_counter";
                  return (
                    <div
                      key={vc.id}
                      className={`pointer-events-none absolute flex animate-sub-slide ${
                        isFull ? "inset-0" : "top-3 left-3"
                      }`}
                    >
                      {vc.preview_url && (
                        <img
                          src={mediaUrl(vc.preview_url)}
                          alt={vc.label}
                          className={
                            isFull
                              ? "w-full h-full object-cover"
                              : "w-36 rounded-xl border border-emerald-400/50 shadow-xl"
                          }
                        />
                      )}
                    </div>
                  );
                })}
            {!renderedId && subtitleChunkInfo.words.length > 0 && (
              <div
                key={subtitleChunkInfo.chunkIdx}
                className={`pointer-events-none absolute inset-x-3 text-center font-bold leading-tight px-2 ${subAnimClass} ${
                  subPos === "top"
                    ? "top-6"
                    : subPos === "center"
                    ? "top-1/2 -translate-y-1/2"
                    : "bottom-10"
                }`}
                style={{
                  fontSize: `${Math.max(16, Math.round(subSize * 0.38))}px`,
                  textShadow: `0 2px 6px ${subOutline}, -1px -1px 0 ${subOutline}, 1px -1px 0 ${subOutline}, -1px 1px 0 ${subOutline}, 1px 1px 0 ${subOutline}`,
                }}
              >
                {subtitleChunkInfo.words.map((w, i) => (
                  <span
                    key={i}
                    style={{
                      color:
                        subAnimation === "karaoke" && i === subtitleChunkInfo.activeWordIdx
                          ? subHighlight
                          : subColor,
                    }}
                  >
                    {w}{" "}
                  </span>
                ))}
              </div>
            )}
          </div>

          <div className="flex items-center gap-4">
            <button
              type="button"
              onClick={togglePlayPause}
              className="px-4 py-1.5 rounded-xl bg-violet-600 hover:bg-violet-500 text-white text-xs font-medium flex items-center gap-1.5"
            >
              {isPlaying ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
              {isPlaying ? "Pause" : "Play"}
            </button>
            <span className="text-xs font-mono text-[#999999]">
              {currentTime.toFixed(1)}s / {duration.toFixed(1)}s
            </span>
          </div>
        </div>
      </div>

      {/* BOTTOM CAPCUT-STYLE MULTI-TRACK TIMELINE */}
      <div className="bg-[#171717] border border-[#292929] rounded-2xl p-4 space-y-3">
        <div className="flex items-center justify-between text-xs text-[#999999]">
          <span className="font-semibold text-[#F5F5F5]">Multi-Track Timeline</span>
          {selectedCue ? (
            <div className="flex items-center gap-3 bg-[#202020] px-3 py-1 rounded-lg border border-[#292929]">
              <span className="text-violet-300">
                Selected SFX: {selectedCue.label} ({selectedCue.time_seconds}s)
              </span>
              <input
                type="range"
                min={0.1}
                max={1.5}
                step={0.05}
                value={selectedCue.volume}
                onChange={(e) => {
                  const v = Number(e.target.value);
                  setSfxCues((prev) =>
                    prev.map((c) => (c.id === selectedCue.id ? { ...c, volume: v } : c))
                  );
                }}
                className="w-20 accent-violet-500"
              />
              <button
                type="button"
                onClick={() => {
                  setSfxCues((prev) => prev.filter((c) => c.id !== selectedCue.id));
                  setSelectedCueId(null);
                }}
                className="text-red-400 hover:text-red-300"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
          ) : (
            <span>Click timeline to scrub · Drag SFX/Music from left panel</span>
          )}
        </div>

        {/* Scrubber Ruler */}
        <div
          onClick={(e) => {
            const rect = e.currentTarget.getBoundingClientRect();
            const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
            seekTo(ratio * duration);
          }}
          className="relative h-6 bg-[#101010] rounded-lg border border-[#292929] cursor-pointer flex items-center px-2 text-[10px] text-[#666] justify-between"
        >
          <span>0s</span>
          <span>{(duration * 0.25).toFixed(1)}s</span>
          <span>{(duration * 0.5).toFixed(1)}s</span>
          <span>{(duration * 0.75).toFixed(1)}s</span>
          <span>{duration.toFixed(1)}s</span>
          <div
            className="absolute top-0 bottom-0 w-0.5 bg-violet-400 pointer-events-none"
            style={{ left: `${Math.min(100, (currentTime / Math.max(1, duration)) * 100)}%` }}
          />
        </div>

        {/* Track 1: Video + Subtitles */}
        <div className="flex items-center gap-3">
          <div className="w-24 text-xs text-[#999999] flex items-center gap-1.5 shrink-0">
            <Film className="w-3.5 h-3.5 text-violet-400" />
            Video
          </div>
          <div className="flex-1 h-9 rounded-xl bg-violet-600/20 border border-violet-500/30 px-3 flex items-center justify-between text-xs text-violet-200">
            <span className="truncate">{clip?.title || "Clip"}</span>
            <span className="text-[11px] opacity-80">
              {subEnabled ? `Subtitles: ${subAnimation}` : "Subtitles off"}
            </span>
          </div>
        </div>

        {/* Track 1.5: Motion Graphics FX Track */}
        <div className="flex items-center gap-3">
          <div className="w-24 text-xs text-[#999999] flex items-center gap-1.5 shrink-0">
            <Sparkles className="w-3.5 h-3.5 text-emerald-400" />
            Motion FX
          </div>
          <div className="flex-1 h-10 rounded-xl bg-[#101010] border border-dashed border-[#333] relative overflow-hidden flex items-center">
            {visualCues.length === 0 && (
              <span className="text-[11px] text-[#555] mx-auto pointer-events-none">
                Click Auto-Enhance to generate style motion graphics
              </span>
            )}
            {visualCues.map((vc) => {
              const leftPct = Math.min(88, (vc.start_seconds / Math.max(1, duration)) * 100);
              const widthPct = Math.max(
                10,
                Math.min(100 - leftPct, ((vc.end_seconds - vc.start_seconds) / Math.max(1, duration)) * 100)
              );
              return (
                <div
                  key={vc.id}
                  onClick={() => seekTo(vc.start_seconds)}
                  style={{ left: `${leftPct}%`, width: `${widthPct}%` }}
                  className="absolute top-1 bottom-1 px-2 rounded-lg text-[11px] font-medium flex items-center justify-between gap-1 cursor-pointer bg-emerald-500/20 text-emerald-200 border border-emerald-500/40 hover:bg-emerald-500/35 transition"
                >
                  <span className="truncate">{vc.label}</span>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      setVisualCues((prev) => prev.filter((item) => item.id !== vc.id));
                    }}
                    aria-label={`Remove ${vc.label}`}
                    className="text-emerald-300/70 hover:text-red-300 shrink-0"
                  >
                    <Trash2 className="w-3 h-3" />
                  </button>
                </div>
              );
            })}
          </div>
        </div>

        {/* Track 2: SFX Drop & Drag Track */}
        <div className="flex items-center gap-3">
          <div className="w-24 text-xs text-[#999999] flex items-center gap-1.5 shrink-0">
            <Volume2 className="w-3.5 h-3.5 text-amber-400" />
            SFX Track
          </div>
          <div
            ref={sfxTrackRef}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => handleTrackDrop(e, "sfx")}
            className="flex-1 h-10 rounded-xl bg-[#101010] border border-dashed border-[#333] relative overflow-hidden flex items-center"
          >
            {sfxCues.length === 0 && (
              <span className="text-[11px] text-[#555] mx-auto pointer-events-none">
                Drop SFX here at any timestamp
              </span>
            )}
            {sfxCues.map((cue) => (
              <div
                key={cue.id}
                draggable
                onDragStart={(e) => {
                  setDraggingCueId(cue.id);
                  e.dataTransfer.setData(
                    "application/json",
                    JSON.stringify({ type: "move_cue", cueId: cue.id })
                  );
                }}
                onClick={() => {
                  setSelectedCueId(cue.id);
                  seekTo(cue.time_seconds);
                }}
                style={{
                  left: `${Math.min(88, (cue.time_seconds / Math.max(1, duration)) * 100)}%`,
                }}
                className={`absolute top-1 bottom-1 px-2 rounded-lg text-[11px] font-medium flex items-center gap-1 cursor-grab active:cursor-grabbing border transition ${
                  selectedCueId === cue.id || draggingCueId === cue.id
                    ? "bg-amber-500 text-black border-amber-300 z-10"
                    : "bg-amber-500/25 text-amber-200 border-amber-500/40 hover:bg-amber-500/40"
                }`}
              >
                <span className="truncate max-w-[90px]">{cue.label}</span>
                <span className="opacity-75">{cue.time_seconds}s</span>
              </div>
            ))}
          </div>
        </div>

        {/* Track 3: Background Music Drop Track */}
        <div className="flex items-center gap-3">
          <div className="w-24 text-xs text-[#999999] flex items-center gap-1.5 shrink-0">
            <Music className="w-3.5 h-3.5 text-emerald-400" />
            Music
          </div>
          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => handleTrackDrop(e, "music")}
            className={`flex-1 h-9 rounded-xl border px-3 flex items-center justify-between text-xs transition ${
              selectedBgm
                ? "bg-emerald-500/15 border-emerald-500/35 text-emerald-200"
                : "bg-[#101010] border-dashed border-[#333] text-[#555]"
            }`}
          >
            <span className="truncate">
              {selectedBgm
                ? `${selectedBgm.label} (Vol: ${Math.round(bgmVolume * 100)}%)`
                : "Drop Background Music here"}
            </span>
            {selectedBgm && (
              <button
                type="button"
                onClick={() => setSelectedBgm(null)}
                className="text-red-400 hover:text-red-300 text-[11px]"
              >
                Remove
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
