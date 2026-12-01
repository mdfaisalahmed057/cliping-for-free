export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

const TOKEN_KEY = "clipping_jwt_token";
const USER_KEY = "clipping_user";

export interface UserInfo {
  id: string;
  email: string;
  name: string;
  created_at: string;
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function setSession(token: string, user: UserInfo) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export function getStoredUser(): UserInfo | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

export function mediaUrl(path: string): string {
  const token = getToken();
  const sep = path.includes("?") ? "&" : "?";
  return `${API_BASE}${path}${token ? `${sep}token=${encodeURIComponent(token)}` : ""}`;
}

export async function apiFetch<T = any>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const headers = new Headers(options.headers || {});
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (
    options.body &&
    !(options.body instanceof FormData) &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 401 && typeof window !== "undefined") {
    clearSession();
    window.dispatchEvent(new Event("clipping-auth-changed"));
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || data.message || `Request failed (${res.status})`);
  }
  return data as T;
}

export async function uploadFileInChunks(
  file: File,
  onProgress?: (pct: number) => void
): Promise<{ file_path: string; filename: string; file_size_bytes: number }> {
  const CHUNK_SIZE = 10 * 1024 * 1024; // 10 MB chunks for multi-GB videos
  if (file.size <= CHUNK_SIZE) {
    const form = new FormData();
    form.append("file", file);
    onProgress?.(50);
    const res = await apiFetch<{
      file_path: string;
      filename: string;
      file_size_bytes: number;
    }>("/api/uploads/direct", { method: "POST", body: form });
    onProgress?.(100);
    return res;
  }

  const totalChunks = Math.ceil(file.size / CHUNK_SIZE);
  const init = await apiFetch<{ upload_id: string }>("/api/uploads/init", {
    method: "POST",
    body: JSON.stringify({
      filename: file.name,
      total_size: file.size,
      total_chunks: totalChunks,
    }),
  });

  for (let idx = 0; idx < totalChunks; idx++) {
    const start = idx * CHUNK_SIZE;
    const end = Math.min(start + CHUNK_SIZE, file.size);
    const slice = file.slice(start, end);
    const form = new FormData();
    form.append("upload_id", init.upload_id);
    form.append("chunk_index", String(idx));
    form.append("chunk", slice, `part_${idx}`);
    await apiFetch("/api/uploads/chunk", { method: "POST", body: form });
    onProgress?.(Math.round(((idx + 1) / totalChunks) * 95));
  }

  const completed = await apiFetch<{
    file_path: string;
    filename: string;
    file_size_bytes: number;
  }>("/api/uploads/complete", {
    method: "POST",
    body: JSON.stringify({ upload_id: init.upload_id }),
  });
  onProgress?.(100);
  return completed;
}

