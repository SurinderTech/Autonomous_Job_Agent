"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, Cpu, Mail, Radar, Send, Sparkles } from "lucide-react";

const CRAWL_SOURCES = [
  { name: "Greenhouse · Stripe", count: "18 roles", status: "Crawling" },
  { name: "Ashby · Linear", count: "11 roles", status: "Synced" },
  { name: "Firecrawl v2 · Remote", count: "24 hits", status: "Extracting" },
  { name: "Arbeitnow · Python", count: "53 roles", status: "Queued" },
];

const APPLY_QUEUE = [
  { role: "Backend Python Intern", company: "Acme Cloud", step: "Matched 94% · Alert Sent", active: true },
  { role: "Full-Stack Developer", company: "Nova Labs", step: "Tailoring resume fit...", active: false },
  { role: "FastAPI Engineer", company: "Datastream", step: "Applying via ATS form...", active: false },
];

export function AgentBackgroundScene() {
  const [tick, setTick] = useState(0);

  useEffect(() => {
    const id = setInterval(() => setTick((t) => (t + 1) % 4), 2200);
    return () => clearInterval(id);
  }, []);

  return (
    <div className="pointer-events-none fixed inset-0 overflow-hidden bg-[#060913] select-none">
      {/* Subtle dotted grid & deep atmospheric glows */}
      <div className="absolute inset-0 bg-dots-dark opacity-70" />
      <div className="absolute -top-32 -left-24 h-[28rem] w-[28rem] rounded-full bg-violet-600/25 blur-[110px]" />
      <div className="absolute top-1/3 -right-24 h-[30rem] w-[30rem] rounded-full bg-sky-500/20 blur-[120px]" />
      <div className="absolute -bottom-24 left-1/3 h-80 w-80 rounded-full bg-emerald-500/15 blur-[110px]" />

      {/* Top-Left Floating Card: Live Source Crawler */}
      <div className="animate-auth-drift-a absolute top-10 left-6 hidden w-80 rounded-2xl border border-white/10 bg-[#0d1527]/70 p-4 backdrop-blur-md shadow-2xl opacity-55 lg:block">
        <div className="relative overflow-hidden">
          <div className="animate-scan-beam pointer-events-none absolute inset-x-0 top-0 h-10 bg-gradient-to-b from-sky-400/20 to-transparent" />
          <div className="flex items-center justify-between border-b border-white/10 pb-2.5 text-xs">
            <span className="flex items-center gap-1.5 font-semibold text-sky-300">
              <Radar className="h-3.5 w-3.5 animate-spin" style={{ animationDuration: "6s" }} />
              Autonomous Crawler
            </span>
            <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-bold text-emerald-300">
              LIVE
            </span>
          </div>
          <div className="mt-3 space-y-2 text-[11px]">
            {CRAWL_SOURCES.map((src, idx) => {
              const active = idx === tick;
              return (
                <div
                  key={src.name}
                  className={`flex items-center justify-between rounded-lg border px-2.5 py-1.5 transition-all duration-500 ${
                    active
                      ? "border-sky-400/50 bg-sky-500/15 text-white"
                      : "border-white/5 bg-white/[0.03] text-slate-400"
                  }`}
                >
                  <span className="truncate font-medium">{src.name}</span>
                  <span className="font-mono text-[10px] text-sky-300">{src.count}</span>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Bottom-Left Floating Card: AI Match Scoring */}
      <div className="animate-auth-drift-b absolute bottom-10 left-10 hidden w-80 rounded-2xl border border-white/10 bg-[#0d1527]/70 p-4 backdrop-blur-md shadow-2xl opacity-55 lg:block">
        <div className="flex items-center justify-between text-xs pb-2.5 border-b border-white/10">
          <span className="flex items-center gap-1.5 font-semibold text-violet-300">
            <Cpu className="h-3.5 w-3.5" />
            AI Suitability Scorer
          </span>
          <span className="font-mono text-[10px] text-slate-400">OpenRouter</span>
        </div>
        <div className="mt-3 space-y-2.5 text-[11px]">
          <div>
            <div className="flex justify-between text-slate-300">
              <span>Technical Skills</span>
              <span className="font-mono text-emerald-300">96%</span>
            </div>
            <div className="mt-1 h-1.5 rounded-full bg-white/10 overflow-hidden">
              <div className="h-full w-[96%] rounded-full bg-gradient-to-r from-violet-500 to-sky-400 transition-all duration-700" />
            </div>
          </div>
          <div>
            <div className="flex justify-between text-slate-300">
              <span>Role &amp; Location Fit</span>
              <span className="font-mono text-sky-300">{88 + tick * 2}%</span>
            </div>
            <div className="mt-1 h-1.5 rounded-full bg-white/10 overflow-hidden">
              <div
                className="h-full rounded-full bg-gradient-to-r from-sky-400 to-emerald-400 transition-all duration-700"
                style={{ width: `${88 + tick * 2}%` }}
              />
            </div>
          </div>
          <div className="flex flex-wrap gap-1.5 pt-1">
            {["Python", "FastAPI", "PostgreSQL", "Docker"].map((sk) => (
              <span
                key={sk}
                className="rounded-md border border-violet-400/30 bg-violet-500/15 px-2 py-0.5 text-[10px] text-violet-200"
              >
                {sk}
              </span>
            ))}
          </div>
        </div>
      </div>

      {/* Top-Right Floating Card: Agent Working / Applying Stream */}
      <div className="animate-auth-drift-b absolute top-10 right-6 hidden w-80 rounded-2xl border border-white/10 bg-[#0d1527]/70 p-4 backdrop-blur-md shadow-2xl opacity-55 lg:block">
        <div className="flex items-center justify-between border-b border-white/10 pb-2.5 text-xs">
          <span className="flex items-center gap-1.5 font-semibold text-fuchsia-300">
            <Sparkles className="h-3.5 w-3.5" />
            Agent Workflow Queue
          </span>
          <span className="inline-flex items-center gap-1 text-[10px] text-emerald-300">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-ping" />
            Active
          </span>
        </div>
        <div className="mt-3 space-y-2 text-[11px]">
          {APPLY_QUEUE.map((item, idx) => {
            const highlighted = idx === tick % APPLY_QUEUE.length;
            return (
              <div
                key={item.role}
                className={`rounded-xl border px-3 py-2 transition-all duration-500 ${
                  highlighted
                    ? "border-violet-400/50 bg-violet-500/15 text-white"
                    : "border-white/5 bg-white/[0.03] text-slate-400"
                }`}
              >
                <div className="flex items-center justify-between font-semibold">
                  <span>{item.role}</span>
                  <CheckCircle2
                    className={`h-3.5 w-3.5 ${
                      highlighted ? "text-emerald-400" : "text-slate-600"
                    }`}
                  />
                </div>
                <div className="mt-0.5 text-[10px] text-slate-400">
                  {item.company} · <span className="text-sky-300">{item.step}</span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Bottom-Right Floating Card: Brevo & WhatsApp Delivery */}
      <div className="animate-auth-drift-a absolute bottom-10 right-10 hidden w-80 rounded-2xl border border-white/10 bg-[#0d1527]/70 p-4 backdrop-blur-md shadow-2xl opacity-55 lg:block">
        <div className="flex items-center justify-between border-b border-white/10 pb-2.5 text-xs">
          <span className="flex items-center gap-1.5 font-semibold text-emerald-300">
            <Send className="h-3.5 w-3.5" />
            Alert Dispatcher
          </span>
          <span className="text-[10px] font-mono text-slate-400">Brevo + Meta</span>
        </div>
        <div className="mt-3 space-y-2 text-[11px] text-slate-300">
          <div className="flex items-center gap-2 rounded-lg border border-emerald-400/20 bg-emerald-500/10 px-2.5 py-2">
            <Mail className="h-3.5 w-3.5 text-emerald-300 shrink-0" />
            <span className="truncate">Brevo email dispatched · 1.4s latency</span>
          </div>
          <div className="flex items-center justify-between text-[10px] text-slate-400 px-1">
            <span>Idempotency guard: ON</span>
            <span>Daily cap: 15/day</span>
          </div>
        </div>
      </div>

      {/* Soft vignette overlay so centered auth card pops crisply */}
      <div className="absolute inset-0 bg-radial from-transparent via-[#060913]/35 to-[#060913]/85" />
    </div>
  );
}
