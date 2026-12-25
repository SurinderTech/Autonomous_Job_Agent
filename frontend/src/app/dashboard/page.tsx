"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  ArrowUpRight,
  Bell,
  Bot,
  Briefcase,
  Building2,
  CheckCircle2,
  FileCheck2,
  Link2,
  Play,
  Radar,
  RefreshCw,
  Send,
  Sparkles,
  Upload,
} from "lucide-react";
import { AgentStartResult, apiFetch, DashboardData, LocationCatalogCountry, SourcesOverview } from "@/lib/api";
import { SmartJobSplit } from "@/components/smart-job-split";
import { Badge, Button, Card, Input } from "@/components/ui";
import { formatRelativeTime, scoreBadgeColor } from "@/lib/utils";

export default function OverviewPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const resumeInputRef = useRef<HTMLInputElement | null>(null);
  const [keywordsInput, setKeywordsInput] = useState("AI Engineer, Full Stack Developer, Python");
  const [discoveryMode, setDiscoveryMode] = useState<"both" | "remote" | "onsite">("both");
  const [discoveryCountry, setDiscoveryCountry] = useState("IN");
  const [discoveryState, setDiscoveryState] = useState("Punjab");
  const [locationInput, setLocationInput] = useState("Mohali, Punjab");
  const [discoveryRadius, setDiscoveryRadius] = useState<number>(100);
  const [autoApplyOnDiscovery, setAutoApplyOnDiscovery] = useState<boolean>(true);
  const [discoveryHydrated, setDiscoveryHydrated] = useState(false);
  const [directUrl, setDirectUrl] = useState("");
  const [lastRun, setLastRun] = useState<AgentStartResult | null>(null);
  const [resumeToast, setResumeToast] = useState<string | null>(null);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => apiFetch<DashboardData>("/dashboard"),
    retry: 2,
    retryDelay: 1000,
  });

  const { data: catalogData } = useQuery({
    queryKey: ["locations-catalog"],
    queryFn: () =>
      apiFetch<{ countries: Record<string, LocationCatalogCountry> }>(
        "/preferences/locations-catalog"
      ),
    staleTime: 1000 * 60 * 60,
  });

  useEffect(() => {
    if (data?.preferences && !discoveryHydrated) {
      const p = data.preferences;
      if (p.target_roles?.length) setKeywordsInput(p.target_roles.join(", "));
      if (p.preferred_country) setDiscoveryCountry(p.preferred_country);
      if (p.preferred_state) setDiscoveryState(p.preferred_state);
      if (p.preferred_locations?.[0]) setLocationInput(p.preferred_locations[0]);
      if (typeof p.max_distance_km === "number") setDiscoveryRadius(p.max_distance_km);
      if (typeof p.auto_apply_enabled === "boolean") {
        setAutoApplyOnDiscovery(p.auto_apply_enabled);
      }
      const wps = new Set((p.workplace_types || []).map((w) => w.toLowerCase()));
      const hasR = wps.has("remote");
      const hasO = wps.has("onsite") || wps.has("hybrid");
      setDiscoveryMode(hasR && hasO ? "both" : hasR ? "remote" : hasO ? "onsite" : "both");
      setDiscoveryHydrated(true);
    }
  }, [data, discoveryHydrated]);

  const { data: sourcesOverview } = useQuery({
    queryKey: ["sources-overview"],
    queryFn: () => apiFetch<SourcesOverview>("/sources/overview"),
  });

  const syncAllSourcesMutation = useMutation({
    mutationFn: () => apiFetch("/sources/sync-all", { method: "POST" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["sources-overview"] });
      qc.invalidateQueries({ queryKey: ["sources"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      qc.invalidateQueries({ queryKey: ["jobs"] });
    },
  });

  const uploadResumeMutation = useMutation({
    mutationFn: (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("auto_fill", "true");
      return apiFetch<{ resume_filename?: string; ats_report?: { overall_score: number } }>(
        "/profile/resume",
        { method: "POST", body: fd }
      );
    },
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      qc.invalidateQueries({ queryKey: ["profile"] });
      setResumeToast(
        `Master resume uploaded: ${res.resume_filename || "Resume"} (ATS ${
          res.ats_report?.overall_score ?? "—"
        }/100).`
      );
    },
  });

  const startAgentMutation = useMutation({
    mutationFn: () =>
      apiFetch<AgentStartResult>("/agent/start", {
        method: "POST",
        body: JSON.stringify({
          keywords: keywordsInput
            .split(",")
            .map((k) => k.trim())
            .filter(Boolean),
          location:
            discoveryMode === "remote"
              ? "Remote"
              : locationInput.trim() || discoveryState || null,
          workplace_mode: discoveryMode,
          country: discoveryCountry,
          state: discoveryState || null,
          radius_km: discoveryRadius,
          auto_apply: autoApplyOnDiscovery,
        }),
      }),
    onSuccess: (res) => {
      setLastRun(res);
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      qc.invalidateQueries({ queryKey: ["preferences"] });
      qc.invalidateQueries({ queryKey: ["jobs-split"] });
      qc.invalidateQueries({ queryKey: ["jobs"] });
      qc.invalidateQueries({ queryKey: ["sources"] });
    },
  });

  if (isLoading) {
    return <div className="text-sm text-slate-400">Loading command center...</div>;
  }
  if (error || !data) {
    const errMsg =
      error instanceof Error
        ? error.message
        : "Failed to load dashboard data from the backend API.";
    return (
      <Card className="space-y-3 border-rose-500/30 bg-rose-500/5 text-sm text-rose-200">
        <div className="font-semibold text-rose-300">Failed to load dashboard</div>
        <p className="text-xs text-slate-300">{errMsg}</p>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => refetch()}>
            Retry
          </Button>
          <Link
            href="/login"
            className="inline-flex items-center rounded-lg border border-slate-700 px-3 py-1.5 text-xs text-slate-200 hover:border-sky-500"
          >
            Sign in again
          </Link>
        </div>
      </Card>
    );
  }

  const statCards = [
    { label: "Active Jobs", value: data.kpis.total_jobs, icon: Briefcase },
    { label: "Strong Matches (75+)", value: data.kpis.strong_matches, icon: Sparkles },
    {
      label: "Resume ATS Score",
      value:
        data.kpis.ats_score !== null && data.kpis.ats_score !== undefined
          ? `${data.kpis.ats_score}/100`
          : "Upload",
      icon: FileCheck2,
    },
    { label: "Applied", value: data.kpis.applied_jobs, icon: Send },
    { label: "Alerts Sent", value: data.kpis.alerts_sent, icon: Bell },
    { label: "Active Sources", value: data.kpis.active_sources, icon: Radar },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">
            Autonomous Agent Command Center
          </h1>
          <p className="text-sm text-slate-400">
            Launch live job discovery, test resume ATS fit, and auto-apply via Email or Playwright.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <Button
            variant="secondary"
            onClick={() => resumeInputRef.current?.click()}
            disabled={uploadResumeMutation.isPending}
          >
            <Upload className="h-4 w-4" />
            {uploadResumeMutation.isPending
              ? "Uploading..."
              : data.kpis.has_resume
                ? "Replace Master Resume"
                : "Upload Master Resume (PDF/DOCX)"}
          </Button>
          <input
            ref={resumeInputRef}
            type="file"
            accept=".pdf,.docx,.txt,.md,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) uploadResumeMutation.mutate(f);
            }}
          />
          <Link href="/profile">
            <Button variant="secondary">
              <FileCheck2 className="h-4 w-4" />
              ATS Lab
            </Button>
          </Link>
          <Link href="/agent">
            <Button>
              <Bot className="h-4 w-4" />
              Open Agent Studio
            </Button>
          </Link>
        </div>
      </div>

      {resumeToast && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2 text-xs text-emerald-300">
          {resumeToast}
        </div>
      )}

      {/* Interactive Launch + Direct URL Bar */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="space-y-3 border-sky-500/30 bg-gradient-to-br from-[#0e1420] to-[#0b1324]">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <Bot className="h-4 w-4 text-sky-400" />
              Start Autonomous Job Discovery
            </div>
            <Badge className="border-emerald-500/30 bg-emerald-500/10 text-emerald-300">
              Live Pipeline
            </Badge>
          </div>
          <p className="text-xs text-slate-400">
            Polls enabled ATS &amp; local search sources, deduplicates listings, scores match against
            your resume, and updates your feed immediately.
          </p>

          {/* Workplace preference tabs: Onsite Desired / Remote Only / Both */}
          <div className="grid grid-cols-3 rounded-lg border border-slate-700/80 bg-[#080c18] p-0.5 text-[11px] font-medium">
            {(
              [
                { id: "onsite", label: "Onsite / Hybrid Desired" },
                { id: "remote", label: "Remote Only" },
                { id: "both", label: "Both Remote & Local" },
              ] as const
            ).map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => setDiscoveryMode(opt.id)}
                className={`rounded-md px-2 py-1.5 transition ${
                  discoveryMode === opt.id
                    ? "bg-sky-500 text-slate-950 font-semibold"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <Input
            value={keywordsInput}
            onChange={(e) => setKeywordsInput(e.target.value)}
            placeholder="Target roles/skills (e.g. AI Engineer, Full Stack Developer)"
          />

          {discoveryMode === "remote" ? (
            <div className="rounded-lg border border-slate-800 bg-[#080c18] px-3 py-2 text-xs text-sky-300">
              Searching global Remote positions matching your resume &amp; roles.
            </div>
          ) : (
            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
              <select
                value={discoveryCountry}
                onChange={(e) => {
                  const cc = e.target.value;
                  setDiscoveryCountry(cc);
                  const stMap = catalogData?.countries?.[cc]?.states || {};
                  const firstSt = Object.keys(stMap)[0] || "";
                  setDiscoveryState(firstSt);
                  const firstCity = firstSt ? stMap[firstSt]?.[0] || "" : "";
                  setLocationInput(
                    firstCity && firstSt ? `${firstCity}, ${firstSt}` : firstSt || cc
                  );
                }}
                className="rounded-lg border border-slate-700 bg-[#0b0f17] px-2.5 py-2 text-xs text-slate-100"
              >
                {(catalogData?.countries
                  ? Object.values(catalogData.countries)
                  : [
                      { code: "IN", name: "India" },
                      { code: "US", name: "United States" },
                      { code: "GB", name: "United Kingdom" },
                      { code: "CA", name: "Canada" },
                      { code: "DE", name: "Germany" },
                      { code: "AE", name: "UAE" },
                      { code: "SG", name: "Singapore" },
                      { code: "AU", name: "Australia" },
                    ]
                ).map((c) => (
                  <option key={c.code} value={c.code}>
                    {c.name}
                  </option>
                ))}
              </select>

              <select
                value={discoveryState}
                onChange={(e) => {
                  const st = e.target.value;
                  setDiscoveryState(st);
                  const cities = catalogData?.countries?.[discoveryCountry]?.states?.[st] || [];
                  setLocationInput(cities[0] && st ? `${cities[0]}, ${st}` : st);
                }}
                className="rounded-lg border border-slate-700 bg-[#0b0f17] px-2.5 py-2 text-xs text-slate-100"
              >
                <option value="">All States</option>
                {Object.keys(catalogData?.countries?.[discoveryCountry]?.states || {}).map((st) => (
                  <option key={st} value={st}>
                    {st}
                  </option>
                ))}
              </select>

              <Input
                value={locationInput}
                onChange={(e) => setLocationInput(e.target.value)}
                placeholder="Desired City (e.g. Mohali, Punjab)"
                className="text-xs"
              />

              <select
                value={discoveryRadius}
                onChange={(e) => setDiscoveryRadius(Number(e.target.value))}
                className="rounded-lg border border-slate-700 bg-[#0b0f17] px-2.5 py-2 text-xs text-slate-100"
              >
                <option value={25}>Within 25 km</option>
                <option value={50}>Within 50 km</option>
                <option value={100}>Within 100 km</option>
                <option value={150}>Within 150 km</option>
                <option value={-1}>Whole State</option>
                <option value={0}>Whole Country</option>
              </select>
            </div>
          )}
          <div className="flex flex-wrap items-center gap-3">
            <Button
              onClick={() => startAgentMutation.mutate()}
              disabled={startAgentMutation.isPending}
            >
              <Play className="h-4 w-4" />
              {startAgentMutation.isPending
                ? autoApplyOnDiscovery
                  ? "Finding & Auto-Applying..."
                  : "Agent Running..."
                : autoApplyOnDiscovery
                  ? "Find & Auto-Apply Now"
                  : "Start Finding Jobs"}
            </Button>
            <button
              type="button"
              onClick={() => setAutoApplyOnDiscovery((v) => !v)}
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition ${
                autoApplyOnDiscovery
                  ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                  : "border-slate-700 bg-slate-900 text-slate-400"
              }`}
            >
              Auto-Apply + Gmail/WhatsApp Report: {autoApplyOnDiscovery ? "ON" : "OFF"}
            </button>
            {data.kpis.resume_filename && (
              <span className="text-xs text-slate-400">
                Active resume: <span className="text-slate-200">{data.kpis.resume_filename}</span>
              </span>
            )}
          </div>
          {startAgentMutation.isError && (
            <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
              {(startAgentMutation.error as Error).message}
            </div>
          )}
          {lastRun && (
            <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-200 space-y-2">
              <div className="flex items-center gap-1.5 font-semibold">
                <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                {lastRun.summary}
              </div>
              {lastRun.auto_apply_report && (
                <div className="rounded-lg border border-sky-500/30 bg-sky-950/40 p-2.5 space-y-1 text-[11px] text-sky-100">
                  <div className="font-semibold text-sky-300">
                    Auto-Apply Submission Report ({lastRun.auto_apply_report.emails_sent} HR Mails · {lastRun.auto_apply_report.forms_submitted} Career Forms)
                  </div>
                  <div className="text-slate-300">
                    Report Delivery — Gmail:{" "}
                    <strong>
                      {lastRun.auto_apply_report.report_notifications?.email_sent
                        ? `Sent (${lastRun.auto_apply_report.report_notifications.email_target})`
                        : "Check email config"}
                    </strong>{" "}
                    · WhatsApp:{" "}
                    <strong>
                      {lastRun.auto_apply_report.report_notifications?.whatsapp_sent
                        ? `Sent (${lastRun.auto_apply_report.report_notifications.whatsapp_target})`
                        : "Enable WhatsApp in Alerts Settings"}
                    </strong>
                  </div>
                </div>
              )}
              <div className="flex flex-wrap gap-2 pt-1">
                {lastRun.steps.map((st) => (
                  <Badge key={st.step} className="border-slate-700 bg-[#0b0f17] text-slate-300">
                    {st.source}: +{st.jobs_created} new ({st.jobs_fetched} fetched)
                  </Badge>
                ))}
              </div>
            </div>
          )}
        </Card>

        <Card className="space-y-3 border-violet-500/30 bg-gradient-to-br from-[#0e1420] to-[#151029]">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <Link2 className="h-4 w-4 text-violet-400" />
              Direct LinkedIn / Career Page Apply
            </div>
            <Badge className="border-violet-500/30 bg-violet-500/10 text-violet-300">
              Email + Playwright
            </Badge>
          </div>
          <p className="text-xs text-slate-400">
            Paste any LinkedIn job post, Greenhouse/Lever/Ashby link, or company career page. The
            agent scrapes the role, checks your ATS score, drafts a tailored &ldquo;Dear Hiring
            Team&rdquo; email with your resume attached, or auto-fills the form step-by-step.
          </p>
          <div className="flex flex-col gap-2.5 sm:flex-row">
            <Input
              value={directUrl}
              onChange={(e) => setDirectUrl(e.target.value)}
              placeholder="https://www.linkedin.com/jobs/view/... or https://boards.greenhouse.io/..."
            />
            <Button
              onClick={() => {
                const q = directUrl.trim()
                  ? `/agent?tab=url&url=${encodeURIComponent(directUrl.trim())}`
                  : "/agent?tab=url";
                router.push(q);
              }}
              className="shrink-0 bg-violet-600 hover:bg-violet-500"
            >
              Inspect &amp; Apply
            </Button>
          </div>
          <div className="flex flex-wrap gap-3 text-xs text-slate-400">
            <Link href="/settings" className="text-sky-400 hover:underline">
              Configure Greenhouse, Firecrawl, Brevo &amp; Browserless keys →
            </Link>
          </div>
        </Card>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-6">
        {statCards.map((s) => {
          const Icon = s.icon;
          return (
            <Card key={s.label} className="flex items-center justify-between gap-2 p-3.5 sm:p-5">
              <div className="min-w-0">
                <div className="truncate text-[11px] sm:text-xs text-slate-400">{s.label}</div>
                <div className="mt-1 text-lg sm:text-xl font-bold text-white">{s.value}</div>
              </div>
              <div className="shrink-0 rounded-lg bg-sky-500/10 p-2 sm:p-2.5 text-sky-400">
                <Icon className="h-4 w-4" />
              </div>
            </Card>
          );
        })}
      </div>

      {/* Smart Agent Target Filters + Remote vs Nearby Onsite Jobs Split */}
      <SmartJobSplit initialPreferences={data.preferences} />

      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-2 space-y-5">
          <div>
            <h2 className="mb-3 text-sm font-semibold text-white">Match Score Distribution</h2>
            <div className="h-52 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.score_distribution}>
                  <XAxis dataKey="range" stroke="#94a3b8" fontSize={12} />
                  <YAxis stroke="#94a3b8" fontSize={12} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0e1420",
                      borderColor: "#334155",
                      borderRadius: "8px",
                      color: "#f8fafc",
                    }}
                  />
                  <Bar dataKey="count" fill="#38bdf8" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div>
            <div className="mb-2 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white">Recent Agent Activity</h2>
              <Link href="/agent?tab=history" className="text-xs text-sky-400 hover:underline">
                Full log
              </Link>
            </div>
            {!data.recent_agent_actions || data.recent_agent_actions.length === 0 ? (
              <div className="rounded-lg border border-dashed border-slate-700 p-4 text-xs text-slate-400">
                No agent runs yet. Click &ldquo;Start Finding Jobs&rdquo; above to launch your first
                autonomous run.
              </div>
            ) : (
              <div className="space-y-2">
                {data.recent_agent_actions.map((act) => (
                  <div
                    key={act.id}
                    className="rounded-lg border border-slate-800 bg-[#0b0f17] p-2.5 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold uppercase tracking-wide text-sky-300">
                        {act.action_type.replace("_", " ")}
                      </span>
                      <Badge>{act.status}</Badge>
                    </div>
                    <div className="mt-1 text-slate-300 line-clamp-2">{act.summary}</div>
                    <div className="mt-1 text-[11px] text-slate-500">
                      {formatRelativeTime(act.created_at)}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </Card>

        <Card className="lg:col-span-3">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Top Matched Opportunities</h2>
            <Link href="/jobs" className="text-xs text-sky-400 hover:underline">
              View all jobs
            </Link>
          </div>
          {data.top_matches.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-700 p-6 text-center text-sm text-slate-400">
              No matched jobs yet. Click{" "}
              <span className="font-semibold text-sky-400">Start Finding Jobs</span> above or add
              company monitors in{" "}
              <Link href="/sources" className="text-sky-400 underline">
                Sources
              </Link>
              .
            </div>
          ) : (
            <div className="space-y-3">
              {data.top_matches.map((m) => (
                <div
                  key={m.match_id}
                  className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-lg border border-slate-800 bg-[#0b0f17] p-3"
                >
                  <div className="min-w-0 flex-1">
                    <Link
                      href={`/jobs/${m.job_id}`}
                      className="block font-medium text-white hover:text-sky-400 break-words"
                    >
                      {m.title}
                    </Link>
                    <div className="text-xs text-slate-400">
                      {m.company} · {m.location || "Unspecified"} · {m.primary_source} ·{" "}
                      {formatRelativeTime(m.discovered_at)}
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <Badge className={scoreBadgeColor(m.overall_score)}>
                      {Math.round(m.overall_score)}% match
                    </Badge>
                    <Link
                      href={`/agent?tab=url&url=${encodeURIComponent(m.apply_url)}`}
                      className="inline-flex items-center gap-1 rounded-md border border-violet-500/40 bg-violet-500/10 px-2.5 py-1 text-xs text-violet-300 hover:bg-violet-500/20"
                    >
                      <Bot className="h-3.5 w-3.5" /> Auto-Apply
                    </Link>
                    <a
                      href={m.apply_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 rounded-md border border-slate-700 px-2.5 py-1 text-xs text-slate-200 hover:border-sky-500"
                    >
                      Open <ArrowUpRight className="h-3.5 w-3.5" />
                    </a>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      {/* Job Sources & Collection Telemetry */}
      {sourcesOverview && (
        <Card className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="flex items-center gap-2 text-sm font-semibold text-white">
                <Building2 className="h-4 w-4 text-sky-400" />
                Job Sources &amp; Collection Health
              </h2>
              <p className="text-xs text-slate-400">
                {sourcesOverview.enabled_sources} enabled sources ({sourcesOverview.zero_key_sources} zero-key free) ·{" "}
                {sourcesOverview.total_companies_tracked} companies tracked · Last sync:{" "}
                {sourcesOverview.last_sync_at
                  ? formatRelativeTime(sourcesOverview.last_sync_at)
                  : "Never"}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {sourcesOverview.failed_logs.length > 0 && (
                <Badge className="border-rose-500/30 bg-rose-500/10 text-rose-300">
                  <AlertTriangle className="mr-1 h-3 w-3" />
                  {sourcesOverview.failed_logs.length} sync error(s)
                </Badge>
              )}
              <Button
                variant="secondary"
                onClick={() => syncAllSourcesMutation.mutate()}
                disabled={syncAllSourcesMutation.isPending}
              >
                <RefreshCw
                  className={`h-3.5 w-3.5 ${syncAllSourcesMutation.isPending ? "animate-spin" : ""}`}
                />
                Sync Sources
              </Button>
              <Link
                href="/sources"
                className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-3 py-1.5 text-xs font-medium text-sky-300 hover:border-sky-500"
              >
                Manage Registry <ArrowUpRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </div>

          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
            {sourcesOverview.jobs_by_platform
              .filter((p) => p.companies_tracked > 0 || p.jobs_collected > 0 || !p.requires_api_key)
              .slice(0, 8)
              .map((plat) => (
                <div
                  key={plat.adapter_type}
                  className="rounded-lg border border-slate-800 bg-[#0b0f17] p-3 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-white">{plat.name}</span>
                    <Badge
                      className={
                        plat.health_status === "healthy"
                          ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                          : "border-rose-500/30 bg-rose-500/10 text-rose-300"
                      }
                    >
                      {plat.health_status}
                    </Badge>
                  </div>
                  <div className="mt-1.5 flex items-center justify-between text-slate-400">
                    <span>{plat.companies_tracked} co. · {plat.active_jobs} active</span>
                    <span className="font-semibold text-sky-300">{plat.jobs_collected} jobs</span>
                  </div>
                </div>
              ))}
          </div>
        </Card>
      )}
    </div>
  );
}
