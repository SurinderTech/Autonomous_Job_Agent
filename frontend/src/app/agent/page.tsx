"use client";

import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  Chrome,
  History,
  Link2,
  Mail,
  Play,
  Send,
  Sparkles,
} from "lucide-react";
import {
  AgentStartResult,
  apiFetch,
  AutoApplyResult,
  InspectUrlResult,
} from "@/lib/api";
import { Badge, Button, Card, Input, Textarea } from "@/components/ui";
import { formatRelativeTime } from "@/lib/utils";

interface AgentHistoryItem {
  id: string;
  action_type: string;
  target_url: string | null;
  job_title: string | null;
  company: string | null;
  recipient_email: string | null;
  status: string;
  summary: string;
  steps: Record<string, unknown>[];
  has_screenshot: boolean;
  created_at: string;
}

function AgentStudioContent() {
  const searchParams = useSearchParams();
  const qc = useQueryClient();

  const initialTab = (searchParams.get("tab") as "discover" | "url" | "history") || "url";
  const initialUrl = searchParams.get("url") || "";

  const [tab, setTab] = useState<"discover" | "url" | "history">(initialTab);
  const [keywords, setKeywords] = useState("Python, FastAPI, AI Engineer");
  const [location, setLocation] = useState("Remote");
  const [discoveryResult, setDiscoveryResult] = useState<AgentStartResult | null>(null);

  const [jobUrl, setJobUrl] = useState(initialUrl);
  const [customDescription, setCustomDescription] = useState("");
  const [customNotes, setCustomNotes] = useState("");
  const [inspected, setInspected] = useState<InspectUrlResult | null>(null);

  // Email apply fields
  const [recipientEmail, setRecipientEmail] = useState("");
  const [emailSubject, setEmailSubject] = useState("");
  const [emailBody, setEmailBody] = useState("");
  const [attachResume, setAttachResume] = useState(true);
  const [emailSuccess, setEmailSuccess] = useState<string | null>(null);

  // Playwright auto-apply fields
  const [fieldAnswers, setFieldAnswers] = useState<Record<string, string>>({});
  const [autoApplyResult, setAutoApplyResult] = useState<AutoApplyResult | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const { data: history = [] } = useQuery({
    queryKey: ["agent-history"],
    queryFn: () => apiFetch<AgentHistoryItem[]>("/agent/history"),
  });

  const inspectMutation = useMutation({
    mutationFn: (urlToInspect: string) =>
      apiFetch<InspectUrlResult>("/agent/inspect-url", {
        method: "POST",
        body: JSON.stringify({
          url: urlToInspect,
          custom_description: customDescription.trim() || null,
          custom_notes: customNotes,
        }),
      }),
    onSuccess: (res) => {
      setErrorMsg(null);
      setEmailSuccess(null);
      setAutoApplyResult(null);
      setInspected(res);
      setEmailSubject(res.email_draft.subject);
      setEmailBody(res.email_draft.body);
      setRecipientEmail(res.job.recruiter_emails[0] || "");
      const initialAnswers: Record<string, string> = {};
      for (const f of res.form_plan.fields) {
        if (f.type !== "file") initialAnswers[f.key] = f.value || "";
      }
      setFieldAnswers(initialAnswers);
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  useEffect(() => {
    if (initialUrl && !inspected && !inspectMutation.isPending) {
      setJobUrl(initialUrl);
      setTab("url");
      inspectMutation.mutate(initialUrl);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialUrl]);

  const startAgentMutation = useMutation({
    mutationFn: () =>
      apiFetch<AgentStartResult>("/agent/start", {
        method: "POST",
        body: JSON.stringify({
          keywords: keywords
            .split(",")
            .map((k) => k.trim())
            .filter(Boolean),
          location: location.trim() || null,
        }),
      }),
    onSuccess: (res) => {
      setErrorMsg(null);
      setDiscoveryResult(res);
      qc.invalidateQueries({ queryKey: ["agent-history"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      qc.invalidateQueries({ queryKey: ["jobs"] });
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const sendEmailMutation = useMutation({
    mutationFn: () =>
      apiFetch<{ message: string; attached_resume: boolean }>("/agent/apply-email", {
        method: "POST",
        body: JSON.stringify({
          url: inspected?.job.url || jobUrl || null,
          job_title: inspected?.job.title || "Target Role",
          company: inspected?.job.company || "Hiring Company",
          recipient_email: recipientEmail.trim(),
          subject: emailSubject,
          body: emailBody,
          attach_resume: attachResume,
        }),
      }),
    onSuccess: (res) => {
      setErrorMsg(null);
      setEmailSuccess(
        `${res.message} ${res.attached_resume ? "(Resume file attached)" : "(Text-only, no binary resume uploaded)"}`
      );
      qc.invalidateQueries({ queryKey: ["agent-history"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const autoApplyMutation = useMutation({
    mutationFn: (submit: boolean) =>
      apiFetch<AutoApplyResult>("/agent/auto-apply", {
        method: "POST",
        body: JSON.stringify({
          url: inspected?.form_plan.url || jobUrl.trim(),
          custom_answers: fieldAnswers,
          submit,
        }),
      }),
    onSuccess: (res) => {
      setErrorMsg(null);
      setAutoApplyResult(res);
      qc.invalidateQueries({ queryKey: ["agent-history"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white">Autonomous Agent Studio</h1>
          <p className="text-sm text-slate-400">
            Start autonomous job discovery, apply directly to any LinkedIn or career URL by email
            with your resume attached, or run step-by-step Playwright form filling.
          </p>
        </div>
        <div className="flex rounded-lg border border-slate-800 bg-[#0e1420] p-1 text-xs">
          <button
            onClick={() => setTab("url")}
            className={`rounded-md px-3 py-1.5 font-medium cursor-pointer ${
              tab === "url" ? "bg-sky-500/20 text-sky-300" : "text-slate-400 hover:text-white"
            }`}
          >
            Direct URL &amp; Auto-Apply
          </button>
          <button
            onClick={() => setTab("discover")}
            className={`rounded-md px-3 py-1.5 font-medium cursor-pointer ${
              tab === "discover" ? "bg-sky-500/20 text-sky-300" : "text-slate-400 hover:text-white"
            }`}
          >
            Discovery Agent
          </button>
          <button
            onClick={() => setTab("history")}
            className={`rounded-md px-3 py-1.5 font-medium cursor-pointer ${
              tab === "history" ? "bg-sky-500/20 text-sky-300" : "text-slate-400 hover:text-white"
            }`}
          >
            Run History ({history.length})
          </button>
        </div>
      </div>

      {errorMsg && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-300">
          {errorMsg}
        </div>
      )}

      {tab === "discover" && (
        <Card className="space-y-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <Bot className="h-4 w-4 text-sky-400" />
            Launch Autonomous Job Discovery
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <Input
              className="sm:col-span-2"
              value={keywords}
              onChange={(e) => setKeywords(e.target.value)}
              placeholder="Roles or skills (e.g. Python, FastAPI, Backend)"
            />
            <Input
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              placeholder="Preferred location"
            />
          </div>
          <Button
            onClick={() => startAgentMutation.mutate()}
            disabled={startAgentMutation.isPending}
          >
            <Play className="h-4 w-4" />
            {startAgentMutation.isPending ? "Running Discovery Pipeline..." : "Start Agent Now"}
          </Button>

          {discoveryResult && (
            <div className="space-y-4 border-t border-slate-800 pt-4">
              <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-200">
                {discoveryResult.summary}
              </div>
              <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                {discoveryResult.steps.map((st) => (
                  <div
                    key={st.step}
                    className="rounded-lg border border-slate-800 bg-[#0b0f17] p-3 text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between font-semibold text-white">
                      <span>
                        {st.step}. {st.source}
                      </span>
                      <Badge>{st.status}</Badge>
                    </div>
                    <div className="text-slate-400">
                      Fetched {st.jobs_fetched} · Created {st.jobs_created} · Deduped{" "}
                      {st.jobs_deduplicated}
                    </div>
                  </div>
                ))}
              </div>
              {discoveryResult.top_matches.length > 0 && (
                <div className="space-y-2">
                  <div className="text-xs font-semibold text-white">Top Matched Roles Found</div>
                  {discoveryResult.top_matches.map((m) => (
                    <div
                      key={m.job_id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-[#0b0f17] p-3 text-xs"
                    >
                      <div>
                        <div className="font-semibold text-white">{m.title}</div>
                        <div className="text-slate-400">
                          {m.company} · {m.location || "Remote/Unspecified"} · {m.overall_score}%
                          match
                        </div>
                      </div>
                      <Button
                        variant="secondary"
                        onClick={() => {
                          setJobUrl(m.apply_url);
                          setTab("url");
                          inspectMutation.mutate(m.apply_url);
                        }}
                      >
                        Inspect &amp; Apply
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </Card>
      )}

      {tab === "url" && (
        <div className="space-y-6">
          <Card className="space-y-3">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <Link2 className="h-4 w-4 text-violet-400" />
              Paste LinkedIn Job Post or Career Page URL
            </div>
            <div className="flex flex-col gap-2 sm:flex-row">
              <Input
                value={jobUrl}
                onChange={(e) => setJobUrl(e.target.value)}
                placeholder="https://www.linkedin.com/jobs/view/... or https://boards.greenhouse.io/..."
              />
              <Button
                onClick={() => jobUrl.trim() && inspectMutation.mutate(jobUrl.trim())}
                disabled={inspectMutation.isPending || !jobUrl.trim()}
                className="shrink-0"
              >
                <Sparkles className="h-4 w-4" />
                {inspectMutation.isPending ? "Inspecting..." : "Analyze & Prepare"}
              </Button>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <Textarea
                rows={2}
                value={customDescription}
                onChange={(e) => setCustomDescription(e.target.value)}
                placeholder="Optional: paste job description if LinkedIn/site requires login"
              />
              <Textarea
                rows={2}
                value={customNotes}
                onChange={(e) => setCustomNotes(e.target.value)}
                placeholder="Optional: highlight specific project or availability for the cover email"
              />
            </div>
          </Card>

          {inspected && (
            <>
              {/* Scraped Job & ATS Summary */}
              <Card className="space-y-3">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h2 className="text-lg font-bold text-white">{inspected.job.title}</h2>
                    <div className="text-xs text-slate-400">
                      {inspected.job.company} ·{" "}
                      {inspected.job.location || "Location unspecified"} · Platform:{" "}
                      <span className="text-sky-300">{inspected.form_plan.platform}</span>
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {inspected.ats_analysis && (
                      <Badge className="border-emerald-500/40 bg-emerald-500/15 text-emerald-300">
                        ATS Score: {inspected.ats_analysis.overall_score}/100
                        {inspected.ats_analysis.jd_match_score !== null &&
                        inspected.ats_analysis.jd_match_score !== undefined
                          ? ` · JD Fit ${inspected.ats_analysis.jd_match_score}%`
                          : ""}
                      </Badge>
                    )}
                    <Badge>
                      {inspected.has_resume_file
                        ? `Resume ready: ${inspected.resume_filename}`
                        : "No PDF/DOCX uploaded yet"}
                    </Badge>
                  </div>
                </div>
                {inspected.job.blocked_reason && (
                  <div className="flex items-start gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                    <span>{inspected.job.blocked_reason}</span>
                  </div>
                )}
                {inspected.job.extracted_skills.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {inspected.job.extracted_skills.slice(0, 14).map((sk) => (
                      <Badge key={sk}>{sk}</Badge>
                    ))}
                  </div>
                )}
              </Card>

              <div className="grid gap-6 lg:grid-cols-2">
                {/* Panel A: Email with Attached Resume */}
                <Card className="space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
                      <Mail className="h-4 w-4 text-sky-400" />
                      Apply by Email (with Resume Attached)
                    </h3>
                    {inspected.job.recruiter_emails.length > 0 && (
                      <Badge className="border-emerald-500/30 bg-emerald-500/10 text-emerald-300">
                        Found {inspected.job.recruiter_emails.length} email(s)
                      </Badge>
                    )}
                  </div>
                  <div>
                    <label className="mb-1 block text-xs text-slate-400">
                      Hiring / Recruiter Email
                    </label>
                    <Input
                      type="email"
                      value={recipientEmail}
                      onChange={(e) => setRecipientEmail(e.target.value)}
                      placeholder="careers@company.com or recruiter@company.com"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs text-slate-400">Email Subject</label>
                    <Input
                      value={emailSubject}
                      onChange={(e) => setEmailSubject(e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs text-slate-400">
                      Tailored Application Message
                    </label>
                    <Textarea
                      rows={9}
                      value={emailBody}
                      onChange={(e) => setEmailBody(e.target.value)}
                    />
                  </div>
                  <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={attachResume}
                      onChange={(e) => setAttachResume(e.target.checked)}
                    />
                    Attach uploaded resume ({inspected.resume_filename || "none uploaded yet"})
                  </label>
                  <Button
                    onClick={() => sendEmailMutation.mutate()}
                    disabled={sendEmailMutation.isPending || !recipientEmail.trim()}
                  >
                    <Send className="h-4 w-4" />
                    {sendEmailMutation.isPending
                      ? "Sending via Brevo..."
                      : "Send Email with Resume"}
                  </Button>
                  {emailSuccess && (
                    <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-200">
                      {emailSuccess}
                    </div>
                  )}
                </Card>

                {/* Panel B: Step-by-Step Playwright Auto-Apply */}
                <Card className="space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
                      <Chrome className="h-4 w-4 text-violet-400" />
                      Step-by-Step Playwright Auto-Apply
                    </h3>
                    <Badge>{inspected.form_plan.platform}</Badge>
                  </div>
                  <p className="text-xs text-slate-400">
                    Review &amp; edit detected form values below, then execute step-by-step in
                    Chromium via Playwright.
                  </p>

                  <div className="max-h-72 space-y-2 overflow-y-auto pr-1">
                    {inspected.form_plan.fields.map((f) => (
                      <div key={f.key} className="space-y-1">
                        <label className="block text-[11px] text-slate-400">
                          {f.label}{" "}
                          <span className="font-mono text-slate-500">({f.selector})</span>
                        </label>
                        {f.type === "file" ? (
                          <div className="rounded-lg border border-slate-800 bg-[#0b0f17] px-3 py-2 text-xs text-sky-300">
                            File upload: {inspected.resume_filename || f.value}
                          </div>
                        ) : (
                          <Input
                            value={fieldAnswers[f.key] ?? ""}
                            onChange={(e) =>
                              setFieldAnswers((prev) => ({ ...prev, [f.key]: e.target.value }))
                            }
                          />
                        )}
                      </div>
                    ))}
                  </div>

                  <div className="flex flex-wrap gap-2 pt-1">
                    <Button
                      variant="secondary"
                      onClick={() => autoApplyMutation.mutate(false)}
                      disabled={autoApplyMutation.isPending}
                    >
                      <Play className="h-4 w-4" />
                      {autoApplyMutation.isPending ? "Running Steps..." : "Run Step-by-Step Preview"}
                    </Button>
                    <Button
                      onClick={() => autoApplyMutation.mutate(true)}
                      disabled={autoApplyMutation.isPending}
                      className="bg-violet-600 hover:bg-violet-500"
                    >
                      <Bot className="h-4 w-4" />
                      Auto-Fill &amp; Submit
                    </Button>
                  </div>

                  {autoApplyResult && (
                    <div className="space-y-3 border-t border-slate-800 pt-3">
                      <div
                        className={`rounded-lg border p-3 text-xs ${
                          autoApplyResult.executed
                            ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-200"
                            : "border-amber-500/30 bg-amber-500/10 text-amber-200"
                        }`}
                      >
                        <div className="font-semibold">Status: {autoApplyResult.status}</div>
                        <div className="mt-1">{autoApplyResult.message}</div>
                      </div>
                      <div className="space-y-1.5">
                        {autoApplyResult.steps.map((st, idx) => (
                          <div
                            key={idx}
                            className="flex items-center justify-between rounded-md border border-slate-800 bg-[#0b0f17] px-3 py-1.5 text-xs"
                          >
                            <span className="text-slate-200">
                              Step {st.step}: {st.label || st.action || st.detail}
                            </span>
                            <Badge>{st.status}</Badge>
                          </div>
                        ))}
                      </div>
                      {autoApplyResult.screenshot_b64 && (
                        <div>
                          <div className="mb-1 text-xs font-semibold text-white">
                            Playwright Browser Screenshot
                          </div>
                          {/* eslint-disable-next-line @next/next/no-img-element */}
                          <img
                            src={`data:image/png;base64,${autoApplyResult.screenshot_b64}`}
                            alt="Playwright auto-apply preview"
                            className="w-full rounded-lg border border-slate-700"
                          />
                        </div>
                      )}
                    </div>
                  )}
                </Card>
              </div>
            </>
          )}
        </div>
      )}

      {tab === "history" && (
        <Card className="space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <History className="h-4 w-4 text-sky-400" />
            Autonomous Agent Execution History
          </div>
          {history.length === 0 ? (
            <div className="text-xs text-slate-400">No actions recorded yet.</div>
          ) : (
            <div className="space-y-2.5">
              {history.map((item) => (
                <div
                  key={item.id}
                  className="rounded-lg border border-slate-800 bg-[#0b0f17] p-3 text-xs space-y-1"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <CheckCircle2 className="h-3.5 w-3.5 text-sky-400" />
                      <span className="font-semibold uppercase text-white">
                        {item.action_type.replace("_", " ")}
                      </span>
                      {item.job_title && (
                        <span className="text-slate-300">
                          — {item.job_title} ({item.company})
                        </span>
                      )}
                    </div>
                    <Badge>{item.status}</Badge>
                  </div>
                  <div className="text-slate-300">{item.summary}</div>
                  <div className="text-[11px] text-slate-500">
                    {formatRelativeTime(item.created_at)}
                    {item.target_url ? ` · ${item.target_url}` : ""}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}
    </div>
  );
}

export default function AgentStudioPage() {
  return (
    <Suspense fallback={<div className="text-sm text-slate-400">Loading Agent Studio...</div>}>
      <AgentStudioContent />
    </Suspense>
  );
}
