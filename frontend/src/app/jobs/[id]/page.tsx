"use client";

import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowUpRight, Bookmark, CheckCircle2, XCircle } from "lucide-react";
import { apiFetch, JobDetail } from "@/lib/api";
import { Badge, Button, Card } from "@/components/ui";
import { formatRelativeTime, scoreBadgeColor } from "@/lib/utils";

const STATUS_OPTIONS = [
  "new",
  "viewed",
  "saved",
  "applied",
  "interviewing",
  "rejected",
  "archived",
];

export default function JobDetailPage() {
  const params = useParams<{ id: string }>();
  const jobId = params.id;
  const qc = useQueryClient();

  const { data: job, isLoading } = useQuery({
    queryKey: ["job", jobId],
    queryFn: () => apiFetch<JobDetail>(`/jobs/${jobId}`),
  });

  const saveMutation = useMutation({
    mutationFn: (saved: boolean) =>
      apiFetch(`/jobs/${jobId}/save`, { method: saved ? "DELETE" : "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["job", jobId] }),
  });

  const statusMutation = useMutation({
    mutationFn: (status: string) =>
      apiFetch(`/jobs/${jobId}/status`, {
        method: "PUT",
        body: JSON.stringify({ status, notes: "" }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["job", jobId] }),
  });

  if (isLoading || !job) {
    return <div className="text-sm text-slate-400">Loading job analysis...</div>;
  }

  return (
    <div className="space-y-6">
      <Card className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0 space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl sm:text-2xl font-bold text-white break-words">{job.title}</h1>
            {job.match_score !== null && (
              <Badge className={scoreBadgeColor(job.match_score)}>
                {Math.round(job.match_score)}/100 Match
              </Badge>
            )}
          </div>
          <p className="text-sm text-slate-300">
            {job.company} · {job.location || "Location unspecified"} ·{" "}
            {job.workplace_type || "Unspecified"} · {job.employment_type || "Unspecified"}
          </p>
          <p className="text-xs text-slate-400">
            Sources: {job.sources_found.join(", ")} · Discovered{" "}
            {formatRelativeTime(job.discovered_at)}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={job.application_status}
            onChange={(e) => statusMutation.mutate(e.target.value)}
            className="rounded-lg border border-slate-700 bg-[#0b0f17] px-3 py-2 text-sm text-slate-200"
          >
            {STATUS_OPTIONS.map((st) => (
              <option key={st} value={st}>
                Status: {st}
              </option>
            ))}
          </select>
          <Button
            variant={job.is_saved ? "primary" : "secondary"}
            onClick={() => saveMutation.mutate(job.is_saved)}
          >
            <Bookmark className="h-4 w-4" />
            {job.is_saved ? "Saved" : "Save"}
          </Button>
          <a
            href={job.apply_url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 rounded-lg bg-sky-500 px-4 py-2 text-sm font-medium text-slate-950 hover:bg-sky-400"
          >
            Apply Now <ArrowUpRight className="h-4 w-4" />
          </a>
        </div>
      </Card>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="space-y-4 lg:col-span-1">
          <h2 className="text-sm font-semibold text-white">AI Match Breakdown</h2>
          {job.explanation.length > 0 && (
            <ul className="space-y-1.5 text-xs text-slate-300 list-disc pl-4">
              {job.explanation.map((line, i) => (
                <li key={i}>{line}</li>
              ))}
            </ul>
          )}

          <div className="space-y-2 pt-2">
            {Object.entries(job.score_breakdown || {}).map(([k, v]) => (
              <div key={k} className="flex items-center justify-between text-xs">
                <span className="capitalize text-slate-400">{k.replaceAll("_", " ")}</span>
                <span className="font-mono text-slate-200">{Number(v).toFixed(1)}</span>
              </div>
            ))}
          </div>

          <div className="space-y-2 border-t border-slate-800 pt-3">
            <div className="text-xs font-medium text-emerald-300 flex items-center gap-1.5">
              <CheckCircle2 className="h-3.5 w-3.5" /> Matched Skills
            </div>
            <div className="flex flex-wrap gap-1.5">
              {job.matched_skills.length > 0 ? (
                job.matched_skills.map((s) => <Badge key={s}>{s}</Badge>)
              ) : (
                <span className="text-xs text-slate-500">None detected</span>
              )}
            </div>

            <div className="text-xs font-medium text-amber-300 flex items-center gap-1.5 pt-2">
              <XCircle className="h-3.5 w-3.5" /> Missing / Unverified
            </div>
            <div className="flex flex-wrap gap-1.5">
              {job.missing_skills.length > 0 ? (
                job.missing_skills.map((s) => <Badge key={s}>{s}</Badge>)
              ) : (
                <span className="text-xs text-slate-500">None</span>
              )}
            </div>
          </div>
        </Card>

        <Card className="lg:col-span-2">
          <h2 className="mb-3 text-sm font-semibold text-white">Sanitized Job Description</h2>
          <div className="whitespace-pre-wrap break-words text-sm leading-relaxed text-slate-300">
            {job.description || "No full description provided by source."}
          </div>
        </Card>
      </div>
    </div>
  );
}
