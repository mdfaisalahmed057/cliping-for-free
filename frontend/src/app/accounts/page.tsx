"use client";

import React, { useEffect, useState } from "react";
import { AlertCircle, ExternalLink, Plus, Trash2 } from "lucide-react";
import { API_BASE, apiFetch, getToken } from "@/lib/api";
import { PlatformBadge } from "@/components/BrandIcons";

interface ProviderStatus {
  platform: string;
  display_name: string;
  configured: boolean;
  setup_hint: string | null;
}

interface SocialAccount {
  id: string;
  platform: string;
  external_account_id: string;
  display_name: string;
  username: string | null;
  avatar_url: string | null;
  needs_reauth: boolean;
  created_at: string;
}

export default function ConnectedAccountsPage() {
  const [providers, setProviders] = useState<ProviderStatus[]>([]);
  const [accounts, setAccounts] = useState<SocialAccount[]>([]);
  const [error, setError] = useState("");

  const load = async () => {
    try {
      const [pRes, aRes] = await Promise.all([
        apiFetch<{ providers: ProviderStatus[] }>("/api/social/providers"),
        apiFetch<{ accounts: SocialAccount[] }>("/api/social/accounts"),
      ]);
      setProviders(pRes.providers);
      setAccounts(aRes.accounts);
    } catch (e: any) {
      setError(e.message);
    }
  };

  useEffect(() => {
    load();
    const onMsg = (ev: MessageEvent) => {
      if (ev.data?.type === "social-connected") {
        load();
      }
    };
    window.addEventListener("message", onMsg);
    return () => window.removeEventListener("message", onMsg);
  }, []);

  const connect = (platform: string) => {
    const token = getToken();
    if (!token) return;
    window.open(
      `${API_BASE}/api/social/connect/${platform}?token=${encodeURIComponent(token)}`,
      `${platform}-oauth`,
      "width=560,height=720"
    );
  };

  const disconnect = async (id: string) => {
    if (!confirm("Disconnect this account?")) return;
    await apiFetch(`/api/social/accounts/${id}`, { method: "DELETE" });
    setAccounts((prev) => prev.filter((a) => a.id !== id));
  };

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[#F5F5F5]">
          Connected Accounts
        </h1>
        <p className="text-sm text-[#999999] mt-1">
          Connect multiple Google / YouTube channels, Instagram Business/Creator accounts, and X accounts.
        </p>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-red-500/10 border border-red-500/20 text-sm text-red-400">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {providers.map((p) => (
          <div
            key={p.platform}
            className="bg-[#171717] border border-[#292929] rounded-2xl p-5 flex flex-col justify-between gap-4"
          >
            <div>
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <PlatformBadge platform={p.platform} />
                  <h2 className="text-base font-semibold text-[#F5F5F5]">
                    {p.display_name}
                  </h2>
                </div>
                <span
                  className={`px-2 py-0.5 rounded-full text-[11px] font-medium border ${
                    p.configured
                      ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/25"
                      : "bg-zinc-500/15 text-zinc-400 border-zinc-500/25"
                  }`}
                >
                  {p.configured ? "Ready" : "Not configured"}
                </span>
              </div>
              {p.setup_hint && (
                <p className="text-xs text-[#999999] mt-2">{p.setup_hint}</p>
              )}
            </div>
            <button
              type="button"
              disabled={!p.configured}
              onClick={() => connect(p.platform)}
              className="w-full py-2.5 rounded-xl bg-violet-600 hover:bg-violet-500 text-white text-xs font-medium flex items-center justify-center gap-1.5 transition disabled:opacity-40"
            >
              <Plus className="w-4 h-4" />
              Connect {p.display_name} Account
            </button>
          </div>
        ))}
      </div>

      <section className="bg-[#171717] border border-[#292929] rounded-2xl p-6 space-y-4">
        <h2 className="text-base font-semibold text-[#F5F5F5]">
          Active Destinations ({accounts.length})
        </h2>
        {accounts.length === 0 ? (
          <p className="text-sm text-[#999999]">
            No social accounts connected yet. Click a platform above to authorize an account or channel.
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {accounts.map((acc) => (
              <div
                key={acc.id}
                className="p-4 rounded-xl bg-[#202020] border border-[#292929] flex items-center justify-between gap-3"
              >
                <div className="flex items-center gap-3 min-w-0">
                  {acc.avatar_url ? (
                    <img
                      src={acc.avatar_url}
                      alt={acc.display_name}
                      className="w-10 h-10 rounded-full object-cover border border-[#292929]"
                    />
                  ) : (
                    <div className="w-10 h-10 rounded-full bg-[#171717] border border-[#292929] flex items-center justify-center text-xs font-semibold uppercase text-violet-400">
                      {acc.platform.slice(0, 2)}
                    </div>
                  )}
                  <div className="min-w-0">
                    <div className="text-sm font-medium text-[#F5F5F5] truncate">
                      {acc.display_name}
                    </div>
                    <div className="text-xs text-[#999999] capitalize truncate">
                      {acc.platform} {acc.username ? `· ${acc.username}` : ""} · ID:{" "}
                      {acc.external_account_id}
                    </div>
                    {acc.needs_reauth && (
                      <div className="flex items-center gap-1 text-[11px] text-amber-400 mt-1">
                        <AlertCircle className="w-3 h-3" />
                        Token expired — reconnect to refresh
                      </div>
                    )}
                  </div>
                </div>
                <div className="flex items-center gap-1.5 shrink-0">
                  {acc.needs_reauth && (
                    <button
                      type="button"
                      onClick={() => connect(acc.platform)}
                      title="Reconnect"
                      className="p-2 rounded-lg bg-[#171717] hover:bg-[#292929] text-amber-400"
                    >
                      <ExternalLink className="w-4 h-4" />
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => disconnect(acc.id)}
                    title="Disconnect"
                    className="p-2 rounded-lg bg-[#171717] hover:bg-red-500/20 text-[#999999] hover:text-red-400 transition"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

