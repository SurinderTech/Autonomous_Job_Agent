"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  Bell,
  Check,
  Compass,
  FileCheck2,
  Filter,
  MapPin,
  Radar,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

interface CardMotionState {
  scale: number;
  opacity: number;
  rotateX: number;
}

const DEFAULT_STATES: CardMotionState[] = Array.from({ length: 6 }, () => ({
  scale: 1,
  opacity: 1,
  rotateX: 0,
}));

export function StickyFlipDeck({ isAuthenticated }: { isAuthenticated: boolean }) {
  const slotRefs = useRef<(HTMLDivElement | null)[]>([]);
  const [motionStates, setMotionStates] = useState<CardMotionState[]>(DEFAULT_STATES);
  const [isMobile, setIsMobile] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let rafId = 0;

    const update = () => {
      rafId = 0;
      const mobile = window.innerWidth < 768;
      setIsMobile(mobile);
      if (reduced) {
        setMotionStates(DEFAULT_STATES);
        return;
      }
      const vh = window.innerHeight || 800;
      const step = mobile ? 6 : 14;
      const baseTop = mobile ? 62 : 76;
      const nextStates: CardMotionState[] = [];

      for (let i = 0; i < 6; i++) {
        const el = slotRefs.current[i];
        const nextEl = slotRefs.current[i + 1];
        const stickyTop = baseTop + i * step;

        let enterTilt = 0;
        if (el) {
          const rect = el.getBoundingClientRect();
          const distToPin = Math.max(0, rect.top - stickyTop);
          const enterRatio = Math.min(1, distToPin / (vh * 0.55));
          enterTilt = enterRatio * (mobile ? 4.5 : 5.5);
        }

        let coverProgress = 0;
        if (nextEl) {
          const nextRect = nextEl.getBoundingClientRect();
          const nextStickyTop = baseTop + (i + 1) * step;
          const travelSpan = Math.max(180, vh * (mobile ? 0.55 : 0.65));
          const raw = 1 - (nextRect.top - nextStickyTop) / travelSpan;
          coverProgress = Math.max(0, Math.min(1, raw));
        }

        const scale = 1 - coverProgress * (mobile ? 0.045 : 0.065);
        const opacity = 1 - coverProgress * (mobile ? 0.35 : 0.42);
        const rotateX = enterTilt > 0.2 ? enterTilt : -coverProgress * (mobile ? 2 : 2.5);

        nextStates.push({
          scale: Number(scale.toFixed(4)),
          opacity: Number(opacity.toFixed(3)),
          rotateX: Number(rotateX.toFixed(2)),
        });
      }

      setMotionStates(nextStates);
    };

    const onScroll = () => {
      if (!rafId) {
        rafId = window.requestAnimationFrame(update);
      }
    };

    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll, { passive: true });
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      if (rafId) window.cancelAnimationFrame(rafId);
    };
  }, []);

  const cardStyle = (idx: number): React.CSSProperties => {
    const st = motionStates[idx] || { scale: 1, opacity: 1, rotateX: 0 };
    return {
      transform: `perspective(1400px) rotateX(${st.rotateX}deg) scale(${st.scale})`,
      opacity: st.opacity,
      transformOrigin: "top center",
      willChange: "transform, opacity",
    };
  };

  const stickyWrapperStyle = (idx: number): React.CSSProperties => ({
    top: `${(isMobile ? 62 : 76) + idx * (isMobile ? 6 : 14)}px`,
    zIndex: idx + 1,
  });

  return (
    <section id="modes" className="bg-white py-14 sm:py-20 text-slate-900">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <div className="inline-flex items-center gap-2 rounded-full border border-violet-200 bg-violet-50 px-3.5 py-1 text-xs font-bold text-violet-700">
            Built Around Your Goals
          </div>
          <h2 className="mt-3 text-3xl font-bold tracking-tight text-[#14181f] sm:text-4xl lg:text-5xl">
            Five steps to stress-free job hunting
          </h2>
          <p className="mt-3 text-base text-slate-600">
            Scroll through how AutoApplyAgent turns hours of daily searching, editing, and form
            filling into effortless momentum.
          </p>
        </div>

        {/* Sticky Flip Deck Container */}
        <div className="relative mt-12 md:mt-16">
          {/* CARD 1: Always-On Discovery */}
          <div
            ref={(el) => {
              slotRefs.current[0] = el;
            }}
            style={stickyWrapperStyle(0)}
            className="sticky mb-8"
          >
            <div
              style={cardStyle(0)}
              className="relative overflow-hidden rounded-2xl sm:rounded-[2rem] border border-amber-200/80 bg-amber-50 p-4 sm:p-8 shadow-2xl transition-transform duration-150 ease-out md:min-h-[58vh] md:p-12"
            >
              <div className="pointer-events-none absolute -bottom-24 -right-24 h-72 w-72 rounded-full bg-amber-200/40 blur-2xl" />
              <div className="grid grid-cols-1 items-center gap-4 md:grid-cols-2 md:gap-10">
                <div className="relative z-10 min-w-0 space-y-2.5 md:space-y-4">
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-white px-3.5 py-1 text-xs font-bold tracking-wide text-amber-800 shadow-xs">
                    <Radar className="h-3.5 w-3.5" /> 01 · ALWAYS-ON DISCOVERY
                  </span>
                  <h3 className="text-xl sm:text-2xl font-bold tracking-tight text-[#14181f] md:text-4xl">
                    Never miss a fresh opening again
                  </h3>
                  <p className="max-w-md text-xs sm:text-sm md:text-base leading-relaxed text-[#14181f]/75">
                    Stop juggling 10 job tabs every morning. Your agent continuously watches direct
                    company career pages and global boards so you are among the first to apply.
                  </p>
                  <ul className="space-y-2 pt-1 text-sm font-medium text-slate-800">
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-amber-700" /> Direct company boards &amp; startup hiring pages
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-amber-700" /> Global remote feeds + local city openings
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-amber-700" /> Paste any LinkedIn or career link to apply immediately
                    </li>
                  </ul>
                </div>

                <div className="relative">
                  <div className="pointer-events-none absolute -inset-4 rounded-[2rem] bg-dots-purple opacity-50" />
                  <div className="animate-float-bob relative -top-2 ml-auto mb-2 w-fit rounded-full border border-amber-300 bg-white px-3 py-1 text-[11px] font-bold text-amber-900 shadow-md">
                    Fresh roles synced hourly
                  </div>
                  <div className="relative rounded-2xl border border-amber-200/90 bg-white p-5 shadow-xl space-y-3">
                    {[
                      { name: "Company Career Pages", badge: "Direct", status: "14 matching roles" },
                      { name: "Startup Hiring Boards", badge: "Fast", status: "9 new today" },
                      { name: "Global Remote Feeds", badge: "Remote", status: "53 live roles" },
                      { name: "Nearby City Hubs", badge: "Local", status: "Within 30 km" },
                    ].map((row) => (
                      <div
                        key={row.name}
                        className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50/80 px-3.5 py-2.5 text-xs"
                      >
                        <div className="flex items-center gap-2 font-semibold text-slate-800">
                          <span className="h-2 w-2 rounded-full bg-emerald-500" />
                          {row.name}
                        </div>
                        <div className="flex items-center gap-2">
                          <span className="text-slate-500">{row.status}</span>
                          <span className="rounded-md bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-900">
                            {row.badge}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* CARD 2: Remote vs Nearby Onsite */}
          <div
            ref={(el) => {
              slotRefs.current[1] = el;
            }}
            style={stickyWrapperStyle(1)}
            className="sticky mb-8"
          >
            <div
              style={cardStyle(1)}
              className="relative overflow-hidden rounded-2xl sm:rounded-[2rem] border border-violet-200/80 bg-violet-50 p-4 sm:p-8 shadow-2xl transition-transform duration-150 ease-out md:min-h-[58vh] md:p-12"
            >
              <div className="pointer-events-none absolute -bottom-24 -right-24 h-72 w-72 rounded-full bg-violet-200/45 blur-2xl" />
              <div className="grid grid-cols-1 items-center gap-4 md:grid-cols-2 md:gap-10">
                <div className="relative z-10 min-w-0 space-y-2.5 md:space-y-4">
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-white px-3.5 py-1 text-xs font-bold tracking-wide text-violet-800 shadow-xs">
                    <Compass className="h-3.5 w-3.5" /> 02 · REMOTE + NEARBY SPLIT
                  </span>
                  <h3 className="text-xl sm:text-2xl font-bold tracking-tight text-[#14181f] md:text-4xl">
                    Remote freedom or close to home — clearly separated
                  </h3>
                  <p className="max-w-md text-xs sm:text-sm md:text-base leading-relaxed text-[#14181f]/75">
                    Pick your exact target roles, choose your city with one click, set a 15–100 km
                    commute radius, and browse Remote opportunities side-by-side with Nearby
                    Onsite roles.
                  </p>
                  <ul className="space-y-2 pt-1 text-sm font-medium text-slate-800">
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-violet-700" /> Dedicated Remote Jobs panel vs. Nearby Onsite panel
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-violet-700" /> Live commute distance tags on nearby opportunities
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-violet-700" /> Duplicate postings merged into one clean card
                    </li>
                  </ul>
                </div>

                <div className="relative">
                  <div className="pointer-events-none absolute -inset-4 rounded-[2rem] bg-dots-purple opacity-50" />
                  <div className="relative rounded-2xl border border-violet-200 bg-white p-5 shadow-xl space-y-3 text-xs">
                    <div className="flex items-center justify-between text-[11px] font-bold text-violet-700">
                      <span>Dual Feed · Zero Duplicate Clutter</span>
                      <span className="rounded-full bg-violet-100 px-2.5 py-0.5">Smart Split</span>
                    </div>
                    <div className="space-y-2">
                      <div className="rounded-lg border border-sky-100 bg-sky-50/70 px-3 py-2.5 text-slate-700">
                        <span className="font-bold text-sky-900">Remote:</span> AI Engineer · Work from anywhere · 94% match
                      </div>
                      <div className="rounded-lg border border-cyan-100 bg-cyan-50/70 px-3 py-2.5 text-slate-700 flex items-center justify-between">
                        <span>
                          <span className="font-bold text-cyan-900">Nearby:</span> Full-Stack Developer · Mohali
                        </span>
                        <span className="inline-flex items-center gap-1 font-semibold text-cyan-800">
                          <MapPin className="h-3 w-3" /> 8 km
                        </span>
                      </div>
                    </div>
                    <div className="rounded-xl border border-violet-200 bg-violet-50/70 p-3 font-medium text-violet-900">
                      ✓ Automatically respects your role, experience, salary &amp; distance preferences
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* CARD 3: Smart Personal Filters */}
          <div
            ref={(el) => {
              slotRefs.current[2] = el;
            }}
            style={stickyWrapperStyle(2)}
            className="sticky mb-8"
          >
            <div
              style={cardStyle(2)}
              className="relative overflow-hidden rounded-2xl sm:rounded-[2rem] border border-emerald-200/80 bg-emerald-50 p-4 sm:p-8 shadow-2xl transition-transform duration-150 ease-out md:min-h-[58vh] md:p-12"
            >
              <div className="pointer-events-none absolute -bottom-24 -right-24 h-72 w-72 rounded-full bg-emerald-200/40 blur-2xl" />
              <div className="grid grid-cols-1 items-center gap-4 md:grid-cols-2 md:gap-10">
                <div className="relative z-10 min-w-0 space-y-2.5 md:space-y-4">
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-white px-3.5 py-1 text-xs font-bold tracking-wide text-emerald-800 shadow-xs">
                    <Filter className="h-3.5 w-3.5" /> 03 · PRECISION TARGETING
                  </span>
                  <h3 className="text-xl sm:text-2xl font-bold tracking-tight text-[#14181f] md:text-4xl">
                    Skip the noise, focus on roles you can win
                  </h3>
                  <p className="max-w-md text-xs sm:text-sm md:text-base leading-relaxed text-[#14181f]/75">
                    Why scroll through hundreds of mismatched posts? Set your rules once and let
                    your agent automatically skip senior-only, wrong-city, or off-track roles.
                  </p>
                  <ul className="space-y-2 pt-1 text-sm font-medium text-slate-800">
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-emerald-700" /> Target role chips + excluded keyword protection
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-emerald-700" /> Experience ceiling &amp; employment type toggles
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-emerald-700" /> Auto-apply threshold (e.g. only 70%+ matches)
                    </li>
                  </ul>
                </div>

                <div className="relative">
                  <div className="pointer-events-none absolute -inset-4 rounded-[2rem] bg-dots-purple opacity-45" />
                  <div className="relative rounded-2xl border border-emerald-200 bg-white p-5 shadow-xl space-y-2.5 text-xs">
                    <div className="font-bold text-slate-800 pb-1">Your Personal Guardrails</div>
                    {[
                      { check: "Target Role: AI / Full-Stack", result: "Matched", ok: true },
                      { check: "Experience <= 2 years", result: "Eligible", ok: true },
                      { check: "Location within 30 km or Remote", result: "Included", ok: true },
                      { check: "Senior / Staff Role (8+ yrs)", result: "Skipped Automatically", ok: false },
                    ].map((row) => (
                      <div
                        key={row.check}
                        className={`flex items-center justify-between rounded-xl border px-3.5 py-2.5 ${
                          row.ok
                            ? "border-emerald-200 bg-emerald-50/60 text-emerald-900"
                            : "border-rose-200 bg-rose-50/70 text-rose-900"
                        }`}
                      >
                        <span className="font-medium">{row.check}</span>
                        <span className="font-bold">{row.result}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* CARD 4: Tailored Resume & Recruiter Outreach */}
          <div
            ref={(el) => {
              slotRefs.current[3] = el;
            }}
            style={stickyWrapperStyle(3)}
            className="sticky mb-8"
          >
            <div
              style={cardStyle(3)}
              className="relative overflow-hidden rounded-2xl sm:rounded-[2rem] border border-sky-200/80 bg-sky-50 p-4 sm:p-8 shadow-2xl transition-transform duration-150 ease-out md:min-h-[58vh] md:p-12"
            >
              <div className="pointer-events-none absolute -bottom-24 -right-24 h-72 w-72 rounded-full bg-sky-200/45 blur-2xl" />
              <div className="grid grid-cols-1 items-center gap-4 md:grid-cols-2 md:gap-10">
                <div className="relative z-10 min-w-0 space-y-2.5 md:space-y-4">
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-white px-3.5 py-1 text-xs font-bold tracking-wide text-sky-800 shadow-xs">
                    <FileCheck2 className="h-3.5 w-3.5" /> 04 · TAILORED APPLICATIONS
                  </span>
                  <h3 className="text-xl sm:text-2xl font-bold tracking-tight text-[#14181f] md:text-4xl">
                    Every application feels hand-crafted
                  </h3>
                  <p className="max-w-md text-xs sm:text-sm md:text-base leading-relaxed text-[#14181f]/75">
                    Generic blasts get ignored. For every qualifying job, your agent optimizes your
                    resume keywords to pass recruiter ATS screens and writes crisp, human outreach
                    with your real links.
                  </p>
                  <ul className="space-y-2 pt-1 text-sm font-medium text-slate-800">
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-sky-700" /> Always attaches your real master resume
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-sky-700" /> Highlights matched skills &amp; project proof points
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-sky-700" /> Clean, short recruiter emails — zero placeholders
                    </li>
                  </ul>
                </div>

                <div className="relative">
                  <div className="pointer-events-none absolute -inset-4 rounded-[2rem] bg-dots-purple opacity-45" />
                  <div className="relative rounded-2xl border border-sky-200 bg-white p-5 shadow-xl space-y-3 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-slate-900">Your Fit Breakdown</span>
                      <span className="rounded-full bg-sky-100 px-2.5 py-0.5 font-bold text-sky-800">
                        92 / 100
                      </span>
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      {[
                        ["Skills Overlap", "96%"],
                        ["Role Fit", "95%"],
                        ["Experience Match", "100%"],
                        ["Location Match", "100%"],
                        ["Resume ATS", "91/100"],
                        ["Readiness", "Ready"],
                      ].map(([label, val]) => (
                        <div
                          key={label}
                          className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3 py-2"
                        >
                          <span className="text-slate-600">{label}</span>
                          <span className="font-mono font-bold text-slate-900">{val}</span>
                        </div>
                      ))}
                    </div>
                    <div className="rounded-xl bg-sky-50 px-3 py-2 text-sky-900 font-medium">
                      Status: <strong>Strong Match</strong> · Tailored resume + recruiter note ready
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* CARD 5: Auto-Apply & Inbox Proof */}
          <div
            ref={(el) => {
              slotRefs.current[4] = el;
            }}
            style={stickyWrapperStyle(4)}
            className="sticky mb-8"
          >
            <div
              style={cardStyle(4)}
              className="relative overflow-hidden rounded-2xl sm:rounded-[2rem] border border-rose-200/80 bg-rose-50 p-4 sm:p-8 shadow-2xl transition-transform duration-150 ease-out md:min-h-[58vh] md:p-12"
            >
              <div className="pointer-events-none absolute -bottom-24 -right-24 h-72 w-72 rounded-full bg-rose-200/40 blur-2xl" />
              <div className="grid grid-cols-1 items-center gap-4 md:grid-cols-2 md:gap-10">
                <div className="relative z-10 min-w-0 space-y-2.5 md:space-y-4">
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-white px-3.5 py-1 text-xs font-bold tracking-wide text-rose-800 shadow-xs">
                    <Bell className="h-3.5 w-3.5" /> 05 · AUTO-APPLY &amp; RECEIPTS
                  </span>
                  <h3 className="text-xl sm:text-2xl font-bold tracking-tight text-[#14181f] md:text-4xl">
                    Every application tracked &amp; verified in your inbox
                  </h3>
                  <p className="max-w-md text-xs sm:text-sm md:text-base leading-relaxed text-[#14181f]/75">
                    Never wonder where your agent applied. Every email outreach and career-page
                    submission is logged in your tracker and confirmed right inside your personal
                    email inbox.
                  </p>
                  <ul className="space-y-2 pt-1 text-sm font-medium text-slate-800">
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-rose-700" /> Instant Email &amp; WhatsApp job alerts
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-rose-700" /> Copy of every recruiter email sent to your inbox
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-rose-700" /> Full application history with status &amp; notes
                    </li>
                  </ul>
                </div>

                <div className="relative">
                  <div className="pointer-events-none absolute -inset-4 rounded-[2rem] bg-dots-purple opacity-45" />
                  <div className="relative rounded-2xl border border-rose-200 bg-white p-5 shadow-xl space-y-3 text-xs">
                    <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                      <span className="font-bold text-slate-900">Safety &amp; Control Settings</span>
                      <span className="inline-flex items-center gap-1 text-emerald-700 font-semibold">
                        <ShieldCheck className="h-3.5 w-3.5" /> You&apos;re in Control
                      </span>
                    </div>
                    {[
                      ["Auto-Apply Threshold", "70%+ Match"],
                      ["Daily Outreach Cap", "Smart Pacing"],
                      ["Quiet Hours", "23:00 – 07:00"],
                      ["Inbox Confirmation Receipt", "Always On"],
                    ].map(([k, v]) => (
                      <div
                        key={k}
                        className="flex items-center justify-between rounded-xl bg-rose-50/60 px-3.5 py-2.5"
                      >
                        <span className="text-slate-700 font-medium">{k}</span>
                        <span className="font-semibold text-rose-900">{v}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* CARD 6: Final Purple Gradient CTA Card */}
          <div
            ref={(el) => {
              slotRefs.current[5] = el;
            }}
            style={stickyWrapperStyle(5)}
            className="sticky mb-4"
          >
            <div
              style={cardStyle(5)}
              className="relative flex items-center justify-center overflow-hidden rounded-2xl sm:rounded-[2rem] bg-gradient-to-br from-violet-600 via-purple-600 to-fuchsia-600 p-6 sm:p-8 text-white shadow-2xl transition-transform duration-150 ease-out md:min-h-[58vh] md:p-14"
            >
              <div className="pointer-events-none absolute -top-24 -left-24 h-72 w-72 rounded-full bg-white/15 blur-3xl" />
              <div className="pointer-events-none absolute -bottom-24 -right-24 h-72 w-72 rounded-full bg-fuchsia-300/20 blur-3xl" />
              <div className="relative z-10 mx-auto max-w-2xl text-center space-y-6">
                <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-white/15 backdrop-blur">
                  <Sparkles className="h-7 w-7 text-white" />
                </div>
                <h3 className="text-3xl font-bold tracking-tight md:text-5xl">
                  Let your career agent handle the search while you prepare to interview
                </h3>
                <p className="text-base text-violet-100 md:text-lg">
                  Upload your resume, choose your target roles and city, and let AutoApplyAgent find
                  and apply to your best opportunities around the clock.
                </p>
                <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
                  <Link
                    href={isAuthenticated ? "/dashboard" : "/login?mode=register"}
                    className="inline-flex h-12 items-center gap-2 rounded-xl bg-white px-7 text-sm font-bold text-slate-900 shadow-xl transition hover:bg-slate-100"
                  >
                    {isAuthenticated ? "Open Your Dashboard" : "Create Free Account"}
                    <ArrowRight className="h-4 w-4" />
                  </Link>
                  <Link
                    href="/login"
                    className="inline-flex h-12 items-center gap-2 rounded-xl border border-white/30 bg-white/10 px-6 text-sm font-semibold text-white backdrop-blur transition hover:bg-white/20"
                  >
                    Sign In
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
