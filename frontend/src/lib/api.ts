export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export function getAuthToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("autonomous_job_agent_token");
}

export function setAuthToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    localStorage.setItem("autonomous_job_agent_token", token);
  } else {
    localStorage.removeItem("autonomous_job_agent_token");
  }
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getAuthToken();
  const headers = new Headers(options.headers || {});
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) {
        message = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
      }
    } catch {
      // ignore json parse failure
    }
    throw new ApiError(res.status, message);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export interface JobSummary {
  id: string;
  title: string;
  company: string;
  location: string | null;
  employment_type: string | null;
  workplace_type: string | null;
  required_skills: string[];
  salary_min: number | null;
  salary_max: number | null;
  currency: string | null;
  primary_source: string;
  apply_url: string;
  published_at: string | null;
  discovered_at: string;
  match_score: number | null;
  recommendation: string | null;
  explanation: string[];
  is_saved: boolean;
  application_status: string;
}

export interface JobDetail extends JobSummary {
  description: string;
  experience_min: number | null;
  experience_max: number | null;
  score_breakdown: Record<string, number>;
  matched_skills: string[];
  missing_skills: string[];
  sources_found: string[];
}

export interface SourceMonitor {
  id: string;
  company_name: string;
  identifier: string;
  is_enabled: boolean;
  last_success_at: string | null;
}

export interface JobSourceItem {
  id: string;
  name: string;
  adapter_type: string;
  category: string;
  poll_interval_seconds: number;
  is_enabled: boolean;
  health_status: string;
  last_polled_at: string | null;
  last_error: string | null;
  monitors: SourceMonitor[];
}

export interface DashboardData {
  kpis: {
    total_jobs: number;
    strong_matches: number;
    saved_jobs: number;
    applied_jobs: number;
    alerts_sent: number;
    active_sources: number;
  };
  score_distribution: { range: string; count: number }[];
  top_matches: {
    match_id: string;
    job_id: string;
    title: string;
    company: string;
    location: string | null;
    overall_score: number;
    recommendation: string;
    primary_source: string;
    apply_url: string;
    discovered_at: string;
  }[];
}
