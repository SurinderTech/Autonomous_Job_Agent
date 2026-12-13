"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { Badge, Button, Card, Input, Textarea } from "@/components/ui";

interface Skill {
  id: string;
  name: string;
  category: string;
  proficiency: string;
  years_used: number;
}

interface ProfileData {
  headline: string;
  summary: string;
  experience_years: number;
  experience_level: string;
  portfolio_url: string | null;
  github_url: string | null;
  linkedin_url: string | null;
  resume_text: string;
  skills: Skill[];
}

export default function ProfilePage() {
  const qc = useQueryClient();
  const { data: profile, isLoading } = useQuery({
    queryKey: ["profile"],
    queryFn: () => apiFetch<ProfileData>("/profile"),
  });

  const [headline, setHeadline] = useState("");
  const [summary, setSummary] = useState("");
  const [expYears, setExpYears] = useState("0");
  const [expLevel, setExpLevel] = useState("entry-level");
  const [portfolioUrl, setPortfolioUrl] = useState("");
  const [githubUrl, setGithubUrl] = useState("");
  const [resumeText, setResumeText] = useState("");
  const [newSkill, setNewSkill] = useState("");
  const [savedNotice, setSavedNotice] = useState<string | null>(null);

  useEffect(() => {
    if (profile) {
      setHeadline(profile.headline || "");
      setSummary(profile.summary || "");
      setExpYears(String(profile.experience_years ?? 0));
      setExpLevel(profile.experience_level || "entry-level");
      setPortfolioUrl(profile.portfolio_url || "");
      setGithubUrl(profile.github_url || "");
      setResumeText(profile.resume_text || "");
    }
  }, [profile]);

  const updateProfileMutation = useMutation({
    mutationFn: () =>
      apiFetch("/profile", {
        method: "PUT",
        body: JSON.stringify({
          headline,
          summary,
          experience_years: Number(expYears) || 0,
          experience_level: expLevel,
          portfolio_url: portfolioUrl || null,
          github_url: githubUrl || null,
        }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["profile"] });
      setSavedNotice("Profile saved.");
    },
  });

  const saveResumeMutation = useMutation({
    mutationFn: () => {
      const fd = new FormData();
      fd.append("resume_text", resumeText);
      return apiFetch("/profile/resume", { method: "POST", body: fd });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["profile"] });
      setSavedNotice("Resume text updated.");
    },
  });

  const addSkillMutation = useMutation({
    mutationFn: (name: string) =>
      apiFetch("/preferences/skills", {
        method: "POST",
        body: JSON.stringify({ name, proficiency: "intermediate", category: "technical" }),
      }),
    onSuccess: () => {
      setNewSkill("");
      qc.invalidateQueries({ queryKey: ["profile"] });
    },
  });

  const deleteSkillMutation = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/preferences/skills/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["profile"] }),
  });

  if (isLoading) return <div className="text-sm text-slate-400">Loading profile...</div>;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">My Profile</h1>
        <p className="text-sm text-slate-400">
          Used by the AI matching engine to evaluate job suitability.
        </p>
      </div>

      {savedNotice && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2 text-xs text-emerald-300">
          {savedNotice}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="space-y-4">
          <h2 className="text-sm font-semibold text-white">Career Profile</h2>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Headline</label>
            <Input
              value={headline}
              onChange={(e) => setHeadline(e.target.value)}
              placeholder="Full-Stack Developer & Security Trainee"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs text-slate-400">Years of Experience</label>
              <Input
                type="number"
                step="0.5"
                value={expYears}
                onChange={(e) => setExpYears(e.target.value)}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Level</label>
              <select
                value={expLevel}
                onChange={(e) => setExpLevel(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-[#0b0f17] px-3 py-2 text-sm text-slate-200"
              >
                <option value="entry-level">Entry-level / Fresher</option>
                <option value="junior">Junior (1-3 yrs)</option>
                <option value="mid">Mid-level (3-5 yrs)</option>
                <option value="senior">Senior (5+ yrs)</option>
              </select>
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Summary</label>
            <Textarea
              rows={4}
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              placeholder="Python, FastAPI, React, PostgreSQL, AI agent development..."
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs text-slate-400">Portfolio URL</label>
              <Input
                value={portfolioUrl}
                onChange={(e) => setPortfolioUrl(e.target.value)}
                placeholder="https://..."
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">GitHub URL</label>
              <Input
                value={githubUrl}
                onChange={(e) => setGithubUrl(e.target.value)}
                placeholder="https://github.com/..."
              />
            </div>
          </div>
          <Button
            onClick={() => updateProfileMutation.mutate()}
            disabled={updateProfileMutation.isPending}
          >
            Save Profile
          </Button>
        </Card>

        <div className="space-y-6">
          <Card className="space-y-4">
            <h2 className="text-sm font-semibold text-white">Skills</h2>
            <div className="flex gap-2">
              <Input
                value={newSkill}
                onChange={(e) => setNewSkill(e.target.value)}
                placeholder="Add skill (e.g. Python, FastAPI, PostgreSQL)"
              />
              <Button
                onClick={() => newSkill.trim() && addSkillMutation.mutate(newSkill.trim())}
                disabled={addSkillMutation.isPending}
              >
                <Plus className="h-4 w-4" /> Add
              </Button>
            </div>
            <div className="flex flex-wrap gap-2">
              {(profile?.skills || []).map((skill) => (
                <Badge key={skill.id} className="gap-1.5 py-1">
                  {skill.name}
                  <button
                    onClick={() => deleteSkillMutation.mutate(skill.id)}
                    className="text-slate-400 hover:text-rose-400 cursor-pointer"
                    title="Remove skill"
                  >
                    <Trash2 className="h-3 w-3" />
                  </button>
                </Badge>
              ))}
            </div>
          </Card>

          <Card className="space-y-3">
            <h2 className="text-sm font-semibold text-white">Resume Text</h2>
            <Textarea
              rows={6}
              value={resumeText}
              onChange={(e) => setResumeText(e.target.value)}
              placeholder="Paste plain-text resume details for semantic matching..."
            />
            <Button
              variant="secondary"
              onClick={() => saveResumeMutation.mutate()}
              disabled={saveResumeMutation.isPending}
            >
              Update Resume Text
            </Button>
          </Card>
        </div>
      </div>
    </div>
  );
}
