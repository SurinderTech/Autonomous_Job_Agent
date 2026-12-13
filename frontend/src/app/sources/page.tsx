"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Play, Plus, Power } from "lucide-react";
import { apiFetch, JobSourceItem } from "@/lib/api";
import { Badge, Button, Card, Input } from "@/components/ui";
import { formatRelativeTime } from "@/lib/utils";

export default function SourcesPage() {
  const qc = useQueryClient();
  const [selectedSourceId, setSelectedSourceId] = useState<string>("");
  const [companyName, setCompanyName] = useState("");
  const [identifier, setIdentifier] = useState("");
  const [crawlNotice, setCrawlNotice] = useState<string | null>(null);

  const { data: sources = [], isLoading } = useQuery({
    queryKey: ["sources"],
    queryFn: () => apiFetch<JobSourceItem[]>("/sources"),
  });

  const toggleMutation = useMutation({
    mutationFn: ({ id, is_enabled }: { id: string; is_enabled: boolean }) =>
      apiFetch(`/sources/${id}/status`, {
        method: "PATCH",
        body: JSON.stringify({ is_enabled }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["sources"] }),
  });

  const crawlMutation = useMutation({
    mutationFn: (id: string) =>
      apiFetch<{ jobs_fetched: number; jobs_created: number; jobs_deduplicated: number }>(
        `/sources/${id}/crawl`,
        { method: "POST" }
      ),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ["sources"] });
      qc.invalidateQueries({ queryKey: ["jobs"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      setCrawlNotice(
        `Crawl complete: fetched ${res.jobs_fetched}, created ${res.jobs_created}, deduplicated ${res.jobs_deduplicated}.`
      );
    },
  });

  const addMonitorMutation = useMutation({
    mutationFn: () =>
      apiFetch(`/sources/${selectedSourceId || sources[0]?.id}/monitors`, {
        method: "POST",
        body: JSON.stringify({ company_name: companyName, identifier }),
      }),
    onSuccess: () => {
      setCompanyName("");
      setIdentifier("");
      qc.invalidateQueries({ queryKey: ["sources"] });
    },
  });

  if (isLoading) return <div className="text-sm text-slate-400">Loading sources...</div>;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Job Sources & Monitors</h1>
        <p className="text-sm text-slate-400">
          Manage ATS board adapters, aggregators, RSS feeds, and trigger manual crawls.
        </p>
      </div>

      {crawlNotice && (
        <div className="rounded-lg border border-sky-500/30 bg-sky-500/10 px-4 py-2 text-xs text-sky-300">
          {crawlNotice}
        </div>
      )}

      <Card className="space-y-3">
        <h2 className="text-sm font-semibold text-white">Add Company Board / Feed Monitor</h2>
        <div className="grid gap-3 sm:grid-cols-4">
          <select
            value={selectedSourceId || sources[0]?.id || ""}
            onChange={(e) => setSelectedSourceId(e.target.value)}
            className="rounded-lg border border-slate-700 bg-[#0b0f17] px-3 py-2 text-sm text-slate-200"
          >
            {sources.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name} ({s.adapter_type})
              </option>
            ))}
          </select>
          <Input
            placeholder="Company name (e.g. Stripe)"
            value={companyName}
            onChange={(e) => setCompanyName(e.target.value)}
          />
          <Input
            placeholder="Board slug, query, or RSS URL"
            value={identifier}
            onChange={(e) => setIdentifier(e.target.value)}
          />
          <Button
            onClick={() =>
              companyName.trim() && identifier.trim() && addMonitorMutation.mutate()
            }
            disabled={addMonitorMutation.isPending}
          >
            <Plus className="h-4 w-4" /> Add Monitor
          </Button>
        </div>
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        {sources.map((src) => (
          <Card key={src.id} className="space-y-3">
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="font-semibold text-white">{src.name}</h3>
                  <Badge>{src.category}</Badge>
                  <Badge
                    className={
                      src.health_status === "healthy"
                        ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                        : "border-amber-500/30 bg-amber-500/10 text-amber-300"
                    }
                  >
                    {src.health_status}
                  </Badge>
                </div>
                <p className="mt-1 text-xs text-slate-400">
                  Poll target: every {Math.round(src.poll_interval_seconds / 60)}m · Last
                  polled: {formatRelativeTime(src.last_polled_at)}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <Button
                  variant="secondary"
                  onClick={() =>
                    toggleMutation.mutate({ id: src.id, is_enabled: !src.is_enabled })
                  }
                >
                  <Power className="h-3.5 w-3.5" />
                  {src.is_enabled ? "Enabled" : "Paused"}
                </Button>
                <Button
                  onClick={() => crawlMutation.mutate(src.id)}
                  disabled={crawlMutation.isPending}
                >
                  <Play className="h-3.5 w-3.5" /> Crawl
                </Button>
              </div>
            </div>

            {src.monitors.length > 0 ? (
              <div className="flex flex-wrap gap-1.5 pt-1">
                {src.monitors.map((m) => (
                  <Badge key={m.id}>
                    {m.company_name} ({m.identifier})
                  </Badge>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500">
                No company monitors attached yet.
              </p>
            )}
          </Card>
        ))}
      </div>
    </div>
  );
}
