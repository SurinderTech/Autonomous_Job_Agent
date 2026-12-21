"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  ExternalLink,
  FlaskConical,
  Pencil,
  Play,
  Plus,
  Power,
  RefreshCw,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import {
  apiFetch,
  JobSourceItem,
  MonitorValidateResponse,
  SourceMonitor,
  SourcesOverview,
} from "@/lib/api";
import { Badge, Button, Card, Input } from "@/components/ui";
import { formatRelativeTime } from "@/lib/utils";

const BOARD_HINTS: Record<string, string> = {
  greenhouse: "Board token from boards.greenhouse.io/{token} (e.g. stripe, datadog)",
  lever: "Site slug from jobs.lever.co/{slug} (e.g. palantir, netflix)",
  ashby: "Board name from jobs.ashbyhq.com/{board} (e.g. linear, openai)",
  smartrecruiters: "Company identifier from jobs.smartrecruiters.com/{company} (e.g. BoschGroup)",
  workable: "Account subdomain from apply.workable.com/{account}",
  recruitee: "Subdomain from {company}.recruitee.com",
  personio: "Subdomain from {company}.jobs.personio.de (e.g. personio)",
  rss: "Public RSS/Atom feed URL (https://...)",
  firecrawl: "Public careers page URL (requires optional FIRECRAWL_API_KEY in .env)",
};

export default function SourcesPage() {
  const qc = useQueryClient();
  const [selectedSourceId, setSelectedSourceId] = useState<string>("");
  const [companyName, setCompanyName] = useState("");
  const [identifier, setIdentifier] = useState("");
  const [careersUrl, setCareersUrl] = useState("");
  const [filterText, setFilterText] = useState("");
  const [notice, setNotice] = useState<{ kind: "info" | "error"; text: string } | null>(null);
  const [validation, setValidation] = useState<MonitorValidateResponse | null>(null);

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editCompanyName, setEditCompanyName] = useState("");
  const [editIdentifier, setEditIdentifier] = useState("");
  const [editCareersUrl, setEditCareersUrl] = useState("");

  const { data: sources = [], isLoading: sourcesLoading } = useQuery({
    queryKey: ["sources"],
    queryFn: () => apiFetch<JobSourceItem[]>("/sources"),
  });

  const { data: overview } = useQuery({
    queryKey: ["sources-overview"],
    queryFn: () => apiFetch<SourcesOverview>("/sources/overview"),
  });

  const boardCapableSources = useMemo(
    () => sources.filter((s) => s.supports_company_boards),
    [sources]
  );

  const effectiveSourceId =
    selectedSourceId ||
    boardCapableSources.find((s) => s.adapter_type === "greenhouse")?.id ||
    boardCapableSources[0]?.id ||
    sources[0]?.id ||
    "";

  const activeSource = sources.find((s) => s.id === effectiveSourceId);

  const invalidateAll = () => {
    qc.invalidateQueries({ queryKey: ["sources"] });
    qc.invalidateQueries({ queryKey: ["sources-overview"] });
    qc.invalidateQueries({ queryKey: ["jobs"] });
    qc.invalidateQueries({ queryKey: ["dashboard"] });
  };

  const toggleSourceMutation = useMutation({
    mutationFn: ({ id, is_enabled }: { id: string; is_enabled: boolean }) =>
      apiFetch(`/sources/${id}/status`, {
        method: "PATCH",
        body: JSON.stringify({ is_enabled }),
      }),
    onSuccess: invalidateAll,
  });

  const crawlSourceMutation = useMutation({
    mutationFn: (id: string) =>
      apiFetch<{
        jobs_fetched: number;
        jobs_created: number;
        jobs_deduplicated: number;
        jobs_expired?: number;
      }>(`/sources/${id}/crawl`, { method: "POST" }),
    onSuccess: (res) => {
      invalidateAll();
      setNotice({
        kind: "info",
        text: `Crawl finished: fetched ${res.jobs_fetched}, created ${res.jobs_created}, deduplicated ${res.jobs_deduplicated}, expired ${res.jobs_expired ?? 0}.`,
      });
    },
    onError: (err: Error) => setNotice({ kind: "error", text: err.message }),
  });

  const syncAllMutation = useMutation({
    mutationFn: () =>
      apiFetch<{
        sources_synced: number;
        jobs_fetched: number;
        jobs_created: number;
        jobs_expired: number;
      }>("/sources/sync-all", { method: "POST" }),
    onSuccess: (res) => {
      invalidateAll();
      setNotice({
        kind: "info",
        text: `Synced ${res.sources_synced} source(s): fetched ${res.jobs_fetched} jobs, created ${res.jobs_created} new, expired ${res.jobs_expired}.`,
      });
    },
    onError: (err: Error) => setNotice({ kind: "error", text: err.message }),
  });

  const validateBoardMutation = useMutation({
    mutationFn: () =>
      apiFetch<MonitorValidateResponse>("/sources/monitors/validate", {
        method: "POST",
        body: JSON.stringify({
          adapter_type: activeSource?.adapter_type || "greenhouse",
          identifier: identifier.trim(),
          company_name: companyName.trim(),
          careers_url: careersUrl.trim() || null,
        }),
      }),
    onSuccess: (res) => setValidation(res),
    onError: (err: Error) =>
      setValidation({
        valid: false,
        adapter_type: activeSource?.adapter_type || "greenhouse",
        identifier: identifier.trim(),
        jobs_found: 0,
        sample_titles: [],
        error: err.message,
      }),
  });

  const addMonitorMutation = useMutation({
    mutationFn: () =>
      apiFetch<SourceMonitor>(`/sources/${effectiveSourceId}/monitors`, {
        method: "POST",
        body: JSON.stringify({
          company_name: companyName.trim(),
          identifier: identifier.trim(),
          careers_url: careersUrl.trim() || null,
        }),
      }),
    onSuccess: (created) => {
      setCompanyName("");
      setIdentifier("");
      setCareersUrl("");
      setValidation(null);
      invalidateAll();
      setNotice({
        kind: "info",
        text: `Added ${created.company_name} (${created.identifier}). Click Sync to pull live jobs.`,
      });
    },
    onError: (err: Error) => setNotice({ kind: "error", text: err.message }),
  });

  const updateMonitorMutation = useMutation({
    mutationFn: ({
      id,
      payload,
    }: {
      id: string;
      payload: {
        company_name?: string;
        identifier?: string;
        careers_url?: string | null;
        is_enabled?: boolean;
      };
    }) =>
      apiFetch<SourceMonitor>(`/sources/monitors/${id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      setEditingId(null);
      invalidateAll();
    },
    onError: (err: Error) => setNotice({ kind: "error", text: err.message }),
  });

  const syncMonitorMutation = useMutation({
    mutationFn: (id: string) =>
      apiFetch<{
        jobs_fetched: number;
        jobs_created: number;
        jobs_deduplicated: number;
        jobs_expired: number;
      }>(`/sources/monitors/${id}/sync`, { method: "POST" }),
    onSuccess: (res) => {
      invalidateAll();
      setNotice({
        kind: "info",
        text: `Company sync complete: ${res.jobs_fetched} fetched, ${res.jobs_created} new, ${res.jobs_deduplicated} existing, ${res.jobs_expired} expired.`,
      });
    },
    onError: (err: Error) => setNotice({ kind: "error", text: err.message }),
  });

  const deleteMonitorMutation = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/sources/monitors/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      invalidateAll();
      setNotice({ kind: "info", text: "Company source monitor removed." });
    },
    onError: (err: Error) => setNotice({ kind: "error", text: err.message }),
  });

  const allMonitors = useMemo(() => {
    const flat = sources.flatMap((src) =>
      src.monitors.map((m) => ({ ...m, sourceName: src.name }))
    );
    const q = filterText.trim().toLowerCase();
    if (!q) return flat;
    return flat.filter(
      (m) =>
        m.company_name.toLowerCase().includes(q) ||
        m.identifier.toLowerCase().includes(q) ||
        m.adapter_type.toLowerCase().includes(q)
    );
  }, [sources, filterText]);

  if (sourcesLoading) {
    return <div className="text-sm text-slate-400">Loading job sources &amp; company registry...</div>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white">Job Sources &amp; Company Registry</h1>
          <p className="text-sm text-slate-400">
            Zero-API-key public ATS integrations (Greenhouse, Lever, Ashby, SmartRecruiters,
            Workable, Recruitee, Personio) and global remote job feeds.
          </p>
        </div>
        <Button
          onClick={() => syncAllMutation.mutate()}
          disabled={syncAllMutation.isPending}
          className="bg-sky-600 hover:bg-sky-500"
        >
          <RefreshCw className={`h-4 w-4 ${syncAllMutation.isPending ? "animate-spin" : ""}`} />
          {syncAllMutation.isPending ? "Syncing Sources..." : "Sync All Active Sources"}
        </Button>
      </div>

      {notice && (
        <div
          className={`rounded-lg border px-4 py-2.5 text-xs ${
            notice.kind === "error"
              ? "border-rose-500/40 bg-rose-500/10 text-rose-200"
              : "border-sky-500/30 bg-sky-500/10 text-sky-200"
          }`}
        >
          {notice.text}
        </div>
      )}

      {/* Telemetry Summary Strip */}
      {overview && (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
          <Card className="p-4">
            <div className="text-xs text-slate-400">Connected Sources</div>
            <div className="mt-1 text-xl font-bold text-white">
              {overview.enabled_sources}{" "}
              <span className="text-xs font-normal text-slate-400">
                / {overview.connected_sources} ({overview.zero_key_sources} free zero-key)
              </span>
            </div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-slate-400">Companies Tracked</div>
            <div className="mt-1 text-xl font-bold text-white">
              {overview.total_companies_tracked}{" "}
              <span className="text-xs font-normal text-emerald-400">
                ({overview.active_companies_tracked} active)
              </span>
            </div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-slate-400">Total Jobs Collected</div>
            <div className="mt-1 text-xl font-bold text-white">
              {overview.total_jobs_collected}{" "}
              <span className="text-xs font-normal text-sky-400">
                ({overview.active_jobs} active)
              </span>
            </div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-slate-400">Expired / Removed Jobs</div>
            <div className="mt-1 text-xl font-bold text-amber-300">{overview.expired_jobs}</div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-slate-400">Last Synchronization</div>
            <div className="mt-1 text-base font-semibold text-white">
              {overview.last_sync_at ? formatRelativeTime(overview.last_sync_at) : "Never"}
            </div>
          </Card>
        </div>
      )}

      {/* Add Company Source Registry Form */}
      <Card className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-white">
              Add Company to Discovery Registry
            </h2>
            <p className="text-xs text-slate-400">
              {BOARD_HINTS[activeSource?.adapter_type || "greenhouse"] ||
                "Select an ATS provider and enter its public company board slug."}
            </p>
          </div>
          <Badge className="border-emerald-500/30 bg-emerald-500/10 text-emerald-300">
            <ShieldCheck className="mr-1 h-3.5 w-3.5" /> No API Key Required for Public ATS
          </Badge>
        </div>

        <div className="grid gap-3 md:grid-cols-4">
          <select
            value={effectiveSourceId}
            onChange={(e) => {
              setSelectedSourceId(e.target.value);
              setValidation(null);
            }}
            className="rounded-lg border border-slate-700 bg-[#0b0f17] px-3 py-2 text-sm text-slate-200"
          >
            {(boardCapableSources.length ? boardCapableSources : sources).map((s) => (
              <option key={s.id} value={s.id}>
                {s.name} ({s.adapter_type}){s.requires_api_key ? " [optional key]" : " [free]"}
              </option>
            ))}
          </select>
          <Input
            placeholder="Company name (e.g. Stripe)"
            value={companyName}
            onChange={(e) => setCompanyName(e.target.value)}
          />
          <Input
            placeholder="Public board token/slug (e.g. stripe)"
            value={identifier}
            onChange={(e) => {
              setIdentifier(e.target.value);
              setValidation(null);
            }}
          />
          <Input
            placeholder="Careers URL (optional, https://...)"
            value={careersUrl}
            onChange={(e) => setCareersUrl(e.target.value)}
          />
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Button
            variant="secondary"
            onClick={() => identifier.trim() && validateBoardMutation.mutate()}
            disabled={!identifier.trim() || validateBoardMutation.isPending}
          >
            <FlaskConical className="h-4 w-4" />
            {validateBoardMutation.isPending ? "Testing Board..." : "Test Public Board"}
          </Button>
          <Button
            onClick={() =>
              companyName.trim() && identifier.trim() && addMonitorMutation.mutate()
            }
            disabled={
              !companyName.trim() || !identifier.trim() || addMonitorMutation.isPending
            }
          >
            <Plus className="h-4 w-4" /> Add Company
          </Button>
        </div>

        {validation && (
          <div
            className={`rounded-lg border p-3 text-xs ${
              validation.valid
                ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-200"
                : "border-rose-500/30 bg-rose-500/10 text-rose-200"
            }`}
          >
            {validation.valid ? (
              <div className="space-y-1">
                <div className="flex items-center gap-1.5 font-semibold">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                  Verified public {validation.adapter_type} board &ldquo;{validation.identifier}
                  &rdquo;: {validation.jobs_found} open job(s) found.
                </div>
                {validation.sample_titles.length > 0 && (
                  <div className="text-slate-300">
                    Sample roles: {validation.sample_titles.join(" · ")}
                  </div>
                )}
              </div>
            ) : (
              <div>Validation failed: {validation.error || "Unknown error"}</div>
            )}
          </div>
        )}
      </Card>

      {/* Company Source Registry Table */}
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-white">
              Tracked Company Sources ({allMonitors.length})
            </h2>
            <p className="text-xs text-slate-400">
              Edit, pause, sync on-demand, or remove monitored company ATS boards.
            </p>
          </div>
          <div className="w-full sm:w-64">
            <Input
              placeholder="Filter companies or ATS..."
              value={filterText}
              onChange={(e) => setFilterText(e.target.value)}
            />
          </div>
        </div>

        {allMonitors.length === 0 ? (
          <div className="rounded-lg border border-dashed border-slate-700 p-6 text-center text-xs text-slate-400">
            No company boards registered yet. Add a company above (e.g. Greenhouse &rarr;{" "}
            <code>stripe</code> or Ashby &rarr; <code>linear</code>) to start collecting jobs with
            zero API keys.
          </div>
        ) : (
          <div className="space-y-2.5">
            {allMonitors.map((m) => {
              const isEditing = editingId === m.id;
              return (
                <div
                  key={m.id}
                  className="rounded-lg border border-slate-800 bg-[#0b0f17] p-3 text-xs"
                >
                  {isEditing ? (
                    <div className="grid gap-2 sm:grid-cols-4">
                      <Input
                        value={editCompanyName}
                        onChange={(e) => setEditCompanyName(e.target.value)}
                        placeholder="Company name"
                      />
                      <Input
                        value={editIdentifier}
                        onChange={(e) => setEditIdentifier(e.target.value)}
                        placeholder="Board token"
                      />
                      <Input
                        value={editCareersUrl}
                        onChange={(e) => setEditCareersUrl(e.target.value)}
                        placeholder="Careers URL"
                      />
                      <div className="flex flex-wrap items-center gap-2 shrink-0">
                        <Button
                          onClick={() =>
                            updateMonitorMutation.mutate({
                              id: m.id,
                              payload: {
                                company_name: editCompanyName.trim(),
                                identifier: editIdentifier.trim(),
                                careers_url: editCareersUrl.trim() || null,
                              },
                            })
                          }
                          disabled={updateMonitorMutation.isPending}
                        >
                          Save
                        </Button>
                        <Button variant="secondary" onClick={() => setEditingId(null)}>
                          Cancel
                        </Button>
                      </div>
                    </div>
                  ) : (
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="min-w-0 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <Building2 className="h-3.5 w-3.5 text-sky-400" />
                          <span className="text-sm font-semibold text-white">
                            {m.company_name}
                          </span>
                          <Badge>{m.adapter_type}</Badge>
                          <code className="rounded bg-slate-900 px-1.5 py-0.5 text-[11px] text-sky-300">
                            {m.identifier}
                          </code>
                          <Badge
                            className={
                              m.is_enabled
                                ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                                : "border-slate-700 bg-slate-800 text-slate-400"
                            }
                          >
                            {m.is_enabled ? "Active" : "Paused"}
                          </Badge>
                          {m.careers_url && (
                            <a
                              href={m.careers_url}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 text-sky-400 hover:underline"
                            >
                              Careers <ExternalLink className="h-3 w-3" />
                            </a>
                          )}
                        </div>
                        <div className="text-slate-400">
                          Open snapshot: <strong className="text-slate-200">{m.last_jobs_count}</strong>{" "}
                          · Active jobs stored:{" "}
                          <strong className="text-slate-200">{m.total_jobs_collected}</strong> · Last
                          sync: {formatRelativeTime(m.last_success_at)}
                        </div>
                        {m.last_error && (
                          <div className="text-rose-300">Last error: {m.last_error}</div>
                        )}
                      </div>

                      <div className="flex flex-wrap items-center gap-1.5">
                        <Button
                          variant="secondary"
                          onClick={() => syncMonitorMutation.mutate(m.id)}
                          disabled={syncMonitorMutation.isPending}
                        >
                          <Play className="h-3.5 w-3.5" /> Sync
                        </Button>
                        <Button
                          variant="secondary"
                          onClick={() =>
                            updateMonitorMutation.mutate({
                              id: m.id,
                              payload: { is_enabled: !m.is_enabled },
                            })
                          }
                        >
                          <Power className="h-3.5 w-3.5" />
                          {m.is_enabled ? "Disable" : "Enable"}
                        </Button>
                        <Button
                          variant="secondary"
                          onClick={() => {
                            setEditingId(m.id);
                            setEditCompanyName(m.company_name);
                            setEditIdentifier(m.identifier);
                            setEditCareersUrl(m.careers_url || "");
                          }}
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </Button>
                        <Button
                          variant="secondary"
                          onClick={() => deleteMonitorMutation.mutate(m.id)}
                          className="text-rose-300 hover:border-rose-500/40"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </Card>

      {/* Platform Adapters & Collection Status */}
      <div className="space-y-3">
        <h2 className="text-sm font-semibold text-white">
          Platform Adapters &amp; API Key Policy
        </h2>
        <div className="grid gap-4 md:grid-cols-2">
          {sources.map((src) => (
            <Card key={src.id} className="space-y-2.5">
              <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="font-semibold text-white">{src.name}</h3>
                    <Badge>{src.category}</Badge>
                    <Badge
                      className={
                        !src.requires_api_key
                          ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                          : "border-amber-500/30 bg-amber-500/10 text-amber-300"
                      }
                    >
                      {!src.requires_api_key
                        ? "Free · No API Key"
                        : `Optional Key (${src.optional_api_key || "env"})`}
                    </Badge>
                    <Badge
                      className={
                        src.health_status === "healthy"
                          ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                          : "border-rose-500/30 bg-rose-500/10 text-rose-300"
                      }
                    >
                      {src.health_status}
                    </Badge>
                  </div>
                  <p className="mt-1 text-xs text-slate-400">
                    Jobs collected:{" "}
                    <strong className="text-slate-200">{src.total_jobs_collected}</strong> ·
                    Companies: <strong className="text-slate-200">{src.monitors.length}</strong> ·
                    Every {Math.round(src.poll_interval_seconds / 60)}m · Last sync:{" "}
                    {formatRelativeTime(src.last_polled_at)}
                  </p>
                  {src.rate_limit_note && (
                    <p className="mt-0.5 text-[11px] text-slate-500">{src.rate_limit_note}</p>
                  )}
                  {src.last_error && (
                    <p className="mt-1 text-[11px] text-rose-300">Error: {src.last_error}</p>
                  )}
                </div>
                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <Button
                    variant="secondary"
                    onClick={() =>
                      toggleSourceMutation.mutate({ id: src.id, is_enabled: !src.is_enabled })
                    }
                  >
                    <Power className="h-3.5 w-3.5" />
                    {src.is_enabled ? "Enabled" : "Paused"}
                  </Button>
                  <Button
                    onClick={() => crawlSourceMutation.mutate(src.id)}
                    disabled={crawlSourceMutation.isPending}
                  >
                    <Play className="h-3.5 w-3.5" /> Sync
                  </Button>
                </div>
              </div>
              {src.docs_url && (
                <div>
                  <a
                    href={src.docs_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-[11px] text-sky-400 hover:underline"
                  >
                    Official API Docs <ExternalLink className="h-3 w-3" />
                  </a>
                </div>
              )}
            </Card>
          ))}
        </div>
      </div>

      {/* Sync Runs & Failed Synchronization Logs */}
      {overview && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card className="space-y-3">
            <h2 className="text-sm font-semibold text-white">Recent Synchronization Runs</h2>
            {overview.recent_crawl_runs.length === 0 ? (
              <p className="text-xs text-slate-400">No synchronization runs recorded yet.</p>
            ) : (
              <div className="space-y-2">
                {overview.recent_crawl_runs.slice(0, 8).map((run) => (
                  <div
                    key={run.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-[#0b0f17] p-2.5 text-xs"
                  >
                    <div>
                      <div className="font-medium text-white">
                        {run.source_name}{" "}
                        <span className="text-slate-400">({run.adapter_type})</span>
                      </div>
                      <div className="text-slate-400">
                        Fetched {run.jobs_fetched} · Created {run.jobs_created} · Deduped{" "}
                        {run.jobs_deduplicated} · Expired {run.jobs_expired}
                      </div>
                      {run.error_message && (
                        <div className="text-rose-300 line-clamp-1">{run.error_message}</div>
                      )}
                    </div>
                    <div className="text-right">
                      <Badge
                        className={
                          run.status === "completed"
                            ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                            : "border-rose-500/30 bg-rose-500/10 text-rose-300"
                        }
                      >
                        {run.status}
                      </Badge>
                      <div className="mt-1 text-[11px] text-slate-500">
                        {formatRelativeTime(run.started_at)}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>

          <Card className="space-y-3">
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-amber-400" />
              <h2 className="text-sm font-semibold text-white">Failed Synchronization Logs</h2>
            </div>
            {overview.failed_logs.length === 0 ? (
              <div className="rounded-lg border border-emerald-500/20 bg-emerald-500/5 p-4 text-xs text-emerald-300">
                No crawler errors or failed sync logs recorded.
              </div>
            ) : (
              <div className="space-y-2">
                {overview.failed_logs.map((log) => (
                  <div
                    key={log.id}
                    className="rounded-lg border border-rose-500/20 bg-rose-500/5 p-2.5 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-rose-300">{log.message}</span>
                      <span className="text-[11px] text-slate-400">
                        {formatRelativeTime(log.created_at)}
                      </span>
                    </div>
                    {Object.keys(log.context || {}).length > 0 && (
                      <pre className="mt-1 overflow-x-auto text-[11px] text-slate-400">
                        {JSON.stringify(log.context)}
                      </pre>
                    )}
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
