"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowUpRight, Trash2 } from "lucide-react";
import { apiFetch, JobSummary } from "@/lib/api";
import { Badge, Button, Card } from "@/components/ui";
import { scoreBadgeColor } from "@/lib/utils";

export default function SavedJobsPage() {
  const qc = useQueryClient();
  const { data: jobs = [], isLoading } = useQuery({
    queryKey: ["saved-jobs"],
    queryFn: () => apiFetch<JobSummary[]>("/jobs?saved_only=true"),
  });

  const unsaveMutation = useMutation({
    mutationFn: (id: string) => apiFetch(`/jobs/${id}/save`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["saved-jobs"] }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Saved Jobs</h1>
        <p className="text-sm text-slate-400">Bookmarked roles you want to review or apply to.</p>
      </div>

      {isLoading ? (
        <div className="text-sm text-slate-400">Loading saved jobs...</div>
      ) : jobs.length === 0 ? (
        <Card className="p-8 text-center text-sm text-slate-400">
          No saved jobs yet. Bookmark opportunities from{" "}
          <Link href="/jobs" className="text-sky-400 underline">
            Discover Jobs
          </Link>
          .
        </Card>
      ) : (
        <div className="space-y-3">
          {jobs.map((job) => (
            <Card key={job.id} className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <Link
                    href={`/jobs/${job.id}`}
                    className="font-semibold text-white hover:text-sky-400"
                  >
                    {job.title}
                  </Link>
                  {job.match_score !== null && (
                    <Badge className={scoreBadgeColor(job.match_score)}>
                      {Math.round(job.match_score)}%
                    </Badge>
                  )}
                </div>
                <div className="text-xs text-slate-400">
                  {job.company} · {job.location || "Unspecified"}
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Button variant="ghost" onClick={() => unsaveMutation.mutate(job.id)}>
                  <Trash2 className="h-4 w-4" /> Remove
                </Button>
                <a
                  href={job.apply_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 rounded-lg bg-sky-500 px-3 py-1.5 text-sm font-medium text-slate-950"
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
