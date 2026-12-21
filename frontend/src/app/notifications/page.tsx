"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { Badge, Button, Card, Input } from "@/components/ui";
import { formatRelativeTime } from "@/lib/utils";

interface NotifPref {
  whatsapp_enabled: boolean;
  whatsapp_number: string | null;
  email_enabled: boolean;
  notification_email: string | null;
  min_match_score: number;
  max_alerts_per_day: number;
  quiet_hours_start: number | null;
  quiet_hours_end: number | null;
  email_fallback_on_whatsapp_failure: boolean;
}

interface NotifLog {
  id: string;
  job_title: string;
  company: string;
  channel: string;
  status: string;
  provider_message_id: string | null;
  error_message: string | null;
  created_at: string;
}

export default function NotificationsPage() {
  const qc = useQueryClient();
  const { data: pref } = useQuery({
    queryKey: ["notif-pref"],
    queryFn: () => apiFetch<NotifPref>("/notifications/preferences"),
  });
  const { data: logs = [] } = useQuery({
    queryKey: ["notif-logs"],
    queryFn: () => apiFetch<NotifLog[]>("/notifications"),
  });

  const [waEnabled, setWaEnabled] = useState(false);
  const [waNumber, setWaNumber] = useState("");
  const [emailEnabled, setEmailEnabled] = useState(true);
  const [emailAddr, setEmailAddr] = useState("");
  const [minScore, setMinScore] = useState("75");
  const [maxDaily, setMaxDaily] = useState("15");
  const [quietStart, setQuietStart] = useState("");
  const [quietEnd, setQuietEnd] = useState("");
  const [fallback, setFallback] = useState(true);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  useEffect(() => {
    if (pref) {
      setWaEnabled(pref.whatsapp_enabled);
      setWaNumber(pref.whatsapp_number || "");
      setEmailEnabled(pref.email_enabled);
      setEmailAddr(pref.notification_email || "");
      setMinScore(String(pref.min_match_score));
      setMaxDaily(String(pref.max_alerts_per_day));
      setQuietStart(pref.quiet_hours_start !== null ? String(pref.quiet_hours_start) : "");
      setQuietEnd(pref.quiet_hours_end !== null ? String(pref.quiet_hours_end) : "");
      setFallback(pref.email_fallback_on_whatsapp_failure);
    }
  }, [pref]);

  const mutation = useMutation({
    mutationFn: () =>
      apiFetch("/notifications/preferences", {
        method: "PUT",
        body: JSON.stringify({
          whatsapp_enabled: waEnabled,
          whatsapp_number: waNumber || null,
          email_enabled: emailEnabled,
          notification_email: emailAddr || null,
          min_match_score: Number(minScore) || 75,
          max_alerts_per_day: Number(maxDaily) || 15,
          quiet_hours_start: quietStart === "" ? null : Number(quietStart),
          quiet_hours_end: quietEnd === "" ? null : Number(quietEnd),
          email_fallback_on_whatsapp_failure: fallback,
        }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["notif-pref"] });
      setSavedMsg("Notification preferences saved.");
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Notifications</h1>
        <p className="text-sm text-slate-400">
          Configure instant WhatsApp and Email alerts, thresholds, quiet hours, and fallback rules.
        </p>
      </div>

      {savedMsg && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2 text-xs text-emerald-300">
          {savedMsg}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="space-y-4">
          <h2 className="text-sm font-semibold text-white">Alert Channels & Thresholds</h2>
          <label className="flex items-center gap-2 text-sm text-slate-200">
            <input
              type="checkbox"
              checked={waEnabled}
              onChange={(e) => setWaEnabled(e.target.checked)}
            />
            Enable WhatsApp Alerts (Meta Cloud API / Brevo)
          </label>
          <Input
            placeholder="+9198XXXXXXXX"
            value={waNumber}
            onChange={(e) => setWaNumber(e.target.value)}
          />

          <label className="flex items-center gap-2 text-sm text-slate-200">
            <input
              type="checkbox"
              checked={emailEnabled}
              onChange={(e) => setEmailEnabled(e.target.checked)}
            />
            Enable Email Alerts (Brevo Transactional Email)
          </label>
          <Input
            type="email"
            placeholder="alerts@example.com"
            value={emailAddr}
            onChange={(e) => setEmailAddr(e.target.value)}
          />

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs text-slate-400">Min Match Score</label>
              <Input type="number" value={minScore} onChange={(e) => setMinScore(e.target.value)} />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Max Alerts / Day</label>
              <Input type="number" value={maxDaily} onChange={(e) => setMaxDaily(e.target.value)} />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs text-slate-400">Quiet Hours Start (0-23)</label>
              <Input type="number" value={quietStart} onChange={(e) => setQuietStart(e.target.value)} />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Quiet Hours End (0-23)</label>
              <Input type="number" value={quietEnd} onChange={(e) => setQuietEnd(e.target.value)} />
            </div>
          </div>

          <label className="flex items-center gap-2 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={fallback}
              onChange={(e) => setFallback(e.target.checked)}
            />
            Send email fallback if WhatsApp delivery fails
          </label>

          <Button onClick={() => mutation.mutate()} disabled={mutation.isPending}>
            Save Notification Settings
          </Button>
        </Card>

        <Card className="space-y-3">
          <h2 className="text-sm font-semibold text-white">Delivery Log</h2>
          {logs.length === 0 ? (
            <p className="text-xs text-slate-400">No notifications sent yet.</p>
          ) : (
            <div className="space-y-2">
              {logs.map((log) => (
                <div
                  key={log.id}
                  className="rounded-lg border border-slate-800 bg-[#0b0f17] p-3 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-medium text-white">
                      {log.job_title} · {log.company}
                    </span>
                    <Badge
                      className={
                        log.status === "sent"
                          ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                          : "border-rose-500/30 bg-rose-500/10 text-rose-300"
                      }
                    >
                      {log.channel}: {log.status}
                    </Badge>
                  </div>
                  <div className="mt-1 text-slate-400">
                    {formatRelativeTime(log.created_at)}
                    {log.error_message ? ` · ${log.error_message}` : ""}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
