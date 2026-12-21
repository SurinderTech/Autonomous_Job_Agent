"use client";

import Link from "next/link";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowUpRight, Bookmark, RefreshCw, Search } from "lucide-react";
import { apiFetch, JobSummary } from "@/lib/api";
import { Badge, Button, Card, Input } from "@/components/ui";
import { formatRelativeTime, scoreBadgeColor } from "@/lib/utils";

export default function DiscoverJobsPage() {
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [minScore, setMinScore] = useState("0");

  const { data: jobs = [], isLoading } = useQuery({
    queryKey: ["jobs", search, minScore],
    queryFn: () => {
      const params = new URLSearchParams();
      if (search.trim()) params.set("q", search.trim());
      if (Number(minScore) > 0) params.set("min_score", minScore);
      return apiFetch<JobSummary[]>(`/jobs?${params.toString()}`);
    },
  });

  const saveMutation = useMutation({
    mutationFn: ({ id, saved }: { id: string; saved: boolean }) =>
      apiFetch(`/jobs/${id}/save`, { method: saved ? "DELETE" : "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["jobs"] }),
  });

  const recomputeMutation = useMutation({
    mutationFn: () => apiFetch("/matches/recompute", { method: "POST" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["jobs"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Discover Jobs</h1>
          <p className="text-sm text-slate-400">
            Deduplicated opportunities ranked against your skills and preferences.
          </p>
        </div>
        <Button
          variant="secondary"
          onClick={() => recomputeMutation.mutate()}
          disabled={recomputeMutation.isPending}
        >
          <RefreshCw className="h-4 w-4" />
          {recomputeMutation.isPending ? "Scoring..." : "Recompute Scores"}
        </Button>
      </div>

      <Card className="flex flex-col sm:flex-row sm:items-center gap-3">
        <div className="relative flex-1 min-w-0">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <Input
            className="pl-9"
            placeholder="Search role, company, or location..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <select
          value={minScore}
          onChange={(e) => setMinScore(e.target.value)}
          className="w-full sm:w-auto rounded-lg border border-slate-700 bg-[#0b0f17] px-3 py-2 text-sm text-slate-200"
        >
          <option value="0">All match scores</option>
          <option value="50">Score 50+</option>
          <option value="75">Score 75+ (Strong)</option>
          <option value="85">Score 85+ (Top)</option>
        </select>
      </Card>

      {isLoading ? (
        <div className="text-sm text-slate-400">Loading discovered jobs...</div>
      ) : jobs.length === 0 ? (
        <Card className="p-8 text-center text-sm text-slate-400">
          No matching jobs found. Try adjusting filters or polling a source in Sources.
        </Card>
      ) : (
        <div className="space-y-3">
          {jobs.map((job) => (
            <Card key={job.id} className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="min-w-0 space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <Link
                    href={`/jobs/${job.id}`}
                    className="text-base font-semibold text-white hover:text-sky-400"
                  >
                    {job.title}
                  </Link>
                  {job.match_score !== null && (
                    <Badge className={scoreBadgeColor(job.match_score)}>
                      {Math.round(job.match_score)}% match
                    </Badge>
                  )}
                  <Badge>{job.primary_source}</Badge>
                </div>
                <div className="text-xs text-slate-400">
                  {job.company} · {job.location || "Unspecified"} ·{" "}
                  {job.workplace_type || "workplace unknown"} ·{" "}
                  {job.employment_type || "type unknown"} · Discovered{" "}
                  {formatRelativeTime(job.discovered_at)}
                </div>
                {job.required_skills.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {job.required_skills.slice(0, 6).map((skill) => (
                      <span
                        key={skill}
                        className="rounded bg-slate-800/90 px-2 py-0.5 text-[11px] text-slate-300"
                      >
                        {skill}
                      </span>
                    ))}
                  </div>
                )}
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <Button
                  variant={job.is_saved ? "primary" : "secondary"}
                  onClick={() => saveMutation.mutate({ id: job.id, saved: job.is_saved })}
                >
                  <Bookmark className="h-4 w-4" />
                  {job.is_saved ? "Saved" : "Save"}
                </Button>
                <a
                  href={job.apply_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 rounded-lg bg-sky-500 px-3.5 py-2 text-sm font-medium text-slate-950 hover:bg-sky-400"
                >
                  Apply <ArrowUpRight className="h-4 w-4" />
                </a>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
