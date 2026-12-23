"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Activity, ArrowRight, ChevronDown, LayoutDashboard, Menu, X } from "lucide-react";
import { getAuthToken } from "@/lib/api";
import { HeroSection } from "@/components/landing/hero-section";
import { ResumeScannerSection } from "@/components/landing/resume-scanner";
import { ScrollWalkthrough } from "@/components/landing/scroll-walkthrough";
import { StickyFlipDeck } from "@/components/landing/sticky-flip-deck";

const FAQS = [
  {
    q: "How does AutoApplyAgent make sure it never applies to the wrong jobs?",
    a: "You stay in full control of your target roles, experience level, preferred city and distance radius, excluded industries, and minimum match score (such as 70%+). Every listing passes your personal rules before any outreach or application is sent.",
  },
  {
    q: "Can I separate Remote jobs from Nearby Onsite & Hybrid roles?",
    a: "Yes. Your dashboard separates global Remote opportunities from Nearby Onsite and Hybrid roles within 15–100 km of your city (or anywhere you pick), complete with commute distances and salary highlights.",
  },
  {
    q: "Will recruiters receive generic spam or an unedited resume?",
    a: "No. For every matching role, the agent tailors your resume summary and skills to highlight relevant experience, attaches your uploaded master resume, includes your real LinkedIn, GitHub, and portfolio links, and writes a crisp, concise note.",
  },
  {
    q: "How do I track where the agent applied and verify everything?",
    a: "Every submitted email and career-page application is logged in your Activity tracker with status, recipient details, and an instant confirmation copy sent to your own email inbox.",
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
    <div className="min-h-screen bg-white text-slate-900">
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
            <span className="truncate text-sm sm:text-base">AutoApplyAgent</span>
          </a>

          <nav className="hidden items-center gap-6 text-xs font-semibold text-slate-600 md:flex">
            <a href="#resume-scan" className="hover:text-violet-600 transition">
              Resume Scan
            </a>
            <a href="#walkthrough" className="hover:text-violet-600 transition">
              How It Works
            </a>
            <a href="#parser" className="hover:text-violet-600 transition">
              Fit Checker
            </a>
            <a href="#scoring" className="hover:text-violet-600 transition">
              Smart Matching
            </a>
            <a href="#alerts" className="hover:text-violet-600 transition">
              Alerts
            </a>
            <a href="#modes" className="hover:text-violet-600 transition">
              Features
            </a>
          </nav>

          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2.5">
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
                { href: "#walkthrough", label: "How It Works" },
                { href: "#parser", label: "Fit Checker" },
                { href: "#scoring", label: "Smart Matching" },
                { href: "#alerts", label: "Alerts" },
                { href: "#modes", label: "Features" },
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
        {/* Hero + Live Activity Stream */}
        <HeroSection isAuthenticated={isAuthenticated} />

        {/* Interactive ATS Resume Scanner */}
        <ResumeScannerSection isAuthenticated={isAuthenticated} />

        {/* Product Walkthrough */}
        <ScrollWalkthrough />

        {/* 5-Stage Flip Deck */}
        <StickyFlipDeck isAuthenticated={isAuthenticated} />

        {/* FAQ Accordion */}
        <section className="border-t border-slate-200/80 bg-slate-50 py-16 text-slate-900">
          <div className="mx-auto max-w-3xl px-4 sm:px-6 lg:px-8">
            <div className="text-center">
              <div className="text-xs font-bold uppercase tracking-widest text-violet-600">
                Frequently Asked Questions
              </div>
              <h2 className="mt-2 text-3xl font-bold tracking-tight text-[#14181f]">
                Everything you need to know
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

      {/* Clean Brand Footer */}
      <footer className="border-t border-slate-200 bg-white pt-12 pb-6 text-slate-600 overflow-hidden">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-center justify-between gap-4 text-xs">
            <div className="flex items-center gap-2 font-semibold text-slate-800">
              <Activity className="h-4 w-4 text-violet-600" />
              AutoApplyAgent · Find, Tailor &amp; Apply Automatically
            </div>
            <div className="flex flex-wrap items-center gap-5">
              <Link href="/dashboard" className="hover:text-violet-600">
                Dashboard
              </Link>
              <Link href="/jobs" className="hover:text-violet-600">
                Jobs
              </Link>
              <Link href="/profile" className="hover:text-violet-600">
                ATS Scanner
              </Link>
              <Link href="/applications" className="hover:text-violet-600">
                Applications
              </Link>
              <Link href="/login" className="hover:text-violet-600">
                Sign In
              </Link>
            </div>
          </div>

          <div className="mt-10 select-none text-center text-[clamp(1.6rem,7.2vw,6.4rem)] font-black leading-none tracking-tighter text-violet-100">
            AUTOAPPLYAGENT
          </div>
        </div>
      </footer>
    </div>
  );
}
