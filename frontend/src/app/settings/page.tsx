"use client";

import Link from "next/link";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, KeyRound, Trash2 } from "lucide-react";
import { apiFetch, IntegrationStatus } from "@/lib/api";
import { Badge, Button, Card, Input } from "@/components/ui";

interface UserMe {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  is_verified: boolean;
  created_at: string;
}

export default function SettingsPage() {
  const qc = useQueryClient();
  const [keyDrafts, setKeyDrafts] = useState<Record<string, string>>({});
  const [notice, setNotice] = useState<string | null>(null);

  const { data: user } = useQuery({
    queryKey: ["me"],
    queryFn: () => apiFetch<UserMe>("/auth/me"),
  });

  const { data: integrations = [] } = useQuery({
    queryKey: ["integrations"],
    queryFn: () => apiFetch<IntegrationStatus[]>("/integrations"),
  });

  const saveKeyMutation = useMutation({
    mutationFn: ({ provider, api_key }: { provider: string; api_key: string }) =>
      apiFetch<IntegrationStatus>(`/integrations/${provider}`, {
        method: "PUT",
        body: JSON.stringify({ api_key, is_enabled: true }),
      }),
    onSuccess: (res) => {
      setKeyDrafts((prev) => ({ ...prev, [res.provider]: "" }));
      setNotice(`Saved encrypted API key for ${res.label}.`);
      qc.invalidateQueries({ queryKey: ["integrations"] });
    },
  });

  const removeKeyMutation = useMutation({
    mutationFn: (provider: string) =>
      apiFetch(`/integrations/${provider}`, { method: "DELETE" }),
    onSuccess: () => {
      setNotice("Removed saved user key.");
      qc.invalidateQueries({ queryKey: ["integrations"] });
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Account, Security &amp; API Keys Vault</h1>
        <p className="text-sm text-slate-400">
          Manage your account verification and configure Greenhouse, Lever, Ashby, Firecrawl,
          LLM, Brevo, and Browserless/Playwright API keys.
        </p>
      </div>

      {notice && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2 text-xs text-emerald-300">
          {notice}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="space-y-3">
          <h2 className="text-sm font-semibold text-white">Signed-In Account</h2>
          {user ? (
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-slate-400">Name</span>
                <span className="text-white">{user.full_name || "—"}</span>
              </div>
              <div className="flex flex-wrap justify-between gap-2">
                <span className="text-slate-400">Email</span>
                <span className="text-white break-all">{user.email}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Role</span>
                <Badge>{user.role}</Badge>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-slate-400">Email Verification</span>
                {user.is_verified ? (
                  <Badge className="border-emerald-500/30 bg-emerald-500/10 text-emerald-300">
                    Verified
                  </Badge>
                ) : (
                  <Link
                    href={`/login?action=verify&email=${encodeURIComponent(user.email)}`}
                    className="text-xs font-medium text-amber-300 hover:underline"
                  >
                    Unverified · Verify via Brevo →
                  </Link>
                )}
              </div>
            </div>
          ) : (
            <div className="text-xs text-slate-400">Loading account info...</div>
          )}
        </Card>

        <Card className="space-y-2 text-xs text-slate-300">
          <h2 className="text-sm font-semibold text-white">Security &amp; Encryption</h2>
          <p>• User-supplied API keys are encrypted server-side with HMAC-SHA256 CTR before storage.</p>
          <p>• Only masked hints (first/last 4 chars) are returned to the browser.</p>
          <p>• All protected API routes verify JWT bearer authentication &amp; SSRF URL validation.</p>
          <p>• Job descriptions are sanitized and isolated inside untrusted data delimiters.</p>
        </Card>
      </div>

      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-white">
            <KeyRound className="h-4 w-4 text-sky-400" />
            ATS Boards, Scrapers, AI &amp; Auto-Apply Integrations
          </h2>
          <span className="text-xs text-slate-400">
            Keys saved here override or supplement `.env` server keys
          </span>
        </div>

        <div className="grid gap-3 md:grid-cols-2">
          {integrations.map((item) => (
            <div
              key={item.provider}
              className="rounded-xl border border-slate-800 bg-[#0b0f17] p-3.5 space-y-2.5 min-w-0"
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-semibold text-white">{item.label}</span>
                    <Badge>{item.category}</Badge>
                  </div>
                  <p className="mt-0.5 text-[11px] text-slate-400">{item.docs_hint}</p>
                </div>
                {item.is_configured ? (
                  <Badge className="border-emerald-500/30 bg-emerald-500/10 text-emerald-300 shrink-0">
                    <CheckCircle2 className="mr-1 h-3 w-3" />
                    {item.source === "user" ? `Saved (${item.key_hint})` : `Env (${item.key_hint})`}
                  </Badge>
                ) : (
                  <Badge className="border-slate-700 text-slate-400 shrink-0">Not set</Badge>
                )}
              </div>

              <div className="flex flex-col sm:flex-row gap-2">
                <Input
                  type="password"
                  value={keyDrafts[item.provider] || ""}
                  onChange={(e) =>
                    setKeyDrafts((prev) => ({ ...prev, [item.provider]: e.target.value }))
                  }
                  placeholder={`Enter ${item.label} API key / token`}
                  className="h-9 sm:h-8 text-xs"
                />
                <div className="flex gap-2 shrink-0">
                  <Button
                    className="h-9 sm:h-8 flex-1 sm:flex-initial text-xs shrink-0"
                    disabled={!keyDrafts[item.provider]?.trim() || saveKeyMutation.isPending}
                    onClick={() =>
                      saveKeyMutation.mutate({
                        provider: item.provider,
                        api_key: keyDrafts[item.provider].trim(),
                      })
                    }
                  >
                    Save
                  </Button>
                  {item.source === "user" && (
                    <Button
                      variant="secondary"
                      className="h-9 sm:h-8 px-2.5 text-xs text-rose-300"
                      onClick={() => removeKeyMutation.mutate(item.provider)}
                      title="Remove user key"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
