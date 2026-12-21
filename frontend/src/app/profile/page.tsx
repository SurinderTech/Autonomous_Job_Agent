"use client";

import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileText,
  Gauge,
  Plus,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
import { API_BASE, apiFetch, ATSReport, getAuthToken } from "@/lib/api";
import { Badge, Button, Card, Input, Textarea } from "@/components/ui";

interface Skill {
  id: string;
  name: string;
  category: string;
  proficiency: string;
  years_used: number;
}

interface ProfileData {
  headline: string;
  summary: string;
  experience_years: number;
  experience_level: string;
  phone: string | null;
  location: string | null;
  portfolio_url: string | null;
  github_url: string | null;
  linkedin_url: string | null;
  resume_filename: string | null;
  has_resume_file: boolean;
  resume_text: string;
  ats_report: ATSReport | null;
  skills: Skill[];
}

export default function ProfilePage() {
  const qc = useQueryClient();
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const { data: profile, isLoading } = useQuery({
    queryKey: ["profile"],
    queryFn: () => apiFetch<ProfileData>("/profile"),
  });

  const [headline, setHeadline] = useState("");
  const [summary, setSummary] = useState("");
  const [expYears, setExpYears] = useState("0");
  const [expLevel, setExpLevel] = useState("entry-level");
  const [phone, setPhone] = useState("");
  const [location, setLocation] = useState("");
  const [portfolioUrl, setPortfolioUrl] = useState("");
  const [githubUrl, setGithubUrl] = useState("");
  const [linkedinUrl, setLinkedinUrl] = useState("");
  const [resumeText, setResumeText] = useState("");
  const [autoFill, setAutoFill] = useState(true);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [newSkill, setNewSkill] = useState("");
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [errorNotice, setErrorNotice] = useState<string | null>(null);

  // ATS Target Job Tester state
  const [targetTitle, setTargetTitle] = useState("");
  const [targetUrl, setTargetUrl] = useState("");
  const [targetDesc, setTargetDesc] = useState("");
  const [atsReport, setAtsReport] = useState<ATSReport | null>(null);

  useEffect(() => {
    if (profile) {
      setHeadline(profile.headline || "");
      setSummary(profile.summary || "");
      setExpYears(String(profile.experience_years ?? 0));
      setExpLevel(profile.experience_level || "entry-level");
      setPhone(profile.phone || "");
      setLocation(profile.location || "");
      setPortfolioUrl(profile.portfolio_url || "");
      setGithubUrl(profile.github_url || "");
      setLinkedinUrl(profile.linkedin_url || "");
      setResumeText(profile.resume_text || "");
      if (profile.ats_report) {
        setAtsReport(profile.ats_report);
      }
    }
  }, [profile]);

  const updateProfileMutation = useMutation({
    mutationFn: () =>
      apiFetch<ProfileData>("/profile", {
        method: "PUT",
        body: JSON.stringify({
          headline,
          summary,
          experience_years: Number(expYears) || 0,
          experience_level: expLevel,
          phone: phone || null,
          location: location || null,
          portfolio_url: portfolioUrl || null,
          github_url: githubUrl || null,
          linkedin_url: linkedinUrl || null,
        }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["profile"] });
      setErrorNotice(null);
      setSavedNotice("Career profile saved.");
    },
    onError: (err: Error) => setErrorNotice(err.message),
  });

  const uploadResumeMutation = useMutation({
    mutationFn: (fileOverride?: File | null) => {
      const fd = new FormData();
      const fileToSend = fileOverride ?? selectedFile;
      if (fileToSend) {
        fd.append("file", fileToSend);
      } else {
        fd.append("resume_text", resumeText);
      }
      fd.append("auto_fill", String(autoFill));
      return apiFetch<ProfileData>("/profile/resume", { method: "POST", body: fd });
    },
    onSuccess: (updated) => {
      setSelectedFile(null);
      qc.invalidateQueries({ queryKey: ["profile"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      if (updated.ats_report) setAtsReport(updated.ats_report);
      setErrorNotice(null);
      setSavedNotice(
        updated.resume_filename
          ? `Uploaded & parsed ${updated.resume_filename} (ATS audit updated).`
          : "Resume analyzed & ATS audit updated."
      );
    },
    onError: (err: Error) => setErrorNotice(err.message),
  });

  const atsAnalyzeMutation = useMutation({
    mutationFn: () =>
      apiFetch<ATSReport>("/profile/ats/analyze", {
        method: "POST",
        body: JSON.stringify({
          resume_text: resumeText || undefined,
          target_job_title: targetTitle.trim() || null,
          target_job_url: targetUrl.trim() || null,
          target_job_description: targetDesc.trim() || null,
        }),
      }),
    onSuccess: (report) => {
      setAtsReport(report);
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      setErrorNotice(null);
      setSavedNotice(`ATS test complete: ${report.overall_score}/100 (${report.verdict}).`);
    },
    onError: (err: Error) => setErrorNotice(err.message),
  });

  const addSkillMutation = useMutation({
    mutationFn: (name: string) =>
      apiFetch("/preferences/skills", {
        method: "POST",
        body: JSON.stringify({ name, proficiency: "intermediate", category: "technical" }),
      }),
    onSuccess: () => {
      setNewSkill("");
      qc.invalidateQueries({ queryKey: ["profile"] });
    },
  });

  const deleteSkillMutation = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/preferences/skills/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["profile"] }),
  });

  async function handleDownloadResume() {
    const token = getAuthToken();
    const res = await fetch(`${API_BASE}/profile/resume/download`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) return;
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = profile?.resume_filename || "resume.pdf";
    a.click();
    URL.revokeObjectURL(url);
  }

  if (isLoading) return <div className="text-sm text-slate-400">Loading Resume &amp; ATS Lab...</div>;

  const activeAts = atsReport || profile?.ats_report || null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Resume Upload, Profile &amp; ATS Testing Lab</h1>
        <p className="text-sm text-slate-400">
          Upload your PDF or DOCX resume to auto-populate skills, attach it to AI outreach emails &amp;
          Playwright auto-apply, and run real ATS scoring against any target job.
        </p>
      </div>

      {savedNotice && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2 text-xs text-emerald-300">
          {savedNotice}
        </div>
      )}
      {errorNotice && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-2 text-xs text-rose-300">
          {errorNotice}
        </div>
      )}

      {/* Top Row: Resume Upload + ATS Scorecard */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-white">
              <Upload className="h-4 w-4 text-sky-400" />
              Resume File Upload (PDF / DOCX / TXT)
            </h2>
            {profile?.has_resume_file && (
              <Button variant="secondary" onClick={handleDownloadResume} className="h-8 text-xs">
                <Download className="h-3.5 w-3.5" />
                {profile.resume_filename || "Download"}
              </Button>
            )}
          </div>

          <div
            onClick={() => fileInputRef.current?.click()}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              const f = e.dataTransfer.files?.[0];
              if (f) {
                setSelectedFile(f);
                uploadResumeMutation.mutate(f);
              }
            }}
            className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-700 bg-[#0b0f17] px-4 py-7 text-center transition hover:border-sky-500/70"
          >
            <FileText className="h-8 w-8 text-sky-400" />
            <div className="mt-2 text-sm font-medium text-white">
              {selectedFile
                ? selectedFile.name
                : profile?.resume_filename
                  ? `Current file: ${profile.resume_filename} (click or drop to replace)`
                  : "Drop your PDF, DOCX, or TXT resume here or click to browse"}
            </div>
            <div className="mt-1 text-xs text-slate-400">
              Max 5 MB · Extracted cleanly for ATS scoring, email attachments &amp; auto-apply
            </div>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.docx,.txt,.md,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0] || null;
                setSelectedFile(f);
                if (f) uploadResumeMutation.mutate(f);
              }}
            />
          </div>

          <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={autoFill}
              onChange={(e) => setAutoFill(e.target.checked)}
              className="rounded border-slate-600 bg-[#0b0f17]"
            />
            Auto-extract skills, links, headline &amp; summary from uploaded resume
          </label>

          <div>
            <div className="mb-1 flex items-center justify-between text-xs text-slate-400">
              <span>Extracted / Editable Resume Text</span>
              <span>{resumeText ? `${resumeText.split(/\s+/).filter(Boolean).length} words` : "Empty"}</span>
            </div>
            <Textarea
              rows={6}
              value={resumeText}
              onChange={(e) => setResumeText(e.target.value)}
              placeholder="Upload a PDF/DOCX above or paste resume content..."
            />
          </div>

          <div className="flex flex-wrap gap-2">
            <Button
              onClick={() => uploadResumeMutation.mutate(null)}
              disabled={uploadResumeMutation.isPending}
            >
              {uploadResumeMutation.isPending ? "Parsing & Auditing..." : "Save & Audit Resume"}
            </Button>
          </div>
        </Card>

        {/* ATS Readiness + Target JD Analyzer */}
        <Card className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-white">
              <Gauge className="h-4 w-4 text-emerald-400" />
              ATS Compatibility &amp; Readiness Lab
            </h2>
            {activeAts && (
              <Badge
                className={
                  activeAts.overall_score >= 75
                    ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                    : activeAts.overall_score >= 55
                      ? "border-amber-500/40 bg-amber-500/15 text-amber-300"
                      : "border-rose-500/40 bg-rose-500/15 text-rose-300"
                }
              >
                {activeAts.overall_score}/100 · {activeAts.verdict}
              </Badge>
            )}
          </div>

          {activeAts ? (
            <div className="space-y-3">
              <div className="grid grid-cols-3 gap-2 text-center text-xs">
                <div className="rounded-lg border border-slate-800 bg-[#0b0f17] p-2">
                  <div className="text-slate-400">Words</div>
                  <div className="font-bold text-white">{activeAts.word_count}</div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-[#0b0f17] p-2">
                  <div className="text-slate-400">Bullets</div>
                  <div className="font-bold text-white">{activeAts.bullet_count}</div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-[#0b0f17] p-2">
                  <div className="text-slate-400">Metrics</div>
                  <div className="font-bold text-white">{activeAts.metric_count}</div>
                </div>
              </div>

              <div className="space-y-2">
                {Object.entries(activeAts.breakdown).map(([key, item]) => {
                  const pct = Math.round((item.score / item.max) * 100);
                  return (
                    <div key={key} className="space-y-1 text-xs">
                      <div className="flex justify-between text-slate-300">
                        <span className="capitalize">{key.replace(/_/g, " ")}</span>
                        <span>
                          {item.score}/{item.max}
                        </span>
                      </div>
                      <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                        <div
                          className="h-full rounded-full bg-sky-400"
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>

              {activeAts.jd_match_score !== null && activeAts.jd_match_score !== undefined && (
                <div className="rounded-lg border border-violet-500/30 bg-violet-500/10 p-3 text-xs space-y-2">
                  <div className="flex items-center justify-between font-semibold text-violet-200">
                    <span>Target Job Keyword Match ({activeAts.target_job_title || "Role"})</span>
                    <span>{activeAts.jd_match_score}%</span>
                  </div>
                  {activeAts.matched_keywords.length > 0 && (
                    <div className="flex flex-wrap gap-1">
                      {activeAts.matched_keywords.map((k) => (
                        <Badge key={k} className="border-emerald-500/30 bg-emerald-500/10 text-emerald-300">
                          ✓ {k}
                        </Badge>
                      ))}
                    </div>
                  )}
                  {activeAts.missing_keywords.length > 0 && (
                    <div className="flex flex-wrap gap-1">
                      {activeAts.missing_keywords.map((k) => (
                        <Badge key={k} className="border-rose-500/30 bg-rose-500/10 text-rose-300">
                          Missing: {k}
                        </Badge>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {activeAts.issues.length > 0 && (
                <div className="space-y-1 text-xs text-amber-300">
                  {activeAts.issues.map((iss, i) => (
                    <div key={i} className="flex items-start gap-1.5">
                      <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                      <span>{iss}</span>
                    </div>
                  ))}
                </div>
              )}

              {activeAts.tailoring_tips.length > 0 && (
                <div className="space-y-1 text-xs text-slate-300">
                  <div className="font-semibold text-white">Actionable ATS Improvements</div>
                  {activeAts.tailoring_tips.map((tip, i) => (
                    <div key={i} className="flex items-start gap-1.5">
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                      <span>{tip}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="rounded-lg border border-dashed border-slate-700 p-6 text-center text-xs text-slate-400">
              Upload your resume on the left to unlock your ATS Readiness Score, section check, and
              quantified impact audit.
            </div>
          )}

          {/* Target Job ATS Comparison */}
          <div className="border-t border-slate-800 pt-4 space-y-2.5">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-white">
              <Sparkles className="h-3.5 w-3.5 text-violet-400" />
              Test ATS Compatibility Against a Specific Job
            </div>
            <div className="grid gap-2 sm:grid-cols-2">
              <Input
                value={targetTitle}
                onChange={(e) => setTargetTitle(e.target.value)}
                placeholder="Target job title (optional)"
              />
              <Input
                value={targetUrl}
                onChange={(e) => setTargetUrl(e.target.value)}
                placeholder="Or paste job URL (optional)"
              />
            </div>
            <Textarea
              rows={3}
              value={targetDesc}
              onChange={(e) => setTargetDesc(e.target.value)}
              placeholder="Paste target job description to test keyword gap & ATS match..."
            />
            <Button
              variant="secondary"
              onClick={() => atsAnalyzeMutation.mutate()}
              disabled={atsAnalyzeMutation.isPending}
            >
              {atsAnalyzeMutation.isPending ? "Running ATS Test..." : "Run ATS Compatibility Test"}
            </Button>
          </div>
        </Card>
      </div>

      {/* Bottom Row: Career Profile + Skills */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="space-y-4">
          <h2 className="text-sm font-semibold text-white">Career Profile &amp; Auto-Apply Contact Info</h2>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Headline</label>
            <Input
              value={headline}
              onChange={(e) => setHeadline(e.target.value)}
              placeholder="Full-Stack & AI Backend Engineer"
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs text-slate-400">Phone (for Auto-Apply)</label>
              <Input
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="+91 9876543210"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Location / City</label>
              <Input
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                placeholder="Bengaluru, India"
              />
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs text-slate-400">Years of Experience</label>
              <Input
                type="number"
                step="0.5"
                value={expYears}
                onChange={(e) => setExpYears(e.target.value)}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Level</label>
              <select
                value={expLevel}
                onChange={(e) => setExpLevel(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-[#0b0f17] px-3 py-2 text-sm text-slate-200"
              >
                <option value="entry-level">Entry-level / Fresher</option>
                <option value="junior">Junior (1-3 yrs)</option>
                <option value="mid">Mid-level (3-5 yrs)</option>
                <option value="senior">Senior (5+ yrs)</option>
              </select>
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Summary</label>
            <Textarea
              rows={3}
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              placeholder="Python, FastAPI, React, PostgreSQL, AI agent development..."
            />
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs text-slate-400">LinkedIn URL</label>
              <Input
                value={linkedinUrl}
                onChange={(e) => setLinkedinUrl(e.target.value)}
                placeholder="https://linkedin.com/in/..."
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">GitHub URL</label>
              <Input
                value={githubUrl}
                onChange={(e) => setGithubUrl(e.target.value)}
                placeholder="https://github.com/..."
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Portfolio URL</label>
              <Input
                value={portfolioUrl}
                onChange={(e) => setPortfolioUrl(e.target.value)}
                placeholder="https://..."
              />
            </div>
          </div>
          <Button
            onClick={() => updateProfileMutation.mutate()}
            disabled={updateProfileMutation.isPending}
          >
            Save Profile
          </Button>
        </Card>

        <Card className="space-y-4">
          <h2 className="text-sm font-semibold text-white">Verified Skills ({profile?.skills.length || 0})</h2>
          <div className="flex gap-2">
            <Input
              value={newSkill}
              onChange={(e) => setNewSkill(e.target.value)}
              placeholder="Add skill (e.g. Python, FastAPI, PostgreSQL)"
            />
            <Button
              onClick={() => newSkill.trim() && addSkillMutation.mutate(newSkill.trim())}
              disabled={addSkillMutation.isPending}
            >
              <Plus className="h-4 w-4" /> Add
            </Button>
          </div>
          <div className="flex flex-wrap gap-2">
            {(profile?.skills || []).map((skill) => (
              <Badge key={skill.id} className="gap-1.5 py-1">
                {skill.name}
                <button
                  onClick={() => deleteSkillMutation.mutate(skill.id)}
                  className="text-slate-400 hover:text-rose-400 cursor-pointer"
                  title="Remove skill"
                >
                  <Trash2 className="h-3 w-3" />
                </button>
              </Badge>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
