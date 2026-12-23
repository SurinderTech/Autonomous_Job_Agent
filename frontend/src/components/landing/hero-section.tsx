"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowDown,
  ArrowRight,
  BellRing,
  CheckCircle2,
  Compass,
  FileCheck2,
  Radar,
  Send,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

const LIVE_LOGS = [
  {
    time: "09:12:04",
    tag: "DISCOVER",
    text: "Found 42 fresh openings matching your target roles & skills",
    tone: "text-sky-600 bg-sky-50 border-sky-200",
  },
  {
    time: "09:12:06",
    tag: "CLEAN",
    text: "Removed 11 reposts and expired links to keep your feed clean",
    tone: "text-violet-600 bg-violet-50 border-violet-200",
  },
  {
    time: "09:12:07",
    tag: "FILTER",
    text: "Separated Remote jobs from Nearby Onsite roles within 30 km",
    tone: "text-amber-700 bg-amber-50 border-amber-200",
  },
  {
    time: "09:12:10",
    tag: "MATCH",
    text: "92% profile fit · Software Engineer (AI & Full-Stack)",
    tone: "text-emerald-700 bg-emerald-50 border-emerald-200",
  },
  {
    time: "09:12:12",
    tag: "APPLIED",
    text: "Tailored resume, sent application & delivered confirmation to your inbox",
    tone: "text-fuchsia-700 bg-fuchsia-50 border-fuchsia-200",
  },
];

const METRICS = [
  { value: "Remote + Local", label: "Dual-Pane Job Feed" },
  { value: "10x", label: "Faster Applications" },
  { value: "100%", label: "Tailored Resume Per Role" },
  { value: "Instant", label: "ATS Score & Feedback" },
  { value: "24/7", label: "Autonomous Job Monitoring" },
];

const MARQUEE_PLATFORMS = [
  "Remote Worldwide Roles",
  "Nearby Onsite & Hybrid Jobs",
  "Instant Resume ATS Audit",
  "Role-Tailored Cover Emails",
  "1-Click Career Page Apply",
  "Direct Company Hiring Boards",
  "Smart Distance Radius Filter",
  "Verified Match Scores",
  "Zero Duplicate Listings",
  "Quiet-Hours Alert Controls",
  "Live Application Receipts",
  "Portfolio & LinkedIn Sync",
];

export function HeroSection({ isAuthenticated }: { isAuthenticated: boolean }) {
  const [activeLogIndex, setActiveLogIndex] = useState(3);
  const [matchPct, setMatchPct] = useState(92);

  useEffect(() => {
    const id = setInterval(() => {
      setActiveLogIndex((prev) => {
        const next = (prev + 1) % LIVE_LOGS.length;
        setMatchPct(next === 3 ? 92 : next === 4 ? 95 : 89);
        return next;
      });
    }, 2600);
    return () => clearInterval(id);
  }, []);

  return (
    <section id="top" className="relative bg-white text-slate-900 overflow-x-clip">
      {/* Background grid & pastel ambient glows */}
      <div className="pointer-events-none absolute inset-0 bg-grid-light" />
      <div className="pointer-events-none absolute -top-28 -left-24 h-96 w-96 rounded-full bg-amber-200/35 blur-3xl" />
      <div className="pointer-events-none absolute top-16 right-0 h-[28rem] w-[28rem] rounded-full bg-violet-300/30 blur-3xl" />
      <div className="pointer-events-none absolute bottom-12 right-24 h-72 w-72 rounded-full bg-emerald-200/25 blur-3xl" />

      {/* Decorative subtle accents */}
      <div className="pointer-events-none absolute bottom-32 left-10 hidden h-16 w-16 rounded-2xl border border-slate-300/60 rotate-12 lg:block" />
      <div className="pointer-events-none absolute top-14 right-14 hidden h-24 w-24 rounded-full border border-dashed border-violet-300/70 lg:block" />

      <div className="relative mx-auto max-w-7xl px-4 pt-8 pb-14 sm:px-6 lg:px-8 lg:pt-20 lg:pb-20">
        <div className="grid items-center gap-10 lg:grid-cols-[1.06fr_1fr] lg:gap-10">
          {/* Left column: Headline, Subtitle, CTAs */}
          <div className="min-w-0 space-y-5 sm:space-y-6">
            <div className="inline-flex items-center gap-2 rounded-full border border-violet-200 bg-violet-50/90 px-3.5 py-1.5 text-xs font-semibold text-violet-700 shadow-xs">
              <span className="h-2 w-2 rounded-full bg-violet-600 animate-pulse" />
              Find · Tailor · Apply · Get Hired
            </div>

            <h1 className="text-3xl font-bold tracking-tight leading-[1.08] text-[#14181f] sm:text-5xl lg:text-6xl">
              <span className="bg-gradient-to-r from-violet-600 via-purple-600 to-fuchsia-600 bg-clip-text text-transparent">
                Land Interviews
              </span>
              <br />
              While Your AI Applies
            </h1>

            <p className="max-w-xl text-sm leading-relaxed text-slate-600 sm:text-lg">
              Upload your resume once. Your personal career agent finds verified remote and nearby
              onsite roles, boosts your ATS match score, tailors every email &amp; resume, and
              submits applications while you prepare for interviews.
            </p>

            <div className="flex flex-col sm:flex-row sm:flex-wrap items-stretch sm:items-center gap-3 pt-1">
              <Link
                href={isAuthenticated ? "/dashboard" : "/login?mode=register"}
                className="inline-flex h-12 items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-purple-600 px-6 text-sm font-semibold text-white shadow-lg shadow-violet-500/30 transition hover:from-violet-700 hover:to-purple-700"
              >
                <Sparkles className="h-4 w-4" />
                {isAuthenticated ? "Open Your Dashboard" : "Start Your Agent Free"}
                <ArrowRight className="h-4 w-4" />
              </Link>
              <a
                href="#resume-scan"
                className="inline-flex h-12 items-center justify-center gap-2 rounded-xl border border-slate-300 bg-white px-5 text-sm font-semibold text-slate-800 transition hover:border-violet-400 hover:bg-violet-50/40"
              >
                Scan Resume Free
                <ArrowDown className="h-4 w-4 text-violet-600" />
              </a>
            </div>

            <div className="flex flex-wrap items-center gap-x-6 gap-y-2 pt-1 text-xs font-medium text-slate-500">
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                Instant Resume ATS Check
              </span>
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck className="h-4 w-4 text-violet-600" />
                Remote &amp; Nearby City Filter
              </span>
              <span className="inline-flex items-center gap-1.5">
                <BellRing className="h-4 w-4 text-sky-600" />
                Email &amp; WhatsApp Job Alerts
              </span>
            </div>
          </div>

          {/* Right column: Live Career Agent Preview Window */}
          <div className="relative mx-auto w-full min-w-0 max-w-lg lg:max-w-none">
            {/* Floating badge top-left */}
            <div className="animate-float-bob absolute -top-4 left-2 z-20 hidden items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50/95 px-3.5 py-1.5 text-xs font-semibold text-emerald-800 shadow-lg sm:inline-flex">
              <span className="h-2 w-2 rounded-full bg-emerald-500" />
              24/7 Career Agent · Remote &amp; Nearby Jobs
            </div>

            {/* Main window card */}
            <div className="relative rounded-2xl sm:rounded-3xl border border-slate-200/90 bg-white shadow-2xl shadow-slate-900/10 overflow-hidden">
              {/* Window bar */}
              <div className="flex items-center justify-between gap-2 border-b border-slate-100 bg-slate-50/90 px-3 sm:px-4 py-3">
                <div className="flex items-center gap-1.5 shrink-0">
                  <span className="h-2.5 w-2.5 rounded-full bg-rose-400" />
                  <span className="h-2.5 w-2.5 rounded-full bg-amber-400" />
                  <span className="h-2.5 w-2.5 rounded-full bg-emerald-400" />
                </div>
                <span className="truncate rounded-full border border-violet-200 bg-violet-50 px-2.5 sm:px-3 py-0.5 text-[10px] sm:text-[11px] font-semibold text-violet-700">
                  Personal Job Autopilot
                </span>
                <span className="hidden sm:inline text-[11px] font-medium text-emerald-600">
                  Active
                </span>
              </div>

              {/* Activity feed */}
              <div className="space-y-2.5 p-4 sm:p-5">
                <div className="flex items-center justify-between text-xs text-slate-500 pb-1">
                  <span className="font-semibold text-slate-700 flex items-center gap-1.5">
                    <Radar className="h-3.5 w-3.5 text-violet-600" />
                    Live Agent Activity
                  </span>
                  <span className="inline-flex items-center gap-1 text-emerald-600 font-medium">
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 animate-ping" />
                    Working for you
                  </span>
                </div>

                {LIVE_LOGS.map((entry, idx) => {
                  const isActive = idx === activeLogIndex;
                  return (
                    <div
                      key={entry.tag}
                      className={`flex items-start gap-2.5 rounded-xl border px-3 py-2.5 text-xs transition-all duration-300 ${
                        isActive
                          ? "border-violet-300 bg-violet-50/70 shadow-sm scale-[1.01]"
                          : "border-slate-100 bg-slate-50/60 opacity-80"
                      }`}
                    >
                      <span className="font-mono text-[11px] text-slate-400 pt-0.5 shrink-0">
                        {entry.time}
                      </span>
                      <span
                        className={`rounded-md border px-1.5 py-0.5 text-[10px] font-bold tracking-wide shrink-0 ${entry.tone}`}
                      >
                        {entry.tag}
                      </span>
                      <span className="text-slate-700 leading-snug">{entry.text}</span>
                    </div>
                  );
                })}

                {/* Value strip inside card */}
                <div className="grid grid-cols-1 gap-2 pt-2 sm:grid-cols-3">
                  <div className="rounded-xl border border-slate-100 bg-slate-50 px-3 py-2 text-center">
                    <div className="flex items-center justify-center gap-1 text-[11px] text-slate-500">
                      <Compass className="h-3 w-3 text-sky-600" />
                      Targeting
                    </div>
                    <div className="mt-0.5 text-xs sm:text-sm font-bold text-slate-900">
                      Remote + Nearby
                    </div>
                  </div>
                  <div className="rounded-xl border border-slate-100 bg-slate-50 px-3 py-2 text-center">
                    <div className="flex items-center justify-center gap-1 text-[11px] text-slate-500">
                      <FileCheck2 className="h-3 w-3 text-amber-600" />
                      Resume Fit
                    </div>
                    <div className="mt-0.5 text-xs sm:text-sm font-bold text-slate-900">
                      Role Tailored
                    </div>
                  </div>
                  <div className="rounded-xl border border-slate-100 bg-slate-50 px-3 py-2 text-center">
                    <div className="flex items-center justify-center gap-1 text-[11px] text-slate-500">
                      <Send className="h-3 w-3 text-violet-600" />
                      Delivery
                    </div>
                    <div className="mt-0.5 text-xs sm:text-sm font-bold text-slate-900">
                      Inbox Receipt
                    </div>
                  </div>
                </div>
              </div>

              {/* Footer buttons inside window */}
              <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-2.5 sm:gap-3 border-t border-slate-100 bg-slate-50/70 px-4 sm:px-5 py-3">
                <a
                  href="#modes"
                  className="inline-flex flex-1 items-center justify-center rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:border-slate-300"
                >
                  See How It Helps
                </a>
                <Link
                  href={isAuthenticated ? "/dashboard" : "/login?mode=register"}
                  className="inline-flex flex-1 items-center justify-center rounded-lg bg-gradient-to-r from-violet-600 to-purple-600 px-3 py-2 text-xs font-semibold text-white hover:from-violet-700 hover:to-purple-700"
                >
                  {isAuthenticated ? "Open Command Center" : "Get Started Free"}
                </Link>
              </div>
            </div>

            {/* Floating AI Match Pill bottom-left */}
            <div className="animate-float-bob absolute -bottom-5 -left-2 z-20 hidden items-center gap-3 rounded-2xl border border-slate-200 bg-white/95 px-4 py-2.5 shadow-xl sm:flex">
              <div className="flex h-11 w-11 items-center justify-center rounded-full border-2 border-emerald-500 bg-emerald-50 text-xs font-bold text-emerald-700">
                {matchPct}%
              </div>
              <div>
                <div className="text-xs font-bold text-slate-900">Strong Profile Match</div>
                <div className="text-[11px] text-slate-500">
                  Ready for 1-click apply
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Hero Bottom Value Strip */}
        <div className="mt-16 border-t border-slate-200/80 pt-8">
          <div className="mb-4 text-[11px] font-bold uppercase tracking-widest text-slate-400">
            Built For Modern Job Seekers
          </div>
          <div className="grid grid-cols-2 gap-x-8 gap-y-6 md:grid-cols-5">
            {METRICS.map((m) => (
              <div key={m.label}>
                <div className="text-2xl sm:text-3xl font-bold tracking-tight text-[#14181f] leading-none">
                  {m.value}
                </div>
                <div className="mt-1.5 text-xs font-medium text-slate-500">{m.label}</div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Candidate Benefits Marquee */}
      <div className="border-y border-slate-200/80 bg-slate-50/70 py-4 overflow-hidden">
        <div className="animate-marquee gap-4 px-4">
          {[...MARQUEE_PLATFORMS, ...MARQUEE_PLATFORMS].map((item, idx) => (
            <span
              key={`${item}-${idx}`}
              className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-4 py-1.5 text-xs font-semibold text-slate-600 shadow-2xs shrink-0"
            >
              <span className="h-1.5 w-1.5 rounded-full bg-violet-500" />
              {item}
            </span>
          ))}
        </div>
      </div>
    </section>
  );
}
