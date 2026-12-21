"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, ExternalLink, Mail, ShieldCheck } from "lucide-react";
import { apiFetch, ApplicationRecord, JobSummary } from "@/lib/api";
import { Badge, Card } from "@/components/ui";
import { formatRelativeTime, scoreBadgeColor } from "@/lib/utils";

const STATUSES = ["new", "viewed", "saved", "applied", "interviewing", "rejected", "archived"];

export default function ApplicationsPage() {
  const qc = useQueryClient();
  const [filterTab, setFilterTab] = useState<"applied_only" | "saved" | "all">("applied_only");

  const { data: trackedApps = [], isLoading: trackedLoading } = useQuery({
    queryKey: ["tracked-applications", filterTab],
    queryFn: () =>
      apiFetch<ApplicationRecord[]>(
        filterTab === "applied_only"
          ? "/jobs/applications?status_filter=applied_only"
          : "/jobs/applications"
      ),
    enabled: filterTab === "applied_only",
  });

  const { data: allJobs = [], isLoading: allLoading } = useQuery({
    queryKey: ["jobs-tracking", filterTab],
    queryFn: () =>
      apiFetch<JobSummary[]>(filterTab === "saved" ? "/jobs?saved_only=true&limit=100" : "/jobs?limit=100"),
    enabled: filterTab !== "applied_only",
  });

  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      apiFetch(`/jobs/${id}/status`, {
        method: "PUT",
        body: JSON.stringify({ status, notes: "" }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["tracked-applications"] });
      qc.invalidateQueries({ queryKey: ["jobs-tracking"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  const isLoading = filterTab === "applied_only" ? trackedLoading : allLoading;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white">Applications &amp; Official Proof</h1>
          <p className="text-sm text-slate-400">
            Verify submitted HR emails (with automatic Gmail BCC receipt &amp; Brevo Message ID),
            Playwright submissions, and stage progression.
          </p>
        </div>

        <div className="flex flex-wrap rounded-lg border border-slate-800 bg-[#0e1420] p-1 text-xs">
          <button
            type="button"
            onClick={() => setFilterTab("applied_only")}
            className={`rounded-md px-3 py-1.5 font-medium cursor-pointer ${
              filterTab === "applied_only"
                ? "bg-emerald-500/20 text-emerald-300"
                : "text-slate-400 hover:text-white"
            }`}
          >
            Applied &amp; Verified
          </button>
          <button
            type="button"
            onClick={() => setFilterTab("saved")}
            className={`rounded-md px-3 py-1.5 font-medium cursor-pointer ${
              filterTab === "saved" ? "bg-sky-500/20 text-sky-300" : "text-slate-400 hover:text-white"
            }`}
          >
            Saved
          </button>
          <button
            type="button"
            onClick={() => setFilterTab("all")}
            className={`rounded-md px-3 py-1.5 font-medium cursor-pointer ${
              filterTab === "all" ? "bg-sky-500/20 text-sky-300" : "text-slate-400 hover:text-white"
            }`}
          >
            All Tracked Jobs
          </button>
        </div>
      </div>

      <div className="rounded-xl border border-sky-500/20 bg-sky-500/5 px-4 py-3 text-xs text-sky-200 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Mail className="h-4 w-4 text-sky-400 shrink-0" />
          <span>
            Outgoing HR emails automatically send a <strong>BCC confirmation copy</strong> to your
            registered Gmail and store the Brevo Message ID. You can also check{" "}
            <strong>Brevo → Transactional → Logs</strong>.
          </span>
        </div>
        <Link href="/agent?tab=history" className="text-sky-300 font-semibold hover:underline">
          View Run History &amp; Screenshots →
        </Link>
      </div>

      {isLoading ? (
        <div className="text-sm text-slate-400">Loading applications...</div>
      ) : filterTab === "applied_only" ? (
        trackedApps.length === 0 ? (
          <Card className="p-8 text-center text-sm text-slate-400">
            No applied jobs yet. Use{" "}
            <Link href="/agent" className="text-sky-400 underline">
              Agent Studio
            </Link>{" "}
            or the Agent Command Chat to email HR or submit career-page forms.
          </Card>
        ) : (
          <>
            <div className="space-y-3 md:hidden">
              {trackedApps.map((app) => (
                <Card key={app.job_id} className="space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <Link
                        href={`/jobs/${app.job_id}`}
                        className="block font-medium text-white hover:text-sky-400 break-words"
                      >
                        {app.title}
                      </Link>
                      <div className="mt-0.5 text-xs text-slate-400">
                        {app.company} · {formatRelativeTime(app.applied_at || app.updated_at)}
                      </div>
                    </div>
                    {app.match_score !== null && (
                      <Badge className={`${scoreBadgeColor(app.match_score)} shrink-0`}>
                        {Math.round(app.match_score)}%
                      </Badge>
                    )}
                  </div>

                  <div className="space-y-1.5 text-xs">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge className="border-emerald-500/30 bg-emerald-500/10 text-emerald-300">
                        <CheckCircle2 className="mr-1 h-3 w-3" />
                        {app.method === "email_apply"
                          ? "HR Email Sent"
                          : app.method === "auto_apply"
                            ? "Playwright Form"
                            : "Marked Applied"}
                      </Badge>
                      {app.bcc_copy && (
                        <Badge className="border-sky-500/30 bg-sky-500/10 text-sky-300">
                          <ShieldCheck className="mr-1 h-3 w-3" />
                          Gmail BCC Copy
                        </Badge>
                      )}
                    </div>
                    {app.recipient_email && (
                      <div className="text-slate-300 break-all">To: {app.recipient_email}</div>
                    )}
                    {app.provider_message_id && (
                      <div className="font-mono text-[11px] text-slate-400 break-all">
                        Brevo ID: {app.provider_message_id}
                      </div>
                    )}
                    {app.notes && !app.delivery_summary && (
                      <div className="text-slate-400">{app.notes}</div>
                    )}
                  </div>

                  <div className="flex items-center justify-between gap-2 border-t border-slate-800 pt-2.5 text-xs">
                    <a
                      href={app.apply_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-sky-400 hover:underline"
                    >
                      Listing <ExternalLink className="h-3 w-3" />
                    </a>
                    <select
                      value={app.status}
                      onChange={(e) =>
                        statusMutation.mutate({ id: app.job_id, status: e.target.value })
                      }
                      className="rounded-md border border-slate-700 bg-[#0b0f17] px-2.5 py-1.5 text-xs text-slate-200"
                    >
                      {STATUSES.map((s) => (
                        <option key={s} value={s}>
                          {s}
                        </option>
                      ))}
                    </select>
                  </div>
                </Card>
              ))}
            </div>

            <Card className="hidden md:block overflow-x-auto p-0">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
                  <tr>
                    <th className="px-4 py-3">Role &amp; Company</th>
                    <th className="px-4 py-3">Match</th>
                    <th className="px-4 py-3">Delivery Proof</th>
                    <th className="px-4 py-3">Applied</th>
                    <th className="px-4 py-3">Stage</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {trackedApps.map((app) => (
                    <tr key={app.job_id}>
                      <td className="px-4 py-3">
                        <Link
                          href={`/jobs/${app.job_id}`}
                          className="font-medium text-white hover:text-sky-400"
                        >
                          {app.title}
                        </Link>
                        <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-slate-400">
                          <span>{app.company}</span>
                          <a
                            href={app.apply_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 text-sky-400 hover:underline"
                          >
                            Listing <ExternalLink className="h-3 w-3" />
                          </a>
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        {app.match_score !== null ? (
                          <Badge className={scoreBadgeColor(app.match_score)}>
                            {Math.round(app.match_score)}%
                          </Badge>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td className="px-4 py-3 text-xs space-y-1">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Badge className="border-emerald-500/30 bg-emerald-500/10 text-emerald-300">
                            <CheckCircle2 className="mr-1 h-3 w-3" />
                            {app.method === "email_apply"
                              ? "HR Email Sent"
                              : app.method === "auto_apply"
                                ? "Playwright Form"
                                : "Marked Applied"}
                          </Badge>
                          {app.bcc_copy && (
                            <Badge className="border-sky-500/30 bg-sky-500/10 text-sky-300">
                              <ShieldCheck className="mr-1 h-3 w-3" />
                              Gmail BCC Copy
                            </Badge>
                          )}
                        </div>
                        {app.recipient_email && (
                          <div className="text-slate-300">To: {app.recipient_email}</div>
                        )}
                        {app.provider_message_id && (
                          <div className="font-mono text-[11px] text-slate-400">
                            Brevo ID: {app.provider_message_id}
                          </div>
                        )}
                        {app.notes && !app.delivery_summary && (
                          <div className="text-slate-400">{app.notes}</div>
                        )}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-400">
                        {formatRelativeTime(app.applied_at || app.updated_at)}
                      </td>
                      <td className="px-4 py-3">
                        <select
                          value={app.status}
                          onChange={(e) =>
                            statusMutation.mutate({ id: app.job_id, status: e.target.value })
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
          </>
        )
      ) : allJobs.length === 0 ? (
        <Card className="p-8 text-center text-sm text-slate-400">
          No opportunities found in this view.
        </Card>
      ) : (
        <>
          <div className="space-y-3 md:hidden">
            {allJobs.map((job) => (
              <Card key={job.id} className="space-y-2.5">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <Link
                      href={`/jobs/${job.id}`}
                      className="block font-medium text-white hover:text-sky-400 break-words"
                    >
                      {job.title}
                    </Link>
                    <div className="text-xs text-slate-400">{job.company}</div>
                  </div>
                  {job.match_score !== null && (
                    <Badge className={`${scoreBadgeColor(job.match_score)} shrink-0`}>
                      {Math.round(job.match_score)}%
                    </Badge>
                  )}
                </div>
                <div className="flex justify-end border-t border-slate-800 pt-2">
                  <select
                    value={job.application_status}
                    onChange={(e) =>
                      statusMutation.mutate({ id: job.id, status: e.target.value })
                    }
                    className="rounded-md border border-slate-700 bg-[#0b0f17] px-2.5 py-1.5 text-xs text-slate-200"
                  >
                    {STATUSES.map((s) => (
                      <option key={s} value={s}>
                        {s}
                      </option>
                    ))}
                  </select>
                </div>
              </Card>
            ))}
          </div>

          <Card className="hidden md:block overflow-x-auto p-0">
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
                {allJobs.map((job) => (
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
        </>
      )}
    </div>
  );
}
