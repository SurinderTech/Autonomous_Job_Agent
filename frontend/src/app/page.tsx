"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Activity, ArrowRight, ChevronDown, Github, LayoutDashboard, Menu, X } from "lucide-react";
import { getAuthToken } from "@/lib/api";
import { HeroSection } from "@/components/landing/hero-section";
import { ResumeScannerSection } from "@/components/landing/resume-scanner";
import { ScrollWalkthrough } from "@/components/landing/scroll-walkthrough";
import { StickyFlipDeck } from "@/components/landing/sticky-flip-deck";

const FAQS = [
  {
    q: "How does Autonomous_Job_Agent avoid missing roles or spamming my inbox?",
    a: "Hourly Vercel Schedules and Celery Beat poll ATS boards and global feeds automatically. Every job goes through 3-layer deduplication, hard deterministic filters, and a minimum match threshold with quiet hours, daily rate limits, and expired-job removal.",
  },
  {
    q: "Which job boards and search engines are supported?",
    a: "14 adapters total including 11 zero-API-key sources: Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Recruitee, Personio, Remotive, RemoteOK, Arbeitnow, and RSS feeds — plus optional Adzuna, Jooble, and Firecrawl v2.",
  },
  {
    q: "Where is my data stored?",
    a: "Everything runs self-hosted on your own PostgreSQL 16 database and Redis broker. Your credentials and API keys remain server-side in .env and are never exposed to NEXT_PUBLIC_* frontend variables.",
  },
  {
    q: "What happens if an AI provider is unavailable or a posting contains prompt injection?",
    a: "Job descriptions are sanitized with BeautifulSoup and isolated inside <untrusted_job_data> boundaries. If an LLM provider errors or times out, the engine automatically falls back to deterministic weighted scoring.",
  },
];

export default function LandingPage() {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [openFaq, setOpenFaq] = useState<number | null>(0);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  useEffect(() => {
    setIsAuthenticated(Boolean(getAuthToken()));
  }, []);

  return (
    <div className="min-h-screen bg-white text-slate-900 overflow-x-clip">
      {/* Sticky Top Navbar */}
      <header className="sticky top-0 z-50 border-b border-slate-200/80 bg-white/90 backdrop-blur-xl">
        <div className="mx-auto flex h-14 max-w-7xl items-center justify-between gap-2 px-3 sm:px-6 lg:px-8">
          <a
            href="#top"
            className="flex min-w-0 items-center gap-2 font-bold tracking-tight text-[#14181f]"
          >
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-violet-600 to-purple-600 text-white shadow-sm">
              <Activity className="h-4 w-4" />
            </span>
            <span className="truncate text-xs sm:text-base">Autonomous_Job_Agent</span>
          </a>

          <nav className="hidden items-center gap-6 text-xs font-semibold text-slate-600 md:flex">
            <a href="#resume-scan" className="hover:text-violet-600 transition">
              Resume Scan
            </a>
            <a href="#walkthrough" className="hover:text-violet-600 transition">
              Step-by-Step
            </a>
            <a href="#parser" className="hover:text-violet-600 transition">
              Live Parser
            </a>
            <a href="#scoring" className="hover:text-violet-600 transition">
              AI Guard
            </a>
            <a href="#alerts" className="hover:text-violet-600 transition">
              Alerts
            </a>
            <a href="#modes" className="hover:text-violet-600 transition">
              Flip Cards
            </a>
          </nav>

          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2.5">
            <a
              href="https://github.com/SurinderTech/Autonomous_Job_Agent"
              target="_blank"
              rel="noreferrer"
              className="hidden items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:border-slate-300 sm:inline-flex"
            >
              <Github className="h-3.5 w-3.5" />
              GitHub
            </a>
            {isAuthenticated ? (
              <Link
                href="/dashboard"
                className="inline-flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-violet-600 to-purple-600 px-3 py-1.5 text-xs font-semibold text-white shadow-sm hover:from-violet-700 hover:to-purple-700"
              >
                <LayoutDashboard className="h-3.5 w-3.5" />
                Dashboard
              </Link>
            ) : (
              <>
                <Link
                  href="/login"
                  className="rounded-lg px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                >
                  Sign In
                </Link>
                <Link
                  href="/login?mode=register"
                  className="inline-flex items-center gap-1 rounded-lg bg-gradient-to-r from-violet-600 to-purple-600 px-2.5 sm:px-3.5 py-1.5 text-xs font-semibold text-white shadow-sm hover:from-violet-700 hover:to-purple-700"
                >
                  <span>Start</span>
                  <span className="hidden sm:inline">Free</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </>
            )}
            <button
              type="button"
              onClick={() => setMobileNavOpen((v) => !v)}
              aria-label={mobileNavOpen ? "Close menu" : "Open menu"}
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 md:hidden cursor-pointer"
            >
              {mobileNavOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
            </button>
          </div>
        </div>

        {mobileNavOpen && (
          <div className="border-t border-slate-200/80 bg-white px-4 py-3 md:hidden">
            <nav className="grid grid-cols-2 gap-2 text-xs font-semibold text-slate-700">
              {[
                { href: "#resume-scan", label: "Resume Scan" },
                { href: "#walkthrough", label: "Step-by-Step" },
                { href: "#parser", label: "Live Parser" },
                { href: "#scoring", label: "AI Guard" },
                { href: "#alerts", label: "Alerts" },
                { href: "#modes", label: "Flip Cards" },
              ].map((lnk) => (
                <a
                  key={lnk.href}
                  href={lnk.href}
                  onClick={() => setMobileNavOpen(false)}
                  className="rounded-lg border border-slate-200/80 bg-slate-50 px-3 py-2 hover:border-violet-300 hover:text-violet-700"
                >
                  {lnk.label}
                </a>
              ))}
            </nav>
          </div>
        )}
      </header>

      <main>
        {/* 1. LiftmyCV-style Hero + Live Stream + Marquee */}
        <HeroSection isAuthenticated={isAuthenticated} />

        {/* 1.5 Interactive Glowing ATS Resume Scanner Showcase */}
        <ResumeScannerSection isAuthenticated={isAuthenticated} />

        {/* 2. JobRadar-style Step-by-Step Scroll Walkthrough + Dark Pipeline */}
        <ScrollWalkthrough />

        {/* 3. LiftmyCV-style Sticky Scrolling Flip-Card Deck */}
        <StickyFlipDeck isAuthenticated={isAuthenticated} />

        {/* 4. FAQ Accordion */}
        <section className="border-t border-slate-200/80 bg-slate-50 py-16 text-slate-900">
          <div className="mx-auto max-w-3xl px-4 sm:px-6 lg:px-8">
            <div className="text-center">
              <div className="text-xs font-bold uppercase tracking-widest text-violet-600">
                Architecture &amp; FAQ
              </div>
              <h2 className="mt-2 text-3xl font-bold tracking-tight text-[#14181f]">
                Common questions, answered
              </h2>
            </div>

            <div className="mt-8 space-y-3">
              {FAQS.map((item, idx) => {
                const open = openFaq === idx;
                return (
                  <div
                    key={item.q}
                    className="rounded-2xl border border-slate-200 bg-white overflow-hidden"
                  >
                    <button
                      type="button"
                      onClick={() => setOpenFaq(open ? null : idx)}
                      className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left text-sm font-semibold text-slate-900 cursor-pointer"
                    >
                      {item.q}
                      <ChevronDown
                        className={`h-4 w-4 shrink-0 text-slate-500 transition-transform ${
                          open ? "rotate-180" : ""
                        }`}
                      />
                    </button>
                    {open && (
                      <div className="border-t border-slate-100 px-5 py-3.5 text-xs leading-relaxed text-slate-600">
                        {item.a}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </section>
      </main>

      {/* Footer with subtle faded wordmark */}
      <footer className="border-t border-slate-200 bg-white pt-12 pb-6 text-slate-600 overflow-hidden">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-center justify-between gap-4 text-xs">
            <div className="flex items-center gap-2 font-semibold text-slate-800">
              <Activity className="h-4 w-4 text-violet-600" />
              Autonomous_Job_Agent · Discover &amp; Notify V1
            </div>
            <div className="flex flex-wrap items-center gap-5">
              <Link href="/dashboard" className="hover:text-violet-600">
                Dashboard
              </Link>
              <Link href="/jobs" className="hover:text-violet-600">
                Jobs
              </Link>
              <Link href="/sources" className="hover:text-violet-600">
                Sources
              </Link>
              <Link href="/notifications" className="hover:text-violet-600">
                Alerts
              </Link>
              <Link href="/login" className="hover:text-violet-600">
                Sign In
              </Link>
            </div>
          </div>

          <div className="mt-10 select-none text-center text-[clamp(1.35rem,6.4vw,6rem)] font-black leading-none tracking-tighter text-violet-100">
            AUTONOMOUS_JOB_AGENT
          </div>
        </div>
      </footer>
    </div>
  );
}
