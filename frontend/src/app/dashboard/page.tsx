"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ArrowUpRight, Bell, Bookmark, Briefcase, Radar, Sparkles } from "lucide-react";
import { apiFetch, DashboardData } from "@/lib/api";
import { Badge, Card } from "@/components/ui";
import { formatRelativeTime, scoreBadgeColor } from "@/lib/utils";

export default function OverviewPage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => apiFetch<DashboardData>("/dashboard"),
  });

  if (isLoading) {
    return <div className="text-sm text-slate-400">Loading dashboard overview...</div>;
  }
  if (error || !data) {
    return (
      <Card className="text-sm text-rose-300">
        Failed to load dashboard. Make sure the FastAPI backend is running.
      </Card>
    );
  }

  const statCards = [
    { label: "Active Jobs", value: data.kpis.total_jobs, icon: Briefcase },
    { label: "Strong Matches (75+)", value: data.kpis.strong_matches, icon: Sparkles },
    { label: "Alerts Sent", value: data.kpis.alerts_sent, icon: Bell },
    { label: "Saved Jobs", value: data.kpis.saved_jobs, icon: Bookmark },
    { label: "Active Sources", value: data.kpis.active_sources, icon: Radar },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-white">Overview</h1>
        <p className="text-sm text-slate-400">
          Real-time job discovery, AI match scores, and alert delivery health.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {statCards.map((s) => {
          const Icon = s.icon;
          return (
            <Card key={s.label} className="flex items-center justify-between">
              <div>
                <div className="text-xs text-slate-400">{s.label}</div>
                <div className="mt-1 text-2xl font-bold text-white">{s.value}</div>
              </div>
              <div className="rounded-lg bg-sky-500/10 p-2.5 text-sky-400">
                <Icon className="h-5 w-5" />
              </div>
            </Card>
          );
        })}
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-2">
          <h2 className="mb-4 text-sm font-semibold text-white">Match Score Distribution</h2>
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.score_distribution}>
                <XAxis dataKey="range" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} allowDecimals={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0e1420",
                    borderColor: "#334155",
                    borderRadius: "8px",
                    color: "#f8fafc",
                  }}
                />
                <Bar dataKey="count" fill="#38bdf8" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="lg:col-span-3">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Top Matched Opportunities</h2>
            <Link href="/jobs" className="text-xs text-sky-400 hover:underline">
              View all jobs
            </Link>
          </div>
          {data.top_matches.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-700 p-6 text-center text-sm text-slate-400">
              No matched jobs yet. Add company monitors in{" "}
              <Link href="/sources" className="text-sky-400 underline">
                Sources
              </Link>{" "}
              and run a crawl.
            </div>
          ) : (
            <div className="space-y-3">
              {data.top_matches.map((m) => (
                <div
                  key={m.match_id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-800 bg-[#0b0f17] p-3"
                >
                  <div>
                    <Link
                      href={`/jobs/${m.job_id}`}
                      className="font-medium text-white hover:text-sky-400"
                    >
                      {m.title}
                    </Link>
                    <div className="text-xs text-slate-400">
                      {m.company} · {m.location || "Unspecified"} · {m.primary_source} ·{" "}
                      {formatRelativeTime(m.discovered_at)}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge className={scoreBadgeColor(m.overall_score)}>
                      {Math.round(m.overall_score)}% match
                    </Badge>
                    <a
                      href={m.apply_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 rounded-md border border-slate-700 px-2.5 py-1 text-xs text-slate-200 hover:border-sky-500"
                    >
                      Apply <ArrowUpRight className="h-3.5 w-3.5" />
                    </a>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
