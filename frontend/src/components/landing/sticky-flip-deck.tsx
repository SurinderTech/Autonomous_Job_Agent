"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  Bell,
  Check,
  Cpu,
  Database,
  Filter,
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
            Scroll-Stacking Workflow Deck
          </div>
          <h2 className="mt-3 text-3xl font-bold tracking-tight text-[#14181f] sm:text-4xl lg:text-5xl">
            Five autonomous stages working in one loop
          </h2>
          <p className="mt-3 text-base text-slate-600">
            Scroll down to flip through each stage of the Autonomous_Job_Agent engine—from
            multi-source crawling to instant WhatsApp &amp; Email alerts.
          </p>
        </div>

        {/* Sticky Flip Deck Container (no overflow-hidden so position: sticky works cleanly) */}
        <div className="relative mt-12 md:mt-16">
          {/* CARD 1: STAGE 01 — 10-Source Discovery */}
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
                    <Radar className="h-3.5 w-3.5" /> STAGE 01
                  </span>
                  <h3 className="text-xl sm:text-2xl font-bold tracking-tight text-[#14181f] md:text-4xl">
                    Non-stop 10-source discovery
                  </h3>
                  <p className="max-w-md text-xs sm:text-sm md:text-base leading-relaxed text-[#14181f]/75">
                    Attach company slugs, RSS feeds, Adzuna queries, or Firecrawl v2 career URLs.
                    Celery Beat polls every source on schedule without manual refreshing.
                  </p>
                  <ul className="space-y-2 pt-1 text-sm font-medium text-slate-800">
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-amber-700" /> Greenhouse, Lever, Ashby, SmartRecruiters, Workable
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-amber-700" /> Adzuna, Jooble, Arbeitnow &amp; RSS job feeds
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-amber-700" /> Firecrawl v2 URL scraper &amp; live web search
                    </li>
                  </ul>
                </div>

                <div className="relative">
                  <div className="pointer-events-none absolute -inset-4 rounded-[2rem] bg-dots-purple opacity-50" />
                  <div className="animate-float-bob relative -top-2 ml-auto mb-2 w-fit rounded-full border border-amber-300 bg-white px-3 py-1 text-[11px] font-bold text-amber-900 shadow-md">
                    Polling every 3m / 15m
                  </div>
                  <div className="relative rounded-2xl border border-amber-200/90 bg-white p-5 shadow-xl space-y-3">
                    {[
                      { name: "Greenhouse ATS", badge: "3m", status: "14 jobs fetched" },
                      { name: "Ashby ATS", badge: "3m", status: "9 jobs fetched" },
                      { name: "Firecrawl v2 Search", badge: "15m", status: "12 web matches" },
                      { name: "Arbeitnow Feed", badge: "10m", status: "53 live roles" },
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
                          <span className="rounded-md bg-amber-100 px-2 py-0.5 font-mono text-[10px] font-bold text-amber-900">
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

          {/* CARD 2: STAGE 02 — 3-Layer Deduplication */}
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
                    <Database className="h-3.5 w-3.5" /> STAGE 02
                  </span>
                  <h3 className="text-xl sm:text-2xl font-bold tracking-tight text-[#14181f] md:text-4xl">
                    3-layer job deduplication
                  </h3>
                  <p className="max-w-md text-xs sm:text-sm md:text-base leading-relaxed text-[#14181f]/75">
                    The same role often appears on Greenhouse, Adzuna, and Firecrawl at once.
                    Our deduplicator merges cross-posts into one canonical job while preserving
                    every source link.
                  </p>
                  <ul className="space-y-2 pt-1 text-sm font-medium text-slate-800">
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-violet-700" /> Strips tracking params (`utm_*`, `ref`) before URL matching
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-violet-700" /> SHA-256 canonical hash on normalized company + title + location
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-violet-700" /> RapidFuzz fuzzy similarity (88% company · 90% title)
                    </li>
                  </ul>
                </div>

                <div className="relative">
                  <div className="pointer-events-none absolute -inset-4 rounded-[2rem] bg-dots-purple opacity-50" />
                  <div className="relative rounded-2xl border border-violet-200 bg-white p-5 shadow-xl space-y-3 text-xs">
                    <div className="flex items-center justify-between text-[11px] font-bold text-violet-700">
                      <span>3 Raw Sources → 1 Canonical Job</span>
                      <span className="rounded-full bg-violet-100 px-2.5 py-0.5">Merged</span>
                    </div>
                    <div className="space-y-2">
                      <div className="rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-slate-600">
                        <span className="font-bold text-slate-800">Greenhouse:</span> Python Developer Intern (Example Tech)
                      </div>
                      <div className="rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-slate-600">
                        <span className="font-bold text-slate-800">Adzuna:</span> Python Developer Intern (`?ref=adzuna` stripped)
                      </div>
                      <div className="rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-slate-600">
                        <span className="font-bold text-slate-800">Firecrawl:</span> Python Developer Intern! (Example Tech Pvt)
                      </div>
                    </div>
                    <div className="rounded-xl border border-violet-200 bg-violet-50/70 p-3 font-medium text-violet-900">
                      ✓ Kept 1 canonical record · Enriched missing skills (`PostgreSQL`, `Docker`)
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* CARD 3: STAGE 03 — Zero-AI Deterministic Filter */}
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
                    <Filter className="h-3.5 w-3.5" /> STAGE 03
                  </span>
                  <h3 className="text-xl sm:text-2xl font-bold tracking-tight text-[#14181f] md:text-4xl">
                    Zero-AI deterministic pre-filter
                  </h3>
                  <p className="max-w-md text-xs sm:text-sm md:text-base leading-relaxed text-[#14181f]/75">
                    Stop paying AI tokens to evaluate irrelevant roles. Hard deterministic gates
                    reject excluded titles, wrong locations, and senior experience floors first.
                  </p>
                  <ul className="space-y-2 pt-1 text-sm font-medium text-slate-800">
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-emerald-700" /> Excluded role keyword guard (e.g., Sales, Recruiter)
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-emerald-700" /> Experience ceiling enforcement (`max_experience_years`)
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-emerald-700" /> Workplace &amp; employment type matching
                    </li>
                  </ul>
                </div>

                <div className="relative">
                  <div className="pointer-events-none absolute -inset-4 rounded-[2rem] bg-dots-purple opacity-45" />
                  <div className="relative rounded-2xl border border-emerald-200 bg-white p-5 shadow-xl space-y-2.5 text-xs">
                    <div className="font-bold text-slate-800 pb-1">Hard Filter Gate Checks</div>
                    {[
                      { check: "Excluded role keywords", result: "Passed", ok: true },
                      { check: "Experience <= 2.0 yrs ceiling", result: "Passed (0–1 yr)", ok: true },
                      { check: "Workplace: remote / hybrid", result: "Passed (hybrid)", ok: true },
                      { check: "Staff Architect (8+ yrs)", result: "Blocked · $0 LLM cost", ok: false },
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

          {/* CARD 4: STAGE 04 — Hybrid AI + Weighted Match Engine */}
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
                    <Cpu className="h-3.5 w-3.5" /> STAGE 04
                  </span>
                  <h3 className="text-xl sm:text-2xl font-bold tracking-tight text-[#14181f] md:text-4xl">
                    Hybrid AI + weighted scoring
                  </h3>
                  <p className="max-w-md text-xs sm:text-sm md:text-base leading-relaxed text-[#14181f]/75">
                    Every qualifying role is scored across 6 configurable weights using LiteLLM
                    (OpenRouter, Groq, or Gemini) with automatic deterministic fallback if a
                    provider is offline.
                  </p>
                  <ul className="space-y-2 pt-1 text-sm font-medium text-slate-800">
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-sky-700" /> Customizable weights across 6 match dimensions
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-sky-700" /> Matched &amp; missing skills extracted transparently
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-sky-700" /> Bullet-point explanations for every recommendation
                    </li>
                  </ul>
                </div>

                <div className="relative">
                  <div className="pointer-events-none absolute -inset-4 rounded-[2rem] bg-dots-purple opacity-45" />
                  <div className="relative rounded-2xl border border-sky-200 bg-white p-5 shadow-xl space-y-3 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-slate-900">Weighted Score Breakdown</span>
                      <span className="rounded-full bg-sky-100 px-2.5 py-0.5 font-bold text-sky-800">
                        92 / 100
                      </span>
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      {[
                        ["Skills (30%)", "29.0"],
                        ["Role Fit (25%)", "24.0"],
                        ["Experience (15%)", "15.0"],
                        ["Location (15%)", "15.0"],
                        ["Education (10%)", "5.0"],
                        ["Salary (5%)", "4.0"],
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
                      Recommendation: <strong>strong_match</strong> · `openrouter/openai/gpt-4o-mini`
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* CARD 5: STAGE 05 — Instant WhatsApp & Email Alerts */}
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
                    <Bell className="h-3.5 w-3.5" /> STAGE 05
                  </span>
                  <h3 className="text-xl sm:text-2xl font-bold tracking-tight text-[#14181f] md:text-4xl">
                    Instant alerts with zero spam
                  </h3>
                  <p className="max-w-md text-xs sm:text-sm md:text-base leading-relaxed text-[#14181f]/75">
                    Be first to apply when a high-fit listing drops. Configure your minimum
                    score, daily alert cap, quiet hours, and automatic Brevo email fallback.
                  </p>
                  <ul className="space-y-2 pt-1 text-sm font-medium text-slate-800">
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-rose-700" /> Meta WhatsApp Cloud API + Brevo WhatsApp/Email
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-rose-700" /> Per-channel idempotency prevents duplicate pings
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="h-4 w-4 text-rose-700" /> Full delivery &amp; latency audit log in dashboard
                    </li>
                  </ul>
                </div>

                <div className="relative">
                  <div className="pointer-events-none absolute -inset-4 rounded-[2rem] bg-dots-purple opacity-45" />
                  <div className="relative rounded-2xl border border-rose-200 bg-white p-5 shadow-xl space-y-3 text-xs">
                    <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                      <span className="font-bold text-slate-900">Alert Dispatcher Controls</span>
                      <span className="inline-flex items-center gap-1 text-emerald-700 font-semibold">
                        <ShieldCheck className="h-3.5 w-3.5" /> Protected
                      </span>
                    </div>
                    {[
                      ["Min Match Score", "75%"],
                      ["Daily Alert Limit", "15 / 24h"],
                      ["Quiet Hours", "23:00 – 07:00"],
                      ["WhatsApp → Email Fallback", "Enabled"],
                    ].map(([k, v]) => (
                      <div
                        key={k}
                        className="flex items-center justify-between rounded-xl bg-rose-50/60 px-3.5 py-2.5"
                      >
                        <span className="text-slate-700 font-medium">{k}</span>
                        <span className="font-mono font-bold text-rose-900">{v}</span>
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
                  Put your job discovery on autopilot today
                </h3>
                <p className="text-base text-violet-100 md:text-lg">
                  Your PostgreSQL database, Celery Beat workers, Firecrawl v2 search, and
                  OpenRouter + Brevo + WhatsApp pipeline are ready to go.
                </p>
                <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
                  <Link
                    href={isAuthenticated ? "/dashboard" : "/login?mode=register"}
                    className="inline-flex h-12 items-center gap-2 rounded-xl bg-white px-7 text-sm font-bold text-slate-900 shadow-xl transition hover:bg-slate-100"
                  >
                    {isAuthenticated ? "Go to Workspace" : "Create Free Account"}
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
