import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatRelativeTime(isoDate: string | null | undefined): string {
  if (!isoDate) return "Unknown";
  const diffMs = Date.now() - new Date(isoDate).getTime();
  const mins = Math.floor(diffMs / 60000);
  if (mins < 1) return "Just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  return `${days}d ago`;
}

export function scoreBadgeColor(score: number | null | undefined): string {
  if (score === null || score === undefined) return "bg-slate-800 text-slate-300 border-slate-700";
  if (score >= 85) return "bg-emerald-500/15 text-emerald-300 border-emerald-500/30";
  if (score >= 70) return "bg-sky-500/15 text-sky-300 border-sky-500/30";
  if (score >= 50) return "bg-amber-500/15 text-amber-300 border-amber-500/30";
  return "bg-rose-500/15 text-rose-300 border-rose-500/30";
}
