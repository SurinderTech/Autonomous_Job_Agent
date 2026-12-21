"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  Check,
  CheckCircle2,
  FileSearch,
  Sparkles,
  Upload,
} from "lucide-react";
import { API_BASE, ATSReport } from "@/lib/api";

interface PreviewScanResult {
  filename: string;
  extracted_chars: number;
  preview_lines: string[];
  ats_report: ATSReport;
}

const SAMPLE_RESUME_TEXT = `AARAV SHARMA
Senior Full-Stack & AI Engineer · Remote · https://linkedin.com/in/aarav · https://github.com/aarav

SUMMARY
Full-stack software engineer with 4+ years building Python, FastAPI, Next.js, and PostgreSQL automation platforms.

EXPERIENCE
Senior Software Engineer — FinScale Labs (2023 - Present)
- Architected async FastAPI microservices handling 1.2M daily requests with 99.95% uptime.
- Reduced SQL query latency by 42% using PostgreSQL indexing and Redis caching.
- Shipped automated Playwright QA workflows cutting manual release checks by 65%.

Software Engineer — CloudOps Studio (2021 - 2023)
- Built React and TypeScript dashboards with real-time telemetry for 18,000+ active users.
- Containerized Python workers on Docker and Kubernetes, cutting CI deploy time by 35%.

EDUCATION
B.Tech in Computer Science — NIT Delhi (2017 - 2021)

SKILLS
Python, FastAPI, TypeScript, React, Next.js, PostgreSQL, Redis, Docker, Kubernetes, Playwright, AWS`;

const INITIAL_PREVIEW: PreviewScanResult = {
  filename: "Sample_Resume_ATS.pdf",
  extracted_chars: SAMPLE_RESUME_TEXT.length,
  preview_lines: SAMPLE_RESUME_TEXT.split("\n").slice(0, 6),
  ats_report: {
    overall_score: 91,
    verdict: "ATS Ready · Strong",
    word_count: 132,
    bullet_count: 4,
    metric_count: 5,
    breakdown: {
      formatting_readability: { score: 17, max: 20 },
      contact_and_links: { score: 15, max: 15 },
      sections_completeness: { score: 18, max: 20 },
      impact_metrics: { score: 23, max: 25 },
      keyword_density: { score: 18, max: 20 },
    },
    present_sections: ["summary", "experience", "education", "skills"],
    missing_sections: ["projects"],
    detected_skills: ["Python", "FastAPI", "TypeScript", "React", "Next.js", "PostgreSQL", "Docker", "Playwright"],
    jd_match_score: null,
    matched_keywords: [],
    missing_keywords: [],
    issues: [],
    recommendations: [
      "Add a concise Projects or Open Source section to capture keyword depth.",
      "Include target-role JD keywords to unlock 1-click tailored DOCX export.",
    ],
    tailoring_tips: [
      "Quantify impact across 4+ experience bullets with latency, revenue, or scale percentages.",
      "Keep clean single-column headings so ATS parsers map every role cleanly.",
    ],
    analyzed_at: "",
  },
};

export function ResumeScannerSection({ isAuthenticated }: { isAuthenticated: boolean }) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [scanResult, setScanResult] = useState<PreviewScanResult>(INITIAL_PREVIEW);
  const [isScanning, setIsScanning] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const [targetRole, setTargetRole] = useState("");
  const [targetJd, setTargetJd] = useState("");
  const [showJd, setShowJd] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const runPreviewScan = async (payload: { file?: File; resumeText?: string }) => {
    setIsScanning(true);
    setErrorMsg(null);
    try {
      const fd = new FormData();
      if (payload.file) {
        fd.append("file", payload.file);
      } else if (payload.resumeText) {
        fd.append("resume_text", payload.resumeText);
      }
      if (targetRole.trim()) fd.append("target_job_title", targetRole.trim());
      if (targetJd.trim()) fd.append("target_job_description", targetJd.trim());

      const res = await fetch(`${API_BASE}/profile/ats-preview`, {
        method: "POST",
        body: fd,
      });
      if (!res.ok) {
        let msg = `Scan failed (${res.status})`;
        try {
          const d = await res.json();
          if (d?.detail) msg = String(d.detail);
        } catch {
          // ignore
        }
        throw new Error(msg);
      }
      const data = (await res.json()) as PreviewScanResult;
      setScanResult(data);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not scan resume.");
    } finally {
      setIsScanning(false);
    }
  };

  const report = scanResult.ats_report;

  return (
    <section
      id="resume-scan"
      className="relative border-t border-slate-200/80 bg-gradient-to-b from-white via-slate-50/70 to-white py-16 sm:py-20 text-slate-900 overflow-hidden"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <div className="inline-flex items-center gap-2 rounded-full border border-violet-200 bg-violet-50 px-3.5 py-1 text-xs font-semibold text-violet-700">
            <FileSearch className="h-3.5 w-3.5" />
            Live ATS Resume Scanner · Instant Audit
          </div>
          <h2 className="mt-3 text-3xl font-bold tracking-tight text-[#14181f] sm:text-4xl">
            Scan your resume before you apply
          </h2>
          <p className="mt-2.5 text-sm text-slate-600">
            Drop your PDF or DOCX resume to test ATS formatting, section completeness, quantified
            impact, and skill extraction — no sign-up required.
          </p>
        </div>

        <div className="mt-10 sm:mt-12 grid items-center gap-8 sm:gap-10 lg:grid-cols-[0.95fr_1.05fr]">
          {/* Left: Circular Glowing Orbital Resume Scanner Showcase */}
          <div className="flex justify-center min-w-0">
            <div className="relative flex aspect-square w-full max-w-[340px] sm:max-w-[430px] items-center justify-center rounded-full bg-[#1b202c] p-4 sm:p-8 shadow-2xl shadow-violet-950/20 overflow-hidden">
              {/* Ambient purple diagonal rays & glow matching reference */}
              <div
                className="pointer-events-none absolute inset-0"
                style={{
                  background:
                    "radial-gradient(circle at 82% 28%, rgba(139, 92, 246, 0.55), transparent 52%), radial-gradient(circle at 20% 85%, rgba(56, 189, 248, 0.16), transparent 45%)",
                }}
              />
              <div className="pointer-events-none absolute -right-12 top-1/3 h-px w-80 -rotate-[22deg] bg-gradient-to-r from-transparent via-violet-400/50 to-transparent" />
              <div className="pointer-events-none absolute -left-8 bottom-1/4 h-px w-96 -rotate-[22deg] bg-gradient-to-r from-transparent via-purple-400/35 to-transparent" />

              {/* Layered dark backdrop card */}
              <div className="relative z-10 w-[84%] sm:w-[74%] max-w-[300px]">
                <div className="absolute -inset-2.5 sm:-inset-3 rounded-2xl border border-white/10 bg-slate-900/55 backdrop-blur-md" />

                {/* White Resume Document Card */}
                <div className="relative rounded-xl bg-white p-3 sm:p-4 text-[10px] text-slate-700 shadow-2xl overflow-hidden">
                  {/* Animated sweeping ATS laser line */}
                  <div
                    className={`pointer-events-none absolute inset-x-0 h-10 bg-gradient-to-b from-transparent via-violet-500/20 to-emerald-400/25 border-b border-emerald-400/70 transition-opacity ${
                      isScanning ? "opacity-100" : "opacity-80"
                    }`}
                    style={{ animation: "atsScanBeam 3.2s ease-in-out infinite" }}
                  />

                  {/* Top-right emerald verified badge */}
                  <div className="absolute -right-2 -top-2 flex h-14 w-14 items-center justify-center rounded-full bg-emerald-100 shadow-lg ring-4 ring-white/90">
                    <div className="flex h-9 w-9 items-center justify-center rounded-full bg-emerald-500 text-white shadow-sm">
                      {isScanning ? (
                        <Sparkles className="h-4 w-4 animate-spin" />
                      ) : (
                        <Check className="h-5 w-5 stroke-[3]" />
                      )}
                    </div>
                  </div>

                  {/* Resume Mockup Header */}
                  <div className="pr-10">
                    <div className="truncate text-[12px] font-extrabold tracking-tight text-slate-900">
                      {scanResult.preview_lines[0] || "CANDIDATE RESUME"}
                    </div>
                    <div className="mt-0.5 truncate text-[8.5px] text-slate-500">
                      {scanResult.filename} · {report.word_count} words · {report.bullet_count} bullets
                    </div>
                  </div>

                  <div className="mt-2.5 sm:mt-3 grid grid-cols-[1.15fr_0.85fr] gap-2 sm:gap-3 border-t border-slate-100 pt-2 sm:pt-2.5">
                    <div className="min-w-0 space-y-2">
                      <div>
                        <div className="text-[7.5px] font-bold uppercase tracking-wider text-slate-400">
                          Summary
                        </div>
                        <p className="mt-0.5 line-clamp-3 text-[8.5px] leading-relaxed text-slate-600">
                          {scanResult.preview_lines.slice(1, 4).join(" ") ||
                            "Structured engineering summary with measurable systems delivery."}
                        </p>
                      </div>
                      <div>
                        <div className="text-[7.5px] font-bold uppercase tracking-wider text-slate-400">
                          Parsed Sections
                        </div>
                        <div className="mt-1 space-y-1">
                          {["experience", "skills", "education", "summary"].map((sec) => {
                            const ok = report.present_sections.includes(sec);
                            return (
                              <div key={sec} className="flex items-center gap-1 text-[8.5px]">
                                <span
                                  className={`h-1.5 w-1.5 rounded-full ${
                                    ok ? "bg-emerald-500" : "bg-amber-400"
                                  }`}
                                />
                                <span className="capitalize text-slate-700">{sec}</span>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    </div>

                    <div className="space-y-2 border-l border-slate-100 pl-2.5">
                      <div>
                        <div className="text-[7.5px] font-bold uppercase tracking-wider text-slate-400">
                          ATS Score
                        </div>
                        <div className="mt-0.5 text-lg font-black text-violet-700">
                          {Math.round(report.overall_score)}
                          <span className="text-[9px] font-semibold text-slate-400">/100</span>
                        </div>
                      </div>
                      <div>
                        <div className="text-[7.5px] font-bold uppercase tracking-wider text-slate-400">
                          Metrics
                        </div>
                        <div className="mt-0.5 text-[9px] font-semibold text-emerald-700">
                          {report.metric_count} quantified hits
                        </div>
                      </div>
                      <div>
                        <div className="text-[7.5px] font-bold uppercase tracking-wider text-slate-400">
                          Tech Stack
                        </div>
                        <div className="mt-1 flex flex-wrap gap-1">
                          {report.detected_skills.slice(0, 6).map((sk) => (
                            <span
                              key={sk}
                              className="rounded border border-slate-200 bg-slate-50 px-1 py-0.5 text-[7.5px] font-medium text-slate-700"
                            >
                              {sk}
                            </span>
                          ))}
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Right: Interactive Resume Dropzone & Live Breakdown */}
          <div className="min-w-0 space-y-4">
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setIsDragging(true);
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={(e) => {
                e.preventDefault();
                setIsDragging(false);
                const f = e.dataTransfer.files?.[0];
                if (f) runPreviewScan({ file: f });
              }}
              className={`rounded-2xl border-2 border-dashed p-4 sm:p-5 transition ${
                isDragging
                  ? "border-violet-500 bg-violet-50/70"
                  : "border-slate-300 bg-white hover:border-violet-400"
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex min-w-0 items-center gap-3">
                  <div className="flex h-10 w-10 sm:h-11 sm:w-11 shrink-0 items-center justify-center rounded-xl bg-violet-100 text-violet-700">
                    <Upload className="h-5 w-5" />
                  </div>
                  <div className="min-w-0">
                    <div className="text-sm font-semibold text-slate-900">
                      Drop your resume here (PDF, DOCX, or TXT)
                    </div>
                    <div className="text-xs text-slate-500">
                      Stateless instant scan up to 3 MB · Zero data stored until you sign up
                    </div>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => inputRef.current?.click()}
                    disabled={isScanning}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-violet-600 to-purple-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm hover:from-violet-700 hover:to-purple-700 cursor-pointer disabled:opacity-60"
                  >
                    <Upload className="h-3.5 w-3.5" />
                    {isScanning ? "Scanning..." : "Scan File"}
                  </button>
                  <button
                    type="button"
                    onClick={() => runPreviewScan({ resumeText: SAMPLE_RESUME_TEXT })}
                    disabled={isScanning}
                    className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100 cursor-pointer"
                  >
                    Try Sample
                  </button>
                </div>
                <input
                  ref={inputRef}
                  type="file"
                  accept=".pdf,.docx,.txt,.md,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) runPreviewScan({ file: f });
                  }}
                />
              </div>

              <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-2.5 text-xs">
                <button
                  type="button"
                  onClick={() => setShowJd((v) => !v)}
                  className="font-medium text-violet-700 hover:underline cursor-pointer"
                >
                  {showJd ? "Hide target job matcher" : "+ Compare against a target role or JD (optional)"}
                </button>
                <span className="text-[11px] text-slate-400">{scanResult.filename}</span>
              </div>

              {showJd && (
                <div className="mt-3 grid gap-2">
                  <input
                    value={targetRole}
                    onChange={(e) => setTargetRole(e.target.value)}
                    placeholder="Target role (e.g. Backend Python Engineer)"
                    className="w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-800"
                  />
                  <textarea
                    rows={3}
                    value={targetJd}
                    onChange={(e) => setTargetJd(e.target.value)}
                    placeholder="Paste job description keywords to compute JD keyword match..."
                    className="w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-800"
                  />
                </div>
              )}

              {errorMsg && (
                <div className="mt-3 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
                  {errorMsg}
                </div>
              )}
            </div>

            {/* Live ATS Report Card */}
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="text-xs font-medium text-slate-500">ATS Readiness Verdict</div>
                  <div className="text-lg font-bold text-[#14181f]">{report.verdict}</div>
                </div>
                <div className="flex items-center gap-2">
                  {report.jd_match_score !== null && report.jd_match_score !== undefined && (
                    <span className="rounded-full border border-sky-200 bg-sky-50 px-3 py-1 text-xs font-semibold text-sky-700">
                      JD Match: {Math.round(report.jd_match_score)}%
                    </span>
                  )}
                  <span className="rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-sm font-bold text-emerald-700">
                    {Math.round(report.overall_score)}/100
                  </span>
                </div>
              </div>

              {/* 5 Breakdown Bars */}
              <div className="grid gap-2.5 sm:grid-cols-2">
                {Object.entries(report.breakdown).map(([key, bucket]) => {
                  const pct = Math.min(100, Math.round((bucket.score / bucket.max) * 100));
                  return (
                    <div key={key} className="space-y-1">
                      <div className="flex justify-between text-[11px] font-medium text-slate-600">
                        <span className="capitalize">{key.replace(/_/g, " ")}</span>
                        <span>
                          {bucket.score}/{bucket.max}
                        </span>
                      </div>
                      <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                        <div
                          className="h-full rounded-full bg-gradient-to-r from-violet-600 to-emerald-500"
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>

              {/* Detected Skills */}
              {report.detected_skills.length > 0 && (
                <div>
                  <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                    Detected Skills ({report.detected_skills.length})
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {report.detected_skills.slice(0, 12).map((sk) => (
                      <span
                        key={sk}
                        className="rounded-md border border-violet-200 bg-violet-50 px-2 py-0.5 text-[11px] font-medium text-violet-800"
                      >
                        {sk}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {/* Top Recommendations */}
              {report.recommendations.length > 0 && (
                <div className="space-y-1 border-t border-slate-100 pt-3">
                  {report.recommendations.slice(0, 2).map((rec, i) => (
                    <div key={i} className="flex items-start gap-2 text-xs text-slate-600">
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
                      <span>{rec}</span>
                    </div>
                  ))}
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                <Link
                  href={isAuthenticated ? "/agent" : "/login?mode=register"}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-[#14181f] px-4 py-2.5 text-xs font-semibold text-white hover:bg-slate-800"
                >
                  Save Resume &amp; Match 14 Job Sources
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
                <Link
                  href={isAuthenticated ? "/profile" : "/login"}
                  className="text-xs font-semibold text-violet-700 hover:underline"
                >
                  Open full ATS &amp; Auto-Apply Studio →
                </Link>
              </div>
            </div>
          </div>
        </div>
      </div>

      <style jsx>{`
        @keyframes atsScanBeam {
          0%,
          100% {
            transform: translateY(-10px);
          }
          50% {
            transform: translateY(230px);
          }
        }
      `}</style>
    </section>
  );
}
