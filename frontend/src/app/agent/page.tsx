"use client";

import { Suspense, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  Chrome,
  Download,
  FileCheck2,
  History,
  Link2,
  Mail,
  Play,
  Send,
  Sparkles,
  Upload,
  UserCheck,
  Wand2,
} from "lucide-react";
import {
  AgentStartResult,
  apiFetch,
  ATSReport,
  AutoApplyResult,
  InspectUrlResult,
  OrchestrateApplyResult,
  PlaywrightDiagnostics,
  TailoredResumeResult,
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

interface ProfileSummary {
  full_name: string;
  email: string;
  headline: string;
  summary: string;
  experience_years: number;
  experience_level: string;
  phone: string | null;
  location: string | null;
  github_url: string | null;
  linkedin_url: string | null;
  portfolio_url: string | null;
  resume_filename: string | null;
  has_resume_file: boolean;
  ats_report: ATSReport | null;
}

function AgentStudioContent() {
  const searchParams = useSearchParams();
  const qc = useQueryClient();
  const resumeInputRef = useRef<HTMLInputElement | null>(null);

  const initialTab =
    (searchParams.get("tab") as "discover" | "url" | "orchestrate" | "history") || "url";
  const initialUrl = searchParams.get("url") || "";

  const [tab, setTab] = useState<"discover" | "url" | "orchestrate" | "history">(initialTab);
  const [keywords, setKeywords] = useState("Python, FastAPI, AI Engineer");
  const [location, setLocation] = useState("Remote");
  const [discoveryResult, setDiscoveryResult] = useState<AgentStartResult | null>(null);

  // Orchestrated Auto-Applier Pipeline state
  const [minMatchScore, setMinMatchScore] = useState(70);
  const [maxApplications, setMaxApplications] = useState(3);
  const [runDiscoveryFirst, setRunDiscoveryFirst] = useState(false);
  const [enableEmailApply, setEnableEmailApply] = useState(true);
  const [enableFormApply, setEnableFormApply] = useState(true);
  const [submitForms, setSubmitForms] = useState(false);
  const [restrictToResumeRoles, setRestrictToResumeRoles] = useState(true);
  const [orchestrateResult, setOrchestrateResult] = useState<OrchestrateApplyResult | null>(null);

  const { data: playwrightStatus } = useQuery({
    queryKey: ["playwright-status"],
    queryFn: () => apiFetch<PlaywrightDiagnostics>("/agent/playwright-status"),
  });

  // Candidate identity & master resume state right inside Agent Studio
  const { data: profile } = useQuery({
    queryKey: ["profile"],
    queryFn: () => apiFetch<ProfileSummary>("/profile"),
  });
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [githubUrl, setGithubUrl] = useState("");
  const [linkedinUrl, setLinkedinUrl] = useState("");
  const [portfolioUrl, setPortfolioUrl] = useState("");
  const [identityNotice, setIdentityNotice] = useState<string | null>(null);

  useEffect(() => {
    if (profile) {
      setFullName(profile.full_name || "");
      setPhone(profile.phone || "");
      setGithubUrl(profile.github_url || "");
      setLinkedinUrl(profile.linkedin_url || "");
      setPortfolioUrl(profile.portfolio_url || "");
    }
  }, [profile]);

  const saveIdentityMutation = useMutation({
    mutationFn: () =>
      apiFetch<ProfileSummary>("/profile", {
        method: "PUT",
        body: JSON.stringify({
          full_name: fullName.trim() || null,
          headline: profile?.headline || "",
          summary: profile?.summary || "",
          experience_years: profile?.experience_years || 0,
          experience_level: profile?.experience_level || "entry-level",
          phone: phone.trim() || null,
          location: profile?.location || null,
          github_url: githubUrl.trim() || null,
          linkedin_url: linkedinUrl.trim() || null,
          portfolio_url: portfolioUrl.trim() || null,
        }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["profile"] });
      setIdentityNotice("Saved your name & profile links for outgoing emails and tailored resumes.");
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const uploadMasterResumeMutation = useMutation({
    mutationFn: (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("auto_fill", "true");
      return apiFetch<ProfileSummary>("/profile/resume", { method: "POST", body: fd });
    },
    onSuccess: (updated) => {
      qc.invalidateQueries({ queryKey: ["profile"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      setIdentityNotice(
        `Master resume uploaded: ${updated.resume_filename || "Resume"} (ATS ${updated.ats_report?.overall_score ?? "—"}/100).`
      );
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  // Direct URL, Tailoring & Apply state
  const [jobUrl, setJobUrl] = useState(initialUrl);
  const [customDescription, setCustomDescription] = useState("");
  const [customNotes, setCustomNotes] = useState("");
  const [inspected, setInspected] = useState<InspectUrlResult | null>(null);
  const [tailored, setTailored] = useState<TailoredResumeResult | null>(null);
  const [attachmentMode, setAttachmentMode] = useState<"tailored" | "master">("tailored");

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
          auto_tailor: true,
        }),
      }),
    onSuccess: (res) => {
      setErrorMsg(null);
      setEmailSuccess(null);
      setAutoApplyResult(null);
      setInspected(res);
      setTailored(res.tailored_resume);
      setAttachmentMode(res.has_resume_file ? "master" : res.tailored_resume ? "tailored" : "master");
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

  const tailorMutation = useMutation({
    mutationFn: () =>
      apiFetch<TailoredResumeResult>("/agent/tailor-resume", {
        method: "POST",
        body: JSON.stringify({
          url: inspected?.job.url || jobUrl.trim() || null,
          job_title: inspected?.job.title || "Target Role",
          company: inspected?.job.company || "Target Company",
          job_description: customDescription.trim() || inspected?.job.description || "",
        }),
      }),
    onSuccess: (res) => {
      setTailored(res);
      setAttachmentMode("tailored");
      setErrorMsg(null);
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

  const orchestrateMutation = useMutation({
    mutationFn: (dryRun: boolean) =>
      apiFetch<OrchestrateApplyResult>("/agent/orchestrate", {
        method: "POST",
        body: JSON.stringify({
          keywords: keywords
            .split(",")
            .map((k) => k.trim())
            .filter(Boolean),
          location: location.trim() || null,
          min_match_score: minMatchScore,
          max_applications: maxApplications,
          run_discovery: runDiscoveryFirst,
          enable_email_apply: enableEmailApply,
          enable_form_apply: enableFormApply,
          dry_run: dryRun,
          submit_forms: !dryRun && submitForms,
          restrict_to_resume_roles: restrictToResumeRoles,
        }),
      }),
    onSuccess: (res) => {
      setErrorMsg(null);
      setOrchestrateResult(res);
      qc.invalidateQueries({ queryKey: ["agent-history"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      qc.invalidateQueries({ queryKey: ["applications"] });
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const sendEmailMutation = useMutation({
    mutationFn: () => {
      const useTailored = attachResume && attachmentMode === "tailored" && tailored;
      return apiFetch<{ message: string; attached_resume: boolean; resume_filename?: string }>(
        "/agent/apply-email",
        {
          method: "POST",
          body: JSON.stringify({
            url: inspected?.job.url || jobUrl || null,
            job_title: inspected?.job.title || "Target Role",
            company: inspected?.job.company || "Hiring Company",
            recipient_email: recipientEmail.trim(),
            subject: emailSubject,
            body: emailBody,
            attach_resume: attachResume,
            custom_attachment_b64: useTailored ? tailored.tailored_file_b64 : null,
            custom_attachment_filename: useTailored ? tailored.tailored_filename : null,
          }),
        }
      );
    },
    onSuccess: (res) => {
      setErrorMsg(null);
      setEmailSuccess(
        `${res.message} ${
          res.attached_resume
            ? `(Attached: ${res.resume_filename || "Resume"})`
            : "(Text-only, no resume attached)"
        }`
      );
      qc.invalidateQueries({ queryKey: ["agent-history"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const autoApplyMutation = useMutation({
    mutationFn: (submit: boolean) => {
      const useTailored = attachmentMode === "tailored" && tailored;
      return apiFetch<AutoApplyResult>("/agent/auto-apply", {
        method: "POST",
        body: JSON.stringify({
          url: inspected?.form_plan.url || jobUrl.trim(),
          custom_answers: fieldAnswers,
          submit,
          custom_resume_b64: useTailored ? tailored.tailored_file_b64 : null,
          custom_resume_filename: useTailored ? tailored.tailored_filename : null,
        }),
      });
    },
    onSuccess: (res) => {
      setErrorMsg(null);
      setAutoApplyResult(res);
      qc.invalidateQueries({ queryKey: ["agent-history"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  function handleDownloadTailored() {
    if (!tailored) return;
    const binary = atob(tailored.tailored_file_b64);
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
    const blob = new Blob([bytes], {
      type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = tailored.tailored_filename;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white">Autonomous Agent Studio</h1>
          <p className="text-sm text-slate-400">
            Upload your master resume &amp; links once, tailor your resume to any LinkedIn/career
            JD, send personalized HR emails with attachment, or run Playwright auto-apply.
          </p>
        </div>
        <div className="flex w-full md:w-auto overflow-x-auto rounded-lg border border-slate-800 bg-[#0e1420] p-1 text-xs">
          <button
            onClick={() => setTab("url")}
            className={`shrink-0 whitespace-nowrap rounded-md px-3 py-1.5 font-medium cursor-pointer ${
              tab === "url" ? "bg-sky-500/20 text-sky-300" : "text-slate-400 hover:text-white"
            }`}
          >
            Direct URL &amp; Auto-Apply
          </button>
          <button
            onClick={() => setTab("discover")}
            className={`shrink-0 whitespace-nowrap rounded-md px-3 py-1.5 font-medium cursor-pointer ${
              tab === "discover" ? "bg-sky-500/20 text-sky-300" : "text-slate-400 hover:text-white"
            }`}
          >
            Discovery Agent
          </button>
          <button
            onClick={() => setTab("orchestrate")}
            className={`shrink-0 whitespace-nowrap rounded-md px-3 py-1.5 font-medium cursor-pointer ${
              tab === "orchestrate"
                ? "bg-violet-500/25 text-violet-200"
                : "text-slate-400 hover:text-white"
            }`}
          >
            Auto-Applier Pipeline
          </button>
          <button
            onClick={() => setTab("history")}
            className={`shrink-0 whitespace-nowrap rounded-md px-3 py-1.5 font-medium cursor-pointer ${
              tab === "history" ? "bg-sky-500/20 text-sky-300" : "text-slate-400 hover:text-white"
            }`}
          >
            Run History ({history.length})
          </button>
        </div>
      </div>

      {/* Persistent Master Resume + Candidate Links Bar right in Agent Studio */}
      <Card className="space-y-3 border-sky-500/25 bg-[#0d1422]">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <UserCheck className="h-4 w-4 text-sky-400" />
            Your Master Resume &amp; Identity Links (Used by Agent in Every Application)
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {profile?.has_resume_file ? (
              <Badge className="border-emerald-500/40 bg-emerald-500/10 text-emerald-300">
                <FileCheck2 className="mr-1 h-3.5 w-3.5" />
                {profile.resume_filename}
                {profile.ats_report ? ` · ATS ${profile.ats_report.overall_score}/100` : ""}
              </Badge>
            ) : (
              <Badge className="border-amber-500/40 bg-amber-500/10 text-amber-300">
                No Master Resume Uploaded Yet
              </Badge>
            )}
            <Button
              variant="secondary"
              className="h-8 text-xs"
              onClick={() => resumeInputRef.current?.click()}
              disabled={uploadMasterResumeMutation.isPending}
            >
              <Upload className="h-3.5 w-3.5" />
              {uploadMasterResumeMutation.isPending
                ? "Parsing Resume..."
                : profile?.has_resume_file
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
                if (f) uploadMasterResumeMutation.mutate(f);
              }}
            />
          </div>
        </div>

        <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-6">
          <Input
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            placeholder="Your Full Name"
          />
          <Input
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder="Phone (+91...)"
          />
          <Input
            value={githubUrl}
            onChange={(e) => setGithubUrl(e.target.value)}
            placeholder="GitHub URL"
          />
          <Input
            value={linkedinUrl}
            onChange={(e) => setLinkedinUrl(e.target.value)}
            placeholder="LinkedIn URL"
          />
          <Input
            value={portfolioUrl}
            onChange={(e) => setPortfolioUrl(e.target.value)}
            placeholder="Portfolio URL"
          />
          <Button
            onClick={() => saveIdentityMutation.mutate()}
            disabled={saveIdentityMutation.isPending}
            className="h-9 text-xs"
          >
            {saveIdentityMutation.isPending ? "Saving..." : "Save Identity & Links"}
          </Button>
        </div>

        {identityNotice && (
          <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-xs text-emerald-300">
            {identityNotice}
          </div>
        )}
      </Card>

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
              Paste LinkedIn Hiring Post (`lnkd.in` / `linkedin.com`) or Career Page URL
            </div>
            <div className="flex flex-col gap-2 sm:flex-row">
              <Input
                value={jobUrl}
                onChange={(e) => setJobUrl(e.target.value)}
                placeholder="https://lnkd.in/p/... or https://www.linkedin.com/jobs/view/... or https://boards.greenhouse.io/..."
              />
              <Button
                onClick={() => jobUrl.trim() && inspectMutation.mutate(jobUrl.trim())}
                disabled={inspectMutation.isPending || !jobUrl.trim()}
                className="shrink-0"
              >
                <Sparkles className="h-4 w-4" />
                {inspectMutation.isPending
                  ? "Scraping, Tailoring & Drafting..."
                  : "Analyze, Tailor & Draft"}
              </Button>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <Textarea
                rows={2}
                value={customDescription}
                onChange={(e) => setCustomDescription(e.target.value)}
                placeholder="Optional: paste extra JD text if a site requires login"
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
                        ? `Master: ${inspected.resume_filename}`
                        : "Upload Master Resume above"}
                    </Badge>
                    <a
                      href={inspected.job.apply_url || inspected.job.url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 rounded-full border border-sky-500/40 bg-sky-500/15 px-2.5 py-0.5 text-[11px] font-medium text-sky-200 hover:bg-sky-500/25"
                    >
                      Open Job Page ↗
                    </a>
                  </div>
                </div>
                {inspected.job.blocked_reason && (
                  <div className="flex items-start gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                    <span>{inspected.job.blocked_reason}</span>
                  </div>
                )}
                {inspected.job.description && (
                  <div className="rounded-lg border border-slate-800 bg-[#0b0f17] p-3 text-xs text-slate-300 whitespace-pre-line max-h-36 overflow-y-auto">
                    {inspected.job.description}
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

              {/* AI JD-Tailored Resume Card */}
              <Card className="space-y-4 border-emerald-500/30 bg-gradient-to-br from-[#0e1420] to-[#0b1b19]">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
                      <Wand2 className="h-4 w-4 text-emerald-400" />
                      AI JD-Tailored Resume (.docx)
                    </h3>
                    <p className="text-xs text-slate-400">
                      Automatically edits your headline, summary, skill priority, and experience
                      bullets to match {inspected.job.company}&apos;s JD without fabricating skills.
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {tailored && (
                      <Button
                        variant="secondary"
                        onClick={handleDownloadTailored}
                        className="h-8 text-xs"
                      >
                        <Download className="h-3.5 w-3.5" />
                        {tailored.tailored_filename}
                      </Button>
                    )}
                    <Button
                      onClick={() => tailorMutation.mutate()}
                      disabled={tailorMutation.isPending}
                      className="h-8 text-xs"
                    >
                      <Wand2 className="h-3.5 w-3.5" />
                      {tailorMutation.isPending
                        ? "Tailoring..."
                        : tailored
                          ? "Re-Tailor to JD"
                          : "Tailor Resume Now"}
                    </Button>
                  </div>
                </div>

                {tailored ? (
                  <div className="grid gap-4 lg:grid-cols-2">
                    <div className="space-y-2 rounded-lg border border-slate-800 bg-[#0b0f17] p-3 text-xs">
                      <div className="flex items-center justify-between font-semibold text-emerald-300">
                        <span>ATS Optimization Summary</span>
                        <span>
                          {tailored.ats_before.overall_score}/100 →{" "}
                          {tailored.ats_after.overall_score}/100
                        </span>
                      </div>
                      <ul className="space-y-1 text-slate-300">
                        {tailored.changes_made.map((ch, idx) => (
                          <li key={idx} className="flex items-start gap-1.5">
                            <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                            <span>{ch}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                    <div className="space-y-1.5 rounded-lg border border-slate-800 bg-[#0b0f17] p-3 text-xs max-h-44 overflow-y-auto">
                      <div className="font-semibold text-white">{tailored.tailored_headline}</div>
                      <div className="text-slate-300">{tailored.tailored_summary}</div>
                      <div className="pt-1 text-sky-300">
                        Skills: {tailored.prioritized_skills.slice(0, 12).join(", ")}
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="rounded-lg border border-dashed border-slate-700 p-4 text-xs text-slate-400">
                    Upload your Master Resume in the bar above, then click{" "}
                    <span className="font-semibold text-emerald-300">Tailor Resume Now</span> to
                    generate a JD-edited `.docx` version for this role.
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
                        Auto-detected: {inspected.job.recruiter_emails[0]}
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
                      placeholder="hr@company.com or recruiter@company.com"
                    />
                    {inspected.job.recruiter_emails.length === 0 && !recipientEmail.trim() && (
                      <p className="mt-1 text-[11px] text-amber-300/90">
                        No HR email was listed on this posting. Paste the company&apos;s hiring email above or apply via the form on the right.
                      </p>
                    )}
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
                      Tailored Application Message (includes your GitHub, LinkedIn &amp; Portfolio)
                    </label>
                    <Textarea
                      rows={9}
                      value={emailBody}
                      onChange={(e) => setEmailBody(e.target.value)}
                    />
                  </div>

                  <div className="space-y-2 rounded-lg border border-slate-800 bg-[#0b0f17] p-3 text-xs">
                    <label className="flex items-center gap-2 text-slate-200 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={attachResume}
                        onChange={(e) => setAttachResume(e.target.checked)}
                      />
                      Attach Resume File to Email
                    </label>
                    {attachResume && (
                      <div className="flex flex-wrap gap-3 pl-5">
                        <label className="flex items-center gap-1.5 text-emerald-300 cursor-pointer">
                          <input
                            type="radio"
                            name="attach_mode"
                            checked={attachmentMode === "master" || !tailored}
                            onChange={() => setAttachmentMode("master")}
                          />
                          Uploaded Master ({inspected.resume_filename || "none uploaded"})
                        </label>
                        {tailored && (
                          <label className="flex items-center gap-1.5 text-slate-300 cursor-pointer">
                            <input
                              type="radio"
                              name="attach_mode"
                              checked={attachmentMode === "tailored"}
                              onChange={() => setAttachmentMode("tailored")}
                            />
                            Optional AI DOCX ({tailored.tailored_filename})
                          </label>
                        )}
                      </div>
                    )}
                  </div>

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
                        {autoApplyResult.status === "cloud_browser_token_required" && (
                          <div className="mt-2">
                            <Link
                              href="/settings"
                              className="inline-flex items-center gap-1 rounded-md bg-amber-500/20 px-2.5 py-1 font-semibold text-amber-200 hover:bg-amber-500/30"
                            >
                              Open Settings &amp; Keys → Add Browserless Token
                            </Link>
                          </div>
                        )}
                        {!autoApplyResult.executed && autoApplyResult.url && (
                          <div className="mt-2">
                            <a
                              href={autoApplyResult.url}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 rounded-md bg-white/10 px-2.5 py-1 font-semibold text-white hover:bg-white/20"
                            >
                              Open Target Page Directly ↗
                            </a>
                          </div>
                        )}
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
                    </div>
                  )}
                </Card>
              </div>
            </>
          )}
        </div>
      )}

      {tab === "orchestrate" && (
        <div className="space-y-4">
          <Card className="space-y-4 border-violet-500/30 bg-gradient-to-br from-[#0e1420] to-[#151029]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-sm font-semibold text-white">
                <Sparkles className="h-4 w-4 text-violet-400" />
                Orchestrated Auto Job Applier Pipeline
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {playwrightStatus && (
                  <Badge
                    className={
                      playwrightStatus.ready
                        ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                        : "border-amber-500/30 bg-amber-500/10 text-amber-300"
                    }
                  >
                    Playwright: {playwrightStatus.ready ? playwrightStatus.mode : "Needs Browserless Key"}
                  </Badge>
                )}
                <Badge className="border-violet-500/30 bg-violet-500/10 text-violet-300">
                  Match → Tailor DOCX → HR Email + Career Form
                </Badge>
              </div>
            </div>
            {playwrightStatus && !playwrightStatus.ready && (
              <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-2.5 text-xs text-amber-200">
                {playwrightStatus.message}{" "}
                <Link href="/settings" className="underline text-white">
                  Configure in Settings &amp; Keys →
                </Link>
              </div>
            )}
            <p className="text-xs text-slate-400">
              Coordinates live job discovery, per-JD resume tailoring, HR email outreach via Brevo,
              and career page auto-fill via Playwright across your top unapplied matches.
            </p>

            <div className="grid gap-3 sm:grid-cols-4">
              <div>
                <label className="mb-1 block text-[11px] text-slate-400">
                  Min Match Score ({minMatchScore}%)
                </label>
                <Input
                  type="number"
                  min={0}
                  max={100}
                  value={minMatchScore}
                  onChange={(e) => setMinMatchScore(Number(e.target.value) || 0)}
                />
              </div>
              <div>
                <label className="mb-1 block text-[11px] text-slate-400">
                  Max Jobs Per Run (1–5)
                </label>
                <Input
                  type="number"
                  min={1}
                  max={5}
                  value={maxApplications}
                  onChange={(e) =>
                    setMaxApplications(Math.min(5, Math.max(1, Number(e.target.value) || 1)))
                  }
                />
              </div>
              <Input
                className="sm:col-span-2 self-end"
                value={keywords}
                onChange={(e) => setKeywords(e.target.value)}
                placeholder="Keywords (if running live discovery first)"
              />
            </div>

            <div className="flex flex-wrap gap-4 text-xs text-slate-300">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={runDiscoveryFirst}
                  onChange={(e) => setRunDiscoveryFirst(e.target.checked)}
                />
                Crawl live sources before applying
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={enableEmailApply}
                  onChange={(e) => setEnableEmailApply(e.target.checked)}
                />
                Send HR outreach email when recruiter email found
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={enableFormApply}
                  onChange={(e) => setEnableFormApply(e.target.checked)}
                />
                Fill career page form (Playwright)
              </label>
              <label className="flex items-center gap-2 text-emerald-300 cursor-pointer">
                <input
                  type="checkbox"
                  checked={restrictToResumeRoles}
                  onChange={(e) => setRestrictToResumeRoles(e.target.checked)}
                />
                Only apply to roles listed on my resume (&ge;70% match)
              </label>
              <label className="flex items-center gap-2 text-amber-300 cursor-pointer">
                <input
                  type="checkbox"
                  checked={submitForms}
                  onChange={(e) => setSubmitForms(e.target.checked)}
                />
                Auto-click Submit on live career forms
              </label>
            </div>

            <div className="flex flex-wrap gap-2.5">
              <Button
                variant="secondary"
                onClick={() => orchestrateMutation.mutate(true)}
                disabled={orchestrateMutation.isPending}
              >
                <Wand2 className="h-4 w-4" />
                {orchestrateMutation.isPending ? "Running Pipeline..." : "Preview Plan (Dry Run)"}
              </Button>
              <Button
                onClick={() => orchestrateMutation.mutate(false)}
                disabled={orchestrateMutation.isPending}
                className="bg-violet-600 hover:bg-violet-500"
              >
                <Send className="h-4 w-4" />
                {orchestrateMutation.isPending
                  ? "Orchestrating Applications..."
                  : "Launch Live Auto-Apply"}
              </Button>
            </div>
          </Card>

          {orchestrateResult && (
            <Card className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="text-sm font-semibold text-white">{orchestrateResult.summary}</div>
                <Badge className="border-emerald-500/30 bg-emerald-500/10 text-emerald-300">
                  {orchestrateResult.mode}
                </Badge>
              </div>
              {orchestrateResult.discovery_summary && (
                <div className="rounded-lg border border-sky-500/30 bg-sky-500/10 p-3 text-xs text-sky-200">
                  {orchestrateResult.discovery_summary}
                </div>
              )}
              {orchestrateResult.resume_roles_detected &&
                orchestrateResult.resume_roles_detected.length > 0 && (
                  <div className="text-xs text-slate-300">
                    Resume roles enforced:{" "}
                    <span className="font-semibold text-emerald-300">
                      {orchestrateResult.resume_roles_detected.join(" · ")}
                    </span>
                  </div>
                )}
              {orchestrateResult.skipped_role_mismatch &&
                orchestrateResult.skipped_role_mismatch.length > 0 && (
                  <div className="rounded-lg border border-slate-800 bg-[#0b0f17] p-2.5 text-[11px] text-slate-400">
                    Skipped off-resume roles ({orchestrateResult.skipped_role_mismatch.length}):{" "}
                    {orchestrateResult.skipped_role_mismatch
                      .slice(0, 4)
                      .map((s) => `${s.title} @ ${s.company}`)
                      .join(" · ")}
                  </div>
                )}
              {orchestrateResult.items.length === 0 ? (
                <div className="rounded-lg border border-dashed border-slate-700 p-4 text-xs text-slate-400">
                  No unapplied active jobs matched ≥ {minMatchScore}%. Lower the threshold, enable
                  &ldquo;Crawl live sources before applying&rdquo;, or run Discovery Agent first.
                </div>
              ) : (
                <div className="space-y-3">
                  {orchestrateResult.items.map((item) => (
                    <div
                      key={item.job_id}
                      className="rounded-lg border border-slate-800 bg-[#0b0f17] p-3.5 text-xs space-y-2.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="min-w-0">
                          <div className="text-sm font-semibold text-white break-words">
                            {item.title}{" "}
                            <span className="font-normal text-slate-400">@ {item.company}</span>
                          </div>
                          <div className="text-[11px] text-slate-400">
                            {Math.round(item.match_score)}% match ·{" "}
                            <a
                              href={item.apply_url}
                              target="_blank"
                              rel="noreferrer"
                              className="text-sky-400 hover:underline break-all"
                            >
                              {item.apply_url}
                            </a>
                          </div>
                        </div>
                        <div className="flex flex-wrap gap-1.5">
                          <Badge>Email: {item.email_status}</Badge>
                          <Badge>Form: {item.form_status}</Badge>
                        </div>
                      </div>

                      <div className="grid gap-1.5 sm:grid-cols-2 lg:grid-cols-5">
                        {item.steps.map((st, idx) => (
                          <div
                            key={idx}
                            className="rounded border border-slate-800 bg-[#0e1420] p-2 text-[11px]"
                          >
                            <div className="flex items-center justify-between font-semibold uppercase text-slate-300">
                              <span>{st.stage.replace("_", " ")}</span>
                              <span
                                className={
                                  st.status === "done"
                                    ? "text-emerald-400"
                                    : st.status === "failed"
                                      ? "text-rose-400"
                                      : "text-sky-400"
                                }
                              >
                                {st.status}
                              </span>
                            </div>
                            <div className="mt-1 text-slate-400 line-clamp-2">{st.detail}</div>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </Card>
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
