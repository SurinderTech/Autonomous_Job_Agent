"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, JobSummary } from "@/lib/api";
import { Badge, Card } from "@/components/ui";
import { scoreBadgeColor } from "@/lib/utils";

const STATUSES = ["new", "viewed", "saved", "applied", "interviewing", "rejected", "archived"];

export default function ApplicationsPage() {
  const qc = useQueryClient();
  const { data: jobs = [], isLoading } = useQuery({
    queryKey: ["jobs-tracking"],
    queryFn: () => apiFetch<JobSummary[]>("/jobs?limit=100"),
  });

  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      apiFetch(`/jobs/${id}/status`, {
        method: "PUT",
        body: JSON.stringify({ status, notes: "" }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["jobs-tracking"] }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Application Tracking</h1>
        <p className="text-sm text-slate-400">
          Track opportunities across new, viewed, saved, applied, and interviewing stages.
        </p>
      </div>

      {isLoading ? (
        <div className="text-sm text-slate-400">Loading applications...</div>
      ) : jobs.length === 0 ? (
        <Card className="p-8 text-center text-sm text-slate-400">
          No tracked opportunities yet.
        </Card>
      ) : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
              <tr>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Company</th>
                <th className="px-4 py-3">Match</th>
                <th className="px-4 py-3">Stage</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {jobs.map((job) => (
                <tr key={job.id}>
                  <td className="px-4 py-3">
                    <Link href={`/jobs/${job.id}`} className="font-medium text-white hover:text-sky-400">
                      {job.title}
                    </Link>
                  </td>
                  <td className="px-4 py-3 text-slate-300">{job.company}</td>
                  <td className="px-4 py-3">
                    {job.match_score !== null ? (
                      <Badge className={scoreBadgeColor(job.match_score)}>
                        {Math.round(job.match_score)}%
                      </Badge>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <select
                      value={job.application_status}
                      onChange={(e) =>
                        statusMutation.mutate({ id: job.id, status: e.target.value })
                      }
                      className="rounded-md border border-slate-700 bg-[#0b0f17] px-2.5 py-1 text-xs text-slate-200"
                    >
                      {STATUSES.map((s) => (
                        <option key={s} value={s}>
                          {s}
                        </option>
                      ))}
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
