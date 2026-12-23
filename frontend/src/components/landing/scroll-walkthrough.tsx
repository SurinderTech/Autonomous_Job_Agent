"use client";

import { useMemo, useState } from "react";
import {
  Bell,
  Check,
  Compass,
  FileCheck2,
  Filter,
  Mail,
  MessageSquare,
  Radar,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

interface PostPreset {
  id: string;
  label: string;
  text: string;
}

const POST_PRESETS: PostPreset[] = [
  {
    id: "tidy",
    label: "Remote AI Role",
    text: `Company: Acme Cloud Labs
Role: Python Backend Developer Intern
Location: Remote, Worldwide
Experience: 0-1 years
Skills: Python, FastAPI, PostgreSQL, Docker, React
Stipend: 45k/month
Apply: https://jobs.acmecloud.example/roles/4821`,
  },
  {
    id: "messy",
    label: "Nearby Onsite Post",
    text: `Hiring Alert! Growing fintech team looking for Full-Stack Engineer!
Location: Mohali, Punjab (Onsite · 8 km from you) · Full-time
Skills: TypeScript, React, Next.js, Python, SQL
Freshers & early-career welcome (0-2 yrs).
Apply here -> https://careers.fintechlabs.example/jobs/9921`,
  },
  {
    id: "senior",
    label: "Out-of-Scope Role (Skipped)",
    text: `Company: Enterprise Core Inc
Role: Principal Platform Architect
Location: Onsite Only, New York
Experience: 8+ years required
Skills: Kubernetes, Go, Rust, AWS
Apply: https://careers.enterprisecore.example/staff-01`,
  },
];

const KNOWN_SKILLS = [
  "Python",
  "FastAPI",
  "PostgreSQL",
  "Docker",
  "Redis",
  "TypeScript",
  "React",
  "Next.js",
  "Kubernetes",
  "Go",
  "Rust",
  "AWS",
  "SQL",
  "Git",
];

function parseJobSnippet(raw: string, userSkillsRaw: string, maxExpYears: number) {
  const lines = raw
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean);

  const userSkills = userSkillsRaw
    .split(",")
    .map((s) => s.trim().toLowerCase())
    .filter(Boolean);

  const companyLine = lines.find((l) => /^company:/i.test(l));
  const roleLine = lines.find((l) => /^role:/i.test(l));
  const locationLine = lines.find(
    (l) =>
      /^location:/i.test(l) ||
      /remote|hybrid|onsite|mohali|chandigarh|india|bengaluru|new york/i.test(l)
  );
  const expLine = lines.find((l) => /exp|years|yrs|batch|fresher/i.test(l));
  const urlMatch = raw.match(/https?:\/\/[^\s)]+/i);

  const lower = raw.toLowerCase();
  const foundSkills = KNOWN_SKILLS.filter((sk) => {
    const escaped = sk.toLowerCase().replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    return new RegExp(`(^|[^a-z0-9])${escaped}([^a-z0-9]|$)`, "i").test(lower);
  });

  const matchedSkills = foundSkills.filter((sk) =>
    userSkills.some((u) => u === sk.toLowerCase() || (u === "postgres" && sk === "PostgreSQL"))
  );
  const missingSkills = foundSkills.filter((sk) => !matchedSkills.includes(sk));

  const expNumbers = raw.match(/(\d+)\s*\+?\s*(?:-\s*(\d+)\s*)?(?:years|yrs)/i);
  const minExpRequired = expNumbers ? Number(expNumbers[1]) : 0;
  const expOk = minExpRequired <= maxExpYears;

  const company = companyLine ? companyLine.replace(/^company:\s*/i, "") : "Extracted from post";
  const role = roleLine
    ? roleLine.replace(/^role:\s*/i, "")
    : lines[0]?.slice(0, 64) || "Target Role";
  const location = locationLine ? locationLine.replace(/^location:\s*/i, "") : "Flexible";
  const skillRatio = foundSkills.length > 0 ? matchedSkills.length / foundSkills.length : 0.6;
  const estScore = expOk ? Math.round(45 + skillRatio * 50) : 0;

  return {
    company,
    role,
    location,
    expLabel: expLine || "Flexible experience",
    minExpRequired,
    expOk,
    foundSkills,
    matchedSkills,
    missingSkills,
    applyUrl: urlMatch?.[0] || "—",
    estScore,
  };
}

type MatchScenarioId = "strong" | "filtered" | "verified";

const MATCH_SCENARIOS: {
  id: MatchScenarioId;
  label: string;
  sublabel: string;
}[] = [
  {
    id: "strong",
    label: "High-Fit Match · Clear Breakdown (92%)",
    sublabel: "Knows why a role fits you before spending time applying",
  },
  {
    id: "filtered",
    label: "Mismatched Role · Automatically Skipped (0%)",
    sublabel: "Avoids wasting applications on senior-only or wrong-city roles",
  },
  {
    id: "verified",
    label: "Suspicious & Spam Listings · Automatically Blocked",
    sublabel: "Strips fake links and misleading text before any application runs",
  },
];

export function ScrollWalkthrough() {
  const [presetId, setPresetId] = useState<string>("tidy");
  const [postText, setPostText] = useState<string>(POST_PRESETS[0].text);
  const [skillsInput, setSkillsInput] = useState<string>(
    "Python, FastAPI, PostgreSQL, Docker, React"
  );
  const [maxExp, setMaxExp] = useState<number>(2);
  const [matchScenario, setMatchScenario] = useState<MatchScenarioId>("strong");
  const [alertChannel, setAlertChannel] = useState<"email" | "whatsapp">("email");

  const parsed = useMemo(
    () => parseJobSnippet(postText, skillsInput, maxExp),
    [postText, skillsInput, maxExp]
  );

  return (
    <div id="walkthrough" className="bg-slate-50 text-slate-900 overflow-x-clip">
      {/* Section Header */}
      <div className="mx-auto max-w-7xl px-4 pt-14 pb-6 sm:pt-20 sm:pb-8 sm:px-6 lg:px-8">
        <div className="max-w-2xl">
          <div className="text-xs font-bold uppercase tracking-widest text-violet-600">
            How Your Agent Works For You
          </div>
          <h2 className="mt-2 text-3xl font-bold tracking-tight text-[#14181f] sm:text-4xl">
            From discovering openings to landed interviews — without busywork
          </h2>
          <p className="mt-3 text-base text-slate-600">
            Try the interactive tools below to see how your career agent checks job fit, filters
            out noise, and keeps you informed in real time.
          </p>
        </div>
      </div>

      {/* STEP 01: Interactive Job Fit Checker */}
      <section id="parser" className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid items-start gap-8 sm:gap-10 lg:grid-cols-2 lg:gap-12">
          <div className="min-w-0 space-y-5">
            <div className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-1 text-xs font-bold text-slate-700">
              <span className="text-violet-600">STEP 01</span> · Instant Fit Checker
            </div>
            <h3 className="text-3xl font-bold tracking-tight text-[#14181f]">
              Paste any job post — see your fit in seconds
            </h3>
            <p className="text-sm leading-relaxed text-slate-600">
              Whether you find a listing on LinkedIn or a company careers page, your agent reads
              the requirements, compares them with your skills and experience, and tells you what
              matches and what is missing.
            </p>

            {/* Presets */}
            <div className="flex flex-wrap gap-2">
              {POST_PRESETS.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => {
                    setPresetId(p.id);
                    setPostText(p.text);
                  }}
                  className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition cursor-pointer ${
                    presetId === p.id
                      ? "bg-[#14181f] text-white shadow-sm"
                      : "border border-slate-300 bg-white text-slate-700 hover:border-slate-400"
                  }`}
                >
                  {p.label}
                </button>
              ))}
            </div>

            <div className="grid gap-3 sm:grid-cols-3">
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-semibold text-slate-600">
                  Your Skills
                </label>
                <input
                  value={skillsInput}
                  onChange={(e) => setSkillsInput(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs text-slate-800 focus:border-violet-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">
                  Your Experience (yrs)
                </label>
                <input
                  type="number"
                  min={0}
                  max={15}
                  step={0.5}
                  value={maxExp}
                  onChange={(e) => setMaxExp(Number(e.target.value) || 0)}
                  className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs text-slate-800 focus:border-violet-500 focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">
                Or paste any job description to test live
              </label>
              <textarea
                rows={5}
                value={postText}
                onChange={(e) => {
                  setPresetId("custom");
                  setPostText(e.target.value);
                }}
                className="w-full rounded-xl border border-slate-300 bg-white p-3.5 text-xs text-slate-800 focus:border-violet-500 focus:outline-none"
              />
            </div>
          </div>

          {/* Right: Live Fit Breakdown Card */}
          <div className="relative min-w-0 rounded-2xl sm:rounded-3xl border border-slate-200 bg-white p-4 sm:p-6 shadow-xl shadow-slate-900/5">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
              <span className="text-xs font-semibold text-violet-600">
                Role Breakdown · Live Preview
              </span>
              <span
                className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                  parsed.expOk
                    ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                    : "bg-rose-50 text-rose-700 border border-rose-200"
                }`}
              >
                {parsed.expOk ? `${parsed.estScore}% Match` : "Skipped · Over-Experienced"}
              </span>
            </div>

            <div className="space-y-2.5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="rounded-md bg-amber-100 px-2 py-1 font-medium text-amber-900 break-words">
                  Company: {parsed.company}
                </span>
                <span className="italic text-slate-400">employer</span>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="rounded-md bg-rose-100 px-2 py-1 font-medium text-rose-900 break-words">
                  Role: {parsed.role}
                </span>
                <span className="italic text-slate-400">position</span>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="rounded-md bg-emerald-100 px-2 py-1 font-medium text-emerald-900 break-words">
                  Location: {parsed.location}
                </span>
                <span className="italic text-slate-400">remote / nearby</span>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span
                  className={`rounded-md px-2 py-1 font-medium ${
                    parsed.expOk
                      ? "bg-sky-100 text-sky-900"
                      : "bg-rose-100 text-rose-900 line-through"
                  }`}
                >
                  {parsed.expLabel}
                </span>
                <span className="italic text-slate-400">
                  {parsed.expOk ? "eligible ✓" : "above limit ✗"}
                </span>
              </div>

              <div className="flex items-start justify-between gap-4 pt-1">
                <div className="flex flex-wrap gap-1.5">
                  {parsed.foundSkills.length === 0 ? (
                    <span className="text-slate-400">No specific skill keywords listed</span>
                  ) : (
                    parsed.foundSkills.map((sk) => {
                      const has = parsed.matchedSkills.includes(sk);
                      return (
                        <span
                          key={sk}
                          className={`rounded-md border px-2 py-0.5 font-semibold ${
                            has
                              ? "border-emerald-300 bg-emerald-50 text-emerald-800"
                              : "border-rose-300 bg-rose-50 text-rose-800"
                          }`}
                        >
                          {sk}
                        </span>
                      );
                    })
                  )}
                </div>
                <span className="italic text-slate-400 shrink-0">skills match</span>
              </div>

              <div className="flex items-center justify-between gap-4 pt-1">
                <span className="truncate rounded-md bg-orange-100 px-2 py-1 font-mono text-[11px] text-orange-900">
                  {parsed.applyUrl}
                </span>
                <span className="italic text-slate-400 shrink-0">verified link</span>
              </div>
            </div>

            <div className="mt-5 rounded-xl border border-slate-100 bg-slate-50 p-3.5 text-xs">
              <div className="font-semibold text-slate-800">
                {parsed.expOk ? (
                  <>
                    You already cover{" "}
                    <span className="text-emerald-700">
                      {parsed.matchedSkills.length} of {parsed.foundSkills.length}
                    </span>{" "}
                    key skills.{" "}
                    {parsed.missingSkills.length > 0 && (
                      <span className="text-rose-700">
                        Skill gaps to highlight or learn: {parsed.missingSkills.join(", ")}.
                      </span>
                    )}
                  </>
                ) : (
                  <span className="text-rose-700">
                    Automatically skipped ({parsed.minExpRequired}+ yrs required exceeds your{" "}
                    {maxExp} yr filter) so you only focus on roles you can win.
                  </span>
                )}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* STEP 02: Honest Matching & Safety Guard */}
      <section id="scoring" className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="grid items-center gap-8 sm:gap-10 lg:grid-cols-2 lg:gap-12">
          <div className="min-w-0 space-y-5">
            <div className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-1 text-xs font-bold text-slate-700">
              <span className="text-violet-600">STEP 02</span> · Transparent Match Scoring
            </div>
            <h3 className="text-3xl font-bold tracking-tight text-[#14181f]">
              Apply only where you actually stand a chance
            </h3>
            <p className="text-sm leading-relaxed text-slate-600">
              No inflated scores or random mass-blasting. Your agent evaluates skills, role
              alignment, experience level, commute/remote fit, and compensation transparently before
              recommending an application.
            </p>

            <div className="space-y-2.5">
              {MATCH_SCENARIOS.map((sc) => {
                const active = matchScenario === sc.id;
                return (
                  <button
                    key={sc.id}
                    type="button"
                    onClick={() => setMatchScenario(sc.id)}
                    className={`w-full rounded-2xl border p-4 text-left transition cursor-pointer ${
                      active
                        ? "border-[#14181f] bg-white shadow-md"
                        : "border-slate-200 bg-white/70 hover:border-slate-300"
                    }`}
                  >
                    <div className="flex items-center gap-2.5 text-sm font-semibold text-slate-900">
                      <span
                        className={`h-3 w-3 rounded-full border-2 ${
                          active ? "border-violet-600 bg-violet-600" : "border-slate-400"
                        }`}
                      />
                      {sc.label}
                    </div>
                    <div className="mt-1 pl-5 text-xs text-slate-500">{sc.sublabel}</div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Right Inspection Card */}
          <div className="relative min-w-0 rounded-2xl sm:rounded-3xl border border-slate-200 bg-white p-4 sm:p-6 shadow-xl shadow-slate-900/5">
            {matchScenario === "strong" && (
              <div className="space-y-4">
                <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                  <div>
                    <div className="text-sm font-bold text-slate-900">
                      Backend Engineer · Acme Cloud
                    </div>
                    <div className="text-xs text-slate-500">
                      Remote · Tailored resume &amp; outreach ready
                    </div>
                  </div>
                  <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-bold text-emerald-800">
                    92 / 100 · Strong Match
                  </span>
                </div>
                {[
                  { name: "Technical Skills", weight: "30%", score: 29, max: 30 },
                  { name: "Role Relevance", weight: "25%", score: 24, max: 25 },
                  { name: "Experience Fit", weight: "15%", score: 15, max: 15 },
                  { name: "Location & Remote Fit", weight: "15%", score: 15, max: 15 },
                  { name: "Education Match", weight: "10%", score: 5, max: 10 },
                  { name: "Salary Alignment", weight: "5%", score: 4, max: 5 },
                ].map((c) => (
                  <div key={c.name} className="space-y-1">
                    <div className="flex justify-between text-xs">
                      <span className="font-medium text-slate-700">
                        {c.name} <span className="text-slate-400">({c.weight})</span>
                      </span>
                      <span className="font-mono font-semibold text-slate-900">
                        {c.score}/{c.max}
                      </span>
                    </div>
                    <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-violet-500 to-sky-500"
                        style={{ width: `${(c.score / c.max) * 100}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            )}

            {matchScenario === "filtered" && (
              <div className="space-y-4">
                <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                  <div className="text-sm font-bold text-slate-900">
                    Principal Architect · Enterprise Core
                  </div>
                  <span className="rounded-full bg-rose-100 px-3 py-1 text-xs font-bold text-rose-800">
                    Skipped · Out of Scope
                  </span>
                </div>
                <div className="rounded-2xl border border-rose-200 bg-rose-50/70 p-4 text-xs text-rose-900 space-y-2">
                  <div className="font-bold flex items-center gap-1.5">
                    <Filter className="h-4 w-4" />
                    Filtered By Your Preferences
                  </div>
                  <p>
                    • Requires <strong>8+ years</strong> experience (above your <strong>2-year</strong> filter).
                  </p>
                  <p>• Onsite New York only (outside your Remote &amp; local radius).</p>
                </div>
                <div className="rounded-xl bg-slate-50 p-3 text-xs text-slate-600">
                  Result: Kept out of your auto-apply queue so your agent only spends effort on realistic, high-response opportunities.
                </div>
              </div>
            )}

            {matchScenario === "verified" && (
              <div className="space-y-4">
                <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                  <div className="text-sm font-bold text-slate-900">
                    Employer &amp; Link Safety Shield
                  </div>
                  <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-bold text-emerald-800 flex items-center gap-1">
                    <ShieldCheck className="h-3.5 w-3.5" />
                    Verified Clean
                  </span>
                </div>
                <div className="space-y-2.5 text-xs">
                  <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-slate-700">
                    Every discovered job link is verified before you see it:
                  </div>
                  <div className="rounded-lg bg-emerald-50 border border-emerald-200 p-3 text-emerald-900">
                    ✓ Real company career page or verified hiring team email confirmed
                  </div>
                  <div className="rounded-lg bg-emerald-50 border border-emerald-200 p-3 text-emerald-900">
                    ✓ Duplicate reposts merged so you never accidentally apply twice
                  </div>
                  <div className="rounded-lg bg-emerald-50 border border-emerald-200 p-3 text-emerald-900">
                    ✓ Suspicious redirects and spam listings blocked automatically
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      </section>

      {/* STEP 03: Instant Email & WhatsApp Alert Preview */}
      <section id="alerts" className="mx-auto max-w-7xl px-4 py-10 pb-16 sm:py-12 sm:pb-20 sm:px-6 lg:px-8">
        <div className="rounded-2xl sm:rounded-3xl border border-slate-200 bg-white p-4 sm:p-6 shadow-xl shadow-slate-900/5 md:p-10">
          <div className="grid items-center gap-8 sm:gap-10 lg:grid-cols-2">
            <div className="min-w-0 space-y-5">
              <div className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-bold text-slate-700">
                <span className="text-violet-600">STEP 03</span> · Stay Updated Anywhere
              </div>
              <h3 className="text-3xl font-bold tracking-tight text-[#14181f]">
                Be first to apply, with receipts for every submission
              </h3>
              <p className="text-sm leading-relaxed text-slate-600">
                Get instant Email or WhatsApp notifications when high-fit jobs go live — plus
                automatic confirmation receipts whenever your agent submits an application so you
                can track everything straight from your inbox.
              </p>

              <div className="flex flex-wrap gap-2.5">
                <button
                  type="button"
                  onClick={() => setAlertChannel("email")}
                  className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold transition cursor-pointer ${
                    alertChannel === "email"
                      ? "bg-violet-600 text-white shadow-md shadow-violet-500/25"
                      : "border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  <Mail className="h-4 w-4" /> Email Updates &amp; Receipts
                </button>
                <button
                  type="button"
                  onClick={() => setAlertChannel("whatsapp")}
                  className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold transition cursor-pointer ${
                    alertChannel === "whatsapp"
                      ? "bg-emerald-600 text-white shadow-md shadow-emerald-500/25"
                      : "border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  <MessageSquare className="h-4 w-4" /> WhatsApp Alerts
                </button>
              </div>

              <div className="flex flex-wrap gap-2 text-[11px] font-medium text-slate-600">
                <span className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1">
                  ✓ Respects quiet hours
                </span>
                <span className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1">
                  ✓ Zero duplicate alerts
                </span>
                <span className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1">
                  ✓ Proof emailed on every apply
                </span>
              </div>
            </div>

            {/* Preview Frame */}
            <div className="rounded-2xl border border-slate-200 bg-slate-50 p-5">
              {alertChannel === "email" ? (
                <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3 text-xs shadow-sm">
                  <div className="border-b border-slate-100 pb-2">
                    <div className="text-[11px] text-slate-400">
                      Subject: Applied (92% Match) · Full-Stack AI Engineer at Acme Cloud
                    </div>
                  </div>
                  <div className="text-base font-bold text-slate-900">
                    Application Submitted — Acme Cloud
                  </div>
                  <div className="text-slate-600">
                    <strong>Match Score:</strong> 92/100 · <strong>Work Mode:</strong> Remote ·{" "}
                    <strong>Status:</strong> Sent with Tailored Resume
                  </div>
                  <ul className="list-disc pl-4 space-y-1 text-slate-700">
                    <li>Highlighted your matching Python, React, and AI workflow experience.</li>
                    <li>Included your verified LinkedIn, GitHub, and portfolio links.</li>
                  </ul>
                  <div className="pt-1">
                    <span className="inline-flex items-center gap-1 rounded-lg bg-violet-600 px-3 py-1.5 font-semibold text-white">
                      View Job &amp; Application Record →
                    </span>
                  </div>
                </div>
              ) : (
                <div className="mx-auto max-w-sm rounded-2xl border border-emerald-200 bg-[#e9fbe9] p-4 text-xs text-slate-800 shadow-sm space-y-2">
                  <div className="flex items-center justify-between text-[11px] font-bold text-emerald-800">
                    <span>AutoApplyAgent Alert</span>
                    <span>Just now ✓✓</span>
                  </div>
                  <div className="font-bold text-slate-900">New 92% Match Found Nearby</div>
                  <div>
                    Full-Stack AI Developer
                    <br />
                    Tech Labs · Mohali (8 km away)
                    <br />
                    <strong>Auto-apply ready</strong>
                  </div>
                  <div className="text-slate-700">
                    Why you stand out:
                    <br />• Strong overlap in AI agents &amp; full-stack delivery
                    <br />• Matches your salary &amp; commute preferences
                  </div>
                  <div className="font-medium text-emerald-800 underline">
                    Tap to review or apply in 1 click →
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </section>

      {/* Dark 5-Step Journey Section */}
      <section id="pipeline" className="relative bg-[#0b0f17] text-slate-100 py-20 overflow-hidden">
        <div className="pointer-events-none absolute inset-0 bg-dots-dark" />
        <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-2xl text-center">
            <div className="text-xs font-bold uppercase tracking-widest text-sky-400">
              Your Job Search On Autopilot
            </div>
            <h2 className="mt-2 text-3xl font-bold tracking-tight text-white sm:text-4xl">
              What happens every day behind the scenes
            </h2>
            <p className="mt-3 text-sm text-slate-400">
              You set your roles, location, and resume once. Your agent handles the repetitive work
              from start to finish.
            </p>
          </div>

          <div className="relative mt-14 grid gap-4 md:grid-cols-5">
            {[
              {
                num: "01",
                title: "Discover",
                desc: "Continuously finds fresh remote & nearby openings matching your career goals",
                icon: Radar,
              },
              {
                num: "02",
                title: "Clean",
                desc: "Merges repeat reposts across sites so your list stays crisp and accurate",
                icon: Compass,
              },
              {
                num: "03",
                title: "Filter",
                desc: "Screens out wrong experience levels, unwanted roles, and far locations",
                icon: Filter,
              },
              {
                num: "04",
                title: "Tailor",
                desc: "Boosts ATS keywords on your resume and crafts concise hiring manager notes",
                icon: FileCheck2,
              },
              {
                num: "05",
                title: "Apply & Notify",
                desc: "Submits qualifying applications and sends instant confirmation to your inbox",
                icon: Bell,
              },
            ].map((node) => {
              const Icon = node.icon;
              return (
                <div
                  key={node.num}
                  className="relative rounded-2xl border border-white/10 bg-white/5 p-5 backdrop-blur transition hover:border-violet-400/50 hover:bg-white/[0.08]"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-xs font-bold text-violet-400">
                      {node.num}
                    </span>
                    <div className="rounded-lg bg-sky-500/15 p-2 text-sky-300">
                      <Icon className="h-4 w-4" />
                    </div>
                  </div>
                  <div className="mt-4 text-base font-bold text-white">{node.title}</div>
                  <div className="mt-1 text-xs leading-relaxed text-slate-400">{node.desc}</div>
                </div>
              );
            })}
          </div>

          <div className="mt-10 flex flex-wrap justify-center gap-2.5 text-xs text-slate-300">
            {[
              "Remote + Nearby city radius",
              "Custom resume per job",
              "Human-sounding recruiter emails",
              "Instant inbox receipts",
              "Full control anytime",
            ].map((pill) => (
              <span
                key={pill}
                className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/5 px-3.5 py-1.5"
              >
                <Check className="h-3.5 w-3.5 text-emerald-400" />
                {pill}
              </span>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
}
