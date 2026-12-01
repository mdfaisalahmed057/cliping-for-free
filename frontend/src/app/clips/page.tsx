"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { CheckSquare, Download, Edit3, Send, Sliders, Sparkles, Square, Trash2, X } from "lucide-react";
import { apiFetch, mediaUrl } from "@/lib/api";

interface ClipItem {
  id: string;
  project_id: string;
  title: string;
  description: string;
  hashtags: string[];
  filename: string;
  duration_seconds: number;
  aspect_ratio: string;
  virality_score: number;
  has_thumbnail: boolean;
  created_at: string;
}

export default function ClipLibraryPage() {
  const [clips, setClips] = useState<ClipItem[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState<ClipItem | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editDesc, setEditDesc] = useState("");
  const [editTags, setEditTags] = useState("");
  const [saving, setSaving] = useState(false);

  const loadClips = async () => {
    setLoading(true);
    try {
      const res = await apiFetch<{ clips: ClipItem[] }>("/api/clips");
      setClips(res.clips);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadClips();
  }, []);

  const openEdit = (clip: ClipItem) => {
    setEditing(clip);
    setEditTitle(clip.title);
    setEditDesc(clip.description);
    setEditTags((clip.hashtags || []).join(", "));
  };

  const saveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    setSaving(true);
    try {
      const updated = await apiFetch<ClipItem>(`/api/clips/${editing.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          title: editTitle,
          description: editDesc,
          hashtags: editTags
            .split(",")
            .map((t) => t.trim())
            .filter(Boolean),
        }),
      });
      setClips((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
      setEditing(null);
    } finally {
      setSaving(false);
    }
  };

  const regenerateAi = async () => {
    if (!editing) return;
    setSaving(true);
    try {
      const updated = await apiFetch<ClipItem>(
        `/api/clips/${editing.id}/regenerate-metadata`,
        { method: "POST" }
      );
      setEditTitle(updated.title);
      setEditDesc(updated.description);
      setEditTags((updated.hashtags || []).join(", "));
      setClips((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
    } finally {
      setSaving(false);
    }
  };

  const deleteClip = async (id: string) => {
    if (!confirm("Delete this clip permanently?")) return;
    await apiFetch(`/api/clips/${id}`, { method: "DELETE" });
    setClips((prev) => prev.filter((c) => c.id !== id));
    setSelectedIds((prev) => prev.filter((x) => x !== id));
  };

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const toggleSelectAll = () => {
    if (selectedIds.length === clips.length) setSelectedIds([]);
    else setSelectedIds(clips.map((c) => c.id));
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[#F5F5F5]">
            Clip Library
          </h1>
          <p className="text-sm text-[#999999] mt-1">
            Preview, edit filters/SFX/subtitles in the Editor, or select multiple clips to batch-publish.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {clips.length > 0 && (
            <button
              type="button"
              onClick={toggleSelectAll}
              className="px-3.5 py-2 rounded-xl bg-[#171717] hover:bg-[#202020] border border-[#292929] text-xs font-medium text-[#F5F5F5] flex items-center gap-1.5"
            >
              {selectedIds.length === clips.length ? (
                <CheckSquare className="w-3.5 h-3.5 text-violet-400" />
              ) : (
                <Square className="w-3.5 h-3.5 text-[#999999]" />
              )}
              {selectedIds.length === clips.length ? "Deselect All" : "Select All"}
            </button>
          )}
          {selectedIds.length > 0 && (
            <Link
              href={`/publish?clipIds=${encodeURIComponent(selectedIds.join(","))}`}
              className="px-4 py-2 rounded-xl bg-violet-600 hover:bg-violet-500 text-xs font-medium text-white flex items-center gap-1.5 transition"
            >
              <Send className="w-3.5 h-3.5" />
              Publish Selected ({selectedIds.length})
            </Link>
          )}
          <Link
            href="/create"
            className="px-4 py-2 rounded-xl bg-[#171717] hover:bg-[#202020] border border-[#292929] text-xs font-medium text-[#F5F5F5] transition"
          >
            + Generate More
          </Link>
        </div>
      </div>

      {loading ? (
        <div className="py-16 text-center text-sm text-[#999999]">Loading clips...</div>
      ) : clips.length === 0 ? (
        <div className="bg-[#171717] border border-[#292929] rounded-2xl p-12 text-center">
          <p className="text-sm text-[#999999] mb-4">No generated clips yet.</p>
          <Link
            href="/create"
            className="inline-block px-4 py-2 rounded-xl bg-violet-600 hover:bg-violet-500 text-sm font-medium text-white"
          >
            Create Your First Clip
          </Link>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {clips.map((clip) => {
            const isSelected = selectedIds.includes(clip.id);
            return (
            <div
              key={clip.id}
              className={`bg-[#171717] border rounded-2xl overflow-hidden flex flex-col transition relative ${
                isSelected ? "border-violet-500 ring-1 ring-violet-500/40" : "border-[#292929] hover:border-[#3a3a3a]"
              }`}
            >
              <button
                type="button"
                onClick={() => toggleSelect(clip.id)}
                title="Select for batch publishing"
                className="absolute top-3 left-3 z-10 p-1.5 rounded-lg bg-black/70 backdrop-blur border border-white/15 text-white hover:bg-violet-600 transition"
              >
                {isSelected ? (
                  <CheckSquare className="w-4 h-4 text-violet-300" />
                ) : (
                  <Square className="w-4 h-4 text-zinc-300" />
                )}
              </button>
              <video
                src={mediaUrl(`/api/clips/${clip.id}/file`)}
                controls
                preload="metadata"
                className="w-full aspect-[9/16] max-h-80 bg-black object-contain"
              />
              <div className="p-4 flex-1 flex flex-col justify-between gap-4">
                <div>
                  <h3 className="text-sm font-semibold text-[#F5F5F5] line-clamp-2">
                    {clip.title}
                  </h3>
                  <div className="text-xs text-[#999999] mt-1 flex items-center gap-2">
                    <span>{clip.duration_seconds}s</span>
                    <span>·</span>
                    <span>{new Date(clip.created_at).toLocaleDateString()}</span>
                    {clip.virality_score > 0 && (
                      <>
                        <span>·</span>
                        <span className="text-violet-400">Score {clip.virality_score}</span>
                      </>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-1.5">
                  <Link
                    href={`/editor/${clip.id}`}
                    className="flex-1 py-2 rounded-xl bg-[#202020] hover:bg-[#292929] border border-[#292929] text-[#F5F5F5] text-xs font-medium flex items-center justify-center gap-1.5 transition"
                  >
                    <Sliders className="w-3.5 h-3.5 text-violet-400" />
                    Edit
                  </Link>
                  <Link
                    href={`/publish?clipId=${clip.id}`}
                    className="flex-1 py-2 rounded-xl bg-violet-600 hover:bg-violet-500 text-white text-xs font-medium flex items-center justify-center gap-1.5 transition"
                  >
                    <Send className="w-3.5 h-3.5" />
                    Publish
                  </Link>
                  <button
                    type="button"
                    onClick={() => openEdit(clip)}
                    title="Edit metadata"
                    className="p-2 rounded-xl bg-[#202020] hover:bg-[#292929] text-[#F5F5F5] transition"
                  >
                    <Edit3 className="w-4 h-4" />
                  </button>
                  <a
                    href={mediaUrl(`/api/clips/${clip.id}/file?download=true`)}
                    title="Download MP4"
                    className="p-2 rounded-xl bg-[#202020] hover:bg-[#292929] text-[#F5F5F5] transition"
                  >
                    <Download className="w-4 h-4" />
                  </a>
                  <button
                    type="button"
                    onClick={() => deleteClip(clip.id)}
                    title="Delete clip"
                    className="p-2 rounded-xl bg-[#202020] hover:bg-red-500/20 text-[#999999] hover:text-red-400 transition"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            </div>
            );
          })}
        </div>
      )}

      {editing && (
        <div className="fixed inset-0 z-50 bg-black/75 flex items-center justify-center p-4">
          <form
            onSubmit={saveEdit}
            className="w-full max-w-lg bg-[#171717] border border-[#292929] rounded-2xl p-6 space-y-4"
          >
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-[#F5F5F5]">Edit Clip Metadata</h2>
              <button
                type="button"
                onClick={() => setEditing(null)}
                className="text-[#999999] hover:text-[#F5F5F5]"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <div>
              <label className="block text-xs text-[#999999] mb-1">Title</label>
              <input
                type="text"
                required
                value={editTitle}
                onChange={(e) => setEditTitle(e.target.value)}
                className="w-full px-3 py-2 bg-[#202020] border border-[#292929] rounded-xl text-sm text-[#F5F5F5]"
              />
            </div>
            <div>
              <label className="block text-xs text-[#999999] mb-1">Description</label>
              <textarea
                rows={4}
                value={editDesc}
                onChange={(e) => setEditDesc(e.target.value)}
                className="w-full px-3 py-2 bg-[#202020] border border-[#292929] rounded-xl text-sm text-[#F5F5F5]"
              />
            </div>
            <div>
              <label className="block text-xs text-[#999999] mb-1">
                Hashtags / Tags (comma separated)
              </label>
              <input
                type="text"
                value={editTags}
                onChange={(e) => setEditTags(e.target.value)}
                className="w-full px-3 py-2 bg-[#202020] border border-[#292929] rounded-xl text-sm text-[#F5F5F5]"
              />
            </div>
            <div className="flex items-center justify-between pt-2">
              <button
                type="button"
                onClick={regenerateAi}
                disabled={saving}
                className="px-3.5 py-2 rounded-xl bg-[#202020] hover:bg-[#292929] text-xs font-medium text-violet-300 flex items-center gap-1.5"
              >
                <Sparkles className="w-3.5 h-3.5" />
                Regenerate with AI
              </button>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setEditing(null)}
                  className="px-4 py-2 rounded-xl bg-[#202020] text-xs text-[#999999]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="px-4 py-2 rounded-xl bg-violet-600 hover:bg-violet-500 text-xs font-medium text-white"
                >
                  {saving ? "Saving..." : "Save Changes"}
                </button>
              </div>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}

