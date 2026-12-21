"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { Button, Card, Input } from "@/components/ui";

interface PrefData {
  target_roles: string[];
  excluded_roles: string[];
  preferred_locations: string[];
  workplace_types: string[];
  employment_types: string[];
  min_salary: number | null;
  salary_currency: string;
  max_experience_years: number | null;
  scoring_weights: Record<string, number>;
}

export default function PreferencesPage() {
  const qc = useQueryClient();
  const { data: prefs, isLoading } = useQuery({
    queryKey: ["preferences"],
    queryFn: () => apiFetch<PrefData>("/preferences"),
  });

  const [targetRoles, setTargetRoles] = useState("");
  const [excludedRoles, setExcludedRoles] = useState("");
  const [locations, setLocations] = useState("");
  const [workplaces, setWorkplaces] = useState("remote, hybrid");
  const [employmentTypes, setEmploymentTypes] = useState("full-time, internship");
  const [maxExp, setMaxExp] = useState("2");
  const [weights, setWeights] = useState<Record<string, number>>({
    technical_skills: 30,
    role_relevance: 25,
    experience_eligibility: 15,
    location_preference: 15,
    education: 10,
    salary: 5,
  });
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    if (prefs) {
      setTargetRoles((prefs.target_roles || []).join(", "));
      setExcludedRoles((prefs.excluded_roles || []).join(", "));
      setLocations((prefs.preferred_locations || []).join(", "));
      setWorkplaces((prefs.workplace_types || []).join(", "));
      setEmploymentTypes((prefs.employment_types || []).join(", "));
      setMaxExp(prefs.max_experience_years !== null ? String(prefs.max_experience_years) : "");
      if (prefs.scoring_weights) setWeights(prefs.scoring_weights);
    }
  }, [prefs]);

  const splitCsv = (val: string) =>
    val
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

  const mutation = useMutation({
    mutationFn: () =>
      apiFetch("/preferences", {
        method: "PUT",
        body: JSON.stringify({
          target_roles: splitCsv(targetRoles),
          excluded_roles: splitCsv(excludedRoles),
          preferred_locations: splitCsv(locations),
          workplace_types: splitCsv(workplaces),
          employment_types: splitCsv(employmentTypes),
          max_experience_years: maxExp ? Number(maxExp) : null,
          scoring_weights: weights,
        }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["preferences"] });
      setMessage("Preferences and scoring weights saved.");
    },
  });

  if (isLoading) return <div className="text-sm text-slate-400">Loading preferences...</div>;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Job Preferences</h1>
        <p className="text-sm text-slate-400">
          Configure Stage 1 deterministic filters and Stage 2 AI scoring weights.
        </p>
      </div>

      {message && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2 text-xs text-emerald-300">
          {message}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="space-y-4">
          <h2 className="text-sm font-semibold text-white">Roles & Location Filters</h2>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Target Roles (comma-separated)</label>
            <Input
              value={targetRoles}
              onChange={(e) => setTargetRoles(e.target.value)}
              placeholder="Python Developer, Backend Intern, AI Engineer"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Excluded Roles</label>
            <Input
              value={excludedRoles}
              onChange={(e) => setExcludedRoles(e.target.value)}
              placeholder="Sales, Recruiter, Telecaller"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Preferred Locations</label>
            <Input
              value={locations}
              onChange={(e) => setLocations(e.target.value)}
              placeholder="Mohali, Chandigarh, Bengaluru, Remote"
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs text-slate-400">Workplace Types</label>
              <Input value={workplaces} onChange={(e) => setWorkplaces(e.target.value)} />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Employment Types</label>
              <Input
                value={employmentTypes}
                onChange={(e) => setEmploymentTypes(e.target.value)}
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Max Required Experience (Years)</label>
            <Input
              type="number"
              step="0.5"
              value={maxExp}
              onChange={(e) => setMaxExp(e.target.value)}
            />
          </div>
        </Card>

        <Card className="space-y-4">
          <h2 className="text-sm font-semibold text-white">Weighted Scoring Rubric</h2>
          <p className="text-xs text-slate-400">
            Customize criterion weights (automatically normalized to 100%).
          </p>
          <div className="space-y-3">
            {Object.entries(weights).map(([key, val]) => (
              <div key={key} className="flex items-center justify-between gap-4">
                <span className="text-sm capitalize text-slate-300">
                  {key.replaceAll("_", " ")}
                </span>
                <Input
                  type="number"
                  className="w-24 text-right"
                  value={val}
                  onChange={(e) =>
                    setWeights((prev) => ({ ...prev, [key]: Number(e.target.value) || 0 }))
                  }
                />
              </div>
            ))}
          </div>
          <div className="pt-2">
            <Button onClick={() => mutation.mutate()} disabled={mutation.isPending}>
              Save Preferences
            </Button>
          </div>
        </Card>
      </div>
    </div>
  );
}
