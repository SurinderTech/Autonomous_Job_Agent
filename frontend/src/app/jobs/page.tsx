"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowUpRight,
  Bookmark,
  Check,
  Globe,
  Laptop,
  MapPin,
  RefreshCw,
  Search,
} from "lucide-react";
import { apiFetch, JobSummary } from "@/lib/api";
import { Badge, Button, Card, Input } from "@/components/ui";
import { formatRelativeTime, scoreBadgeColor } from "@/lib/utils";

export default function DiscoverJobsPage() {
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [minScore, setMinScore] = useState("65");
  const [workplaceTab, setWorkplaceTab] = useState<"all" | "remote" | "onsite_hybrid">("all");
  const [countryFilter, setCountryFilter] = useState("IN");
  const [stateFilter, setStateFilter] = useState("");
  const [locationFilter, setLocationFilter] = useState("");
  const [radiusKm, setRadiusKm] = useState("100");
  const [employmentType, setEmploymentType] = useState("");
  const [intelligentOnly, setIntelligentOnly] = useState(true);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const p = new URLSearchParams(window.location.search);
    const wp = p.get("workplace");
    if (wp === "remote" || wp === "onsite_hybrid" || wp === "all") {
      setWorkplaceTab(wp);
    }
    const cc = p.get("country");
    if (cc) setCountryFilter(cc);
    const st = p.get("state");
    if (st) setStateFilter(st);
    const loc = p.get("location");
    if (loc) setLocationFilter(loc);
    const rad = p.get("radius_km");
    if (rad) setRadiusKm(rad);
  }, []);

  const { data: jobs = [], isLoading } = useQuery({
    queryKey: [
      "jobs",
      search,
      minScore,
      workplaceTab,
      countryFilter,
      stateFilter,
      locationFilter,
      radiusKm,
      employmentType,
      intelligentOnly,
    ],
    queryFn: () => {
      const params = new URLSearchParams();
      if (search.trim()) params.set("q", search.trim());
      if (Number(minScore) > 0) params.set("min_score", minScore);
      if (workplaceTab !== "all") params.set("workplace_type", workplaceTab);
      if (workplaceTab === "onsite_hybrid") {
        if (countryFilter) params.set("country", countryFilter);
        if (stateFilter) params.set("state", stateFilter);
        if (locationFilter.trim()) params.set("location", locationFilter.trim());
        params.set("radius_km", radiusKm);
      } else if (locationFilter.trim()) {
        params.set("location", locationFilter.trim());
      }
      if (employmentType) params.set("employment_type", employmentType);
      params.set("intelligent_only", intelligentOnly ? "true" : "false");
      params.set("limit", "100");
      return apiFetch<JobSummary[]>(`/jobs?${params.toString()}`);
    },
  });

  const saveMutation = useMutation({
    mutationFn: ({ id, saved }: { id: string; saved: boolean }) =>
      apiFetch(`/jobs/${id}/save`, { method: saved ? "DELETE" : "POST" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["jobs"] });
      qc.invalidateQueries({ queryKey: ["jobs-split"] });
    },
  });

  const recomputeMutation = useMutation({
    mutationFn: () => apiFetch("/matches/recompute", { method: "POST" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["jobs"] });
      qc.invalidateQueries({ queryKey: ["jobs-split"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Discover Jobs</h1>
          <p className="text-sm text-slate-400">
            Country-isolated Onsite/Hybrid roles &amp; Remote matches filtered strictly to your selected target roles.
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

      {/* Workplace Separation Tabs */}
      <div className="flex flex-wrap items-center gap-2">
        {(
          [
            { id: "all", label: "All Jobs", icon: Globe },
            { id: "remote", label: "Remote Jobs", icon: Laptop },
            { id: "onsite_hybrid", label: "Nearby Onsite & Hybrid", icon: MapPin },
          ] as const
        ).map((tab) => {
          const Icon = tab.icon;
          const active = workplaceTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setWorkplaceTab(tab.id)}
              className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-semibold transition ${
                active
                  ? "border-sky-500/50 bg-sky-500/15 text-sky-200"
                  : "border-slate-800 bg-[#0d1324] text-slate-400 hover:border-slate-700 hover:text-slate-200"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {tab.label}
            </button>
          );
        })}
      </div>

      <Card className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
        <div className="relative lg:col-span-2">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <Input
            className="pl-9"
            placeholder="Search role, company, or skill..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <select
          value={countryFilter}
          onChange={(e) => setCountryFilter(e.target.value)}
          className="rounded-lg border border-slate-700 bg-[#0b0f17] px-2.5 py-2 text-xs text-slate-200"
        >
          <option value="IN">India</option>
          <option value="US">United States</option>
          <option value="GB">United Kingdom</option>
          <option value="CA">Canada</option>
          <option value="DE">Germany</option>
          <option value="AE">UAE</option>
          <option value="SG">Singapore</option>
          <option value="AU">Australia</option>
        </select>
        <Input
          placeholder="City / State (e.g. Mohali, Punjab)"
          value={locationFilter}
          onChange={(e) => setLocationFilter(e.target.value)}
        />
        <select
          value={radiusKm}
          onChange={(e) => setRadiusKm(e.target.value)}
          className="rounded-lg border border-slate-700 bg-[#0b0f17] px-2.5 py-2 text-xs text-slate-200"
        >
          <option value="25">Within 25 km</option>
          <option value="50">Within 50 km</option>
          <option value="100">Within 100 km</option>
          <option value="150">Within 150 km</option>
          <option value="-1">Whole State</option>
          <option value="0">Whole Country</option>
        </select>
        <div className="flex gap-2">
          <select
            value={employmentType}
            onChange={(e) => setEmploymentType(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-[#0b0f17] px-2 py-2 text-xs text-slate-200"
          >
            <option value="">All types</option>
            <option value="full-time">Full-time</option>
            <option value="internship">Internship</option>
            <option value="contract">Contract</option>
          </select>
          <select
            value={minScore}
            onChange={(e) => setMinScore(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-[#0b0f17] px-2 py-2 text-xs text-slate-200"
          >
            <option value="65">65%+ Match</option>
            <option value="70">70%+ Auto-apply</option>
            <option value="80">80%+ Top</option>
            <option value="55">55%+ Broader</option>
            <option value="0">All Scores</option>
          </select>
        </div>
        <label className="sm:col-span-2 lg:col-span-6 inline-flex cursor-pointer items-center gap-2 text-xs text-sky-300">
          <input
            type="checkbox"
            checked={intelligentOnly}
            onChange={(e) => setIntelligentOnly(e.target.checked)}
            className="rounded border-slate-700 bg-slate-900 text-sky-500"
          />
          Strict Role Alignment ON (hide off-track roles, foreign onsite jobs, and senior mismatches)
        </label>
      </Card>

      {isLoading ? (
        <div className="text-sm text-slate-400">Loading discovered jobs...</div>
      ) : jobs.length === 0 ? (
        <Card className="p-8 text-center text-sm text-slate-400">
          No matching jobs found above {minScore}% in this filter. Try running live job discovery on the Command Center!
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
                  <Badge className="border-indigo-500/30 bg-indigo-500/10 text-indigo-300 capitalize">
                    {job.workplace_normalized || job.workplace_type || "remote"}
                  </Badge>
                  {job.distance_km !== null && job.distance_km !== undefined && (
                    <Badge className="border-cyan-500/30 bg-cyan-500/10 text-cyan-300">
                      {job.distance_km} km away
                    </Badge>
                  )}
                  <Badge>{job.primary_source}</Badge>
                </div>
                <div className="text-xs text-slate-400">
                  {job.company} · {job.location || "Remote / Unspecified"} ·{" "}
                  {job.employment_type || "Full-time"} · Discovered{" "}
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

              <div className="flex flex-wrap items-center gap-2 shrink-0">
                <Button
                  variant={job.is_saved ? "primary" : "secondary"}
                  onClick={() => saveMutation.mutate({ id: job.id, saved: job.is_saved })}
                >
                  <Bookmark className="h-4 w-4" />
                  {job.is_saved ? "Saved" : "Save"}
                </Button>
                <Link
                  href={`/agent?tab=url&url=${encodeURIComponent(job.apply_url)}`}
                  className="inline-flex items-center gap-1 rounded-lg bg-gradient-to-r from-indigo-500 to-violet-600 px-3.5 py-2 text-sm font-medium text-white hover:from-indigo-400 hover:to-violet-500"
                >
                  Apply <Check className="h-4 w-4" />
                </Link>
                <a
                  href={job.apply_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-3 py-2 text-xs font-medium text-slate-300 hover:border-sky-500"
                >
                  Post <ArrowUpRight className="h-3.5 w-3.5" />
                </a>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
