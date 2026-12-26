export const DIRECT_API_BASE = (
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1"
).replace(/\/+$/, "");

export const API_BASE = DIRECT_API_BASE;

export function getEffectiveApiBase(): string {
  if (typeof window !== "undefined") {
    const host = window.location.hostname;
    const isLocal = host === "localhost" || host === "127.0.0.1" || host === "[::1]";
    if (!isLocal) {
      return "/api/v1";
    }
  }
  return DIRECT_API_BASE;
}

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

export async function apiRawFetch(
  path: string,
  options: RequestInit = {}
): Promise<Response> {
  const token = getAuthToken();
  const headers = new Headers(options.headers || {});
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const primaryBase = getEffectiveApiBase();
  const fallbackBase = primaryBase === "/api/v1" ? DIRECT_API_BASE : "/api/v1";

  try {
    const res = await fetch(`${primaryBase}${path}`, {
      ...options,
      headers,
    });
    if (res.status === 404 && primaryBase === "/api/v1" && fallbackBase !== primaryBase) {
      return await fetch(`${fallbackBase}${path}`, { ...options, headers });
    }
    return res;
  } catch {
    if (fallbackBase && fallbackBase !== primaryBase) {
      try {
        return await fetch(`${fallbackBase}${path}`, {
          ...options,
          headers,
        });
      } catch {
        // fall through to descriptive error
      }
    }
    throw new ApiError(
      0,
      `Unable to reach API at ${primaryBase}. Make sure the FastAPI server is running or try again.`
    );
  }
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getAuthToken();
  const res = await apiRawFetch(path, options);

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
    if (
      res.status === 401 &&
      token &&
      !path.startsWith("/auth/login") &&
      !path.startsWith("/auth/register")
    ) {
      setAuthToken(null);
      if (typeof window !== "undefined") {
        window.location.replace("/login");
      }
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
  department?: string | null;
  employment_type: string | null;
  workplace_type: string | null;
  workplace_normalized?: string;
  distance_km?: number | null;
  auto_apply_eligible?: boolean;
  experience_level?: string | null;
  required_skills: string[];
  salary_min: number | null;
  salary_max: number | null;
  currency: string | null;
  primary_source: string;
  apply_url: string;
  published_at: string | null;
  discovered_at: string;
  is_active?: boolean;
  match_score: number | null;
  recommendation: string | null;
  explanation: string[];
  is_saved: boolean;
  application_status: string;
}

export interface NearbyMapPoint {
  id: string;
  title: string;
  company: string;
  label: string;
  lat: number;
  lon: number;
  delta_lat: number;
  delta_lon: number;
  distance_km: number;
  match_score: number | null;
  apply_url: string;
}

export interface PreferencesData {
  id?: string;
  user_id?: string;
  target_roles: string[];
  excluded_roles: string[];
  preferred_locations: string[];
  workplace_types: string[];
  employment_types: string[];
  min_salary: number | null;
  salary_currency: string;
  max_experience_years: number | null;
  max_distance_km: number;
  preferred_country?: string;
  preferred_state?: string | null;
  remote_scope?: string;
  auto_apply_min_score: number;
  auto_apply_enabled: boolean;
  has_salary_only: boolean;
  recent_days: number | null;
  scoring_weights?: Record<string, number>;
}

export interface LocationCatalogCountry {
  name: string;
  code: string;
  states: Record<string, string[]>;
}

export interface JobsSplitResponse {
  city_anchor: string;
  city_country?: string;
  city_state?: string | null;
  remote_scope?: string;
  anchor_lat: number | null;
  anchor_lon: number | null;
  radius_km: number;
  workplace_mode: string;
  remote_jobs: JobSummary[];
  remote_total: number;
  nearby_jobs: JobSummary[];
  nearby_total: number;
  nearby_exact_count: number;
  onsite_pool_total: number;
  filtered_irrelevant_count?: number;
  intent_roles?: string[];
  auto_apply_ready_count: number;
  map_points: NearbyMapPoint[];
  active_filters: {
    target_roles: string[];
    excluded_roles: string[];
    preferred_locations: string[];
    workplace_types: string[];
    employment_types: string[];
    max_experience_years: number | null;
    max_distance_km: number;
    min_score: number;
    auto_apply_min_score: number;
    auto_apply_enabled: boolean;
    has_salary_only: boolean;
    recent_days: number | null;
  };
}

export interface ApplicationRecord {
  job_id: string;
  title: string;
  company: string;
  location: string | null;
  primary_source: string;
  apply_url: string;
  status: string;
  notes: string;
  applied_at: string | null;
  updated_at: string;
  match_score: number | null;
  method: string | null;
  recipient_email: string | null;
  provider_message_id: string | null;
  bcc_copy: boolean;
  has_screenshot: boolean;
  delivery_summary: string | null;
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
  source_id: string;
  adapter_type: string;
  company_name: string;
  identifier: string;
  careers_url: string | null;
  is_enabled: boolean;
  last_success_at: string | null;
  last_error: string | null;
  last_jobs_count: number;
  total_jobs_collected: number;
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
  requires_api_key: boolean;
  optional_api_key: string | null;
  supports_company_boards: boolean;
  docs_url: string | null;
  rate_limit_note: string | null;
  total_jobs_collected: number;
  monitors: SourceMonitor[];
}

export interface MonitorValidateResponse {
  valid: boolean;
  adapter_type: string;
  identifier: string;
  jobs_found: number;
  sample_titles: string[];
  error: string | null;
}

export interface PlatformJobCount {
  adapter_type: string;
  name: string;
  category: string;
  health_status: string;
  is_enabled: boolean;
  requires_api_key: boolean;
  companies_tracked: number;
  jobs_collected: number;
  active_jobs: number;
  last_polled_at: string | null;
}

export interface CrawlRunSummary {
  id: string;
  source_id: string;
  source_name: string;
  adapter_type: string;
  monitor_id: string | null;
  status: string;
  jobs_fetched: number;
  jobs_created: number;
  jobs_deduplicated: number;
  jobs_expired: number;
  duration_ms: number | null;
  error_message: string | null;
  started_at: string;
  finished_at: string | null;
}

export interface FailedSyncLogItem {
  id: string;
  level: string;
  component: string;
  message: string;
  context: Record<string, unknown>;
  created_at: string;
}

export interface SourcesOverview {
  connected_sources: number;
  enabled_sources: number;
  zero_key_sources: number;
  total_companies_tracked: number;
  active_companies_tracked: number;
  total_jobs_collected: number;
  active_jobs: number;
  expired_jobs: number;
  last_sync_at: string | null;
  jobs_by_platform: PlatformJobCount[];
  recent_crawl_runs: CrawlRunSummary[];
  failed_logs: FailedSyncLogItem[];
}

export interface DashboardData {
  preferences?: PreferencesData;
  kpis: {
    total_jobs: number;
    strong_matches: number;
    saved_jobs: number;
    applied_jobs: number;
    alerts_sent: number;
    active_sources: number;
    ats_score?: number | null;
    has_resume?: boolean;
    resume_filename?: string | null;
  };
  score_distribution: { range: string; count: number }[];
  recent_agent_actions?: {
    id: string;
    action_type: string;
    job_title: string | null;
    company: string | null;
    status: string;
    summary: string;
    created_at: string;
  }[];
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

export interface ATSReport {
  overall_score: number;
  verdict: string;
  word_count: number;
  bullet_count: number;
  metric_count: number;
  breakdown: Record<string, { score: number; max: number }>;
  present_sections: string[];
  missing_sections: string[];
  detected_skills: string[];
  target_job_title?: string | null;
  target_job_url?: string | null;
  jd_match_score?: number | null;
  matched_keywords: string[];
  missing_keywords: string[];
  issues: string[];
  recommendations: string[];
  tailoring_tips: string[];
  analyzed_at: string;
}

export interface AgentStartResult {
  run_id: string;
  status: string;
  summary: string;
  polled_sources: number;
  jobs_fetched: number;
  jobs_created: number;
  jobs_deduplicated: number;
  steps: {
    step: number;
    source: string;
    adapter: string;
    status: string;
    jobs_fetched: number;
    jobs_created: number;
    jobs_deduplicated: number;
    duration_ms: number | null;
    error: string | null;
  }[];
  top_matches: {
    job_id: string;
    title: string;
    company: string;
    location: string | null;
    overall_score: number;
    apply_url: string;
    primary_source: string;
  }[];
  auto_apply_report?: {
    run_id: string;
    mode: string;
    summary: string;
    emails_sent: number;
    forms_filled: number;
    forms_submitted: number;
    report_notifications?: {
      email_sent?: boolean;
      email_target?: string | null;
      whatsapp_sent?: boolean;
      whatsapp_target?: string | null;
    };
    items: {
      job_id: string;
      title: string;
      company: string;
      match_score: number;
      recipient_email: string | null;
      email_status: string;
      form_status: string;
      apply_url: string;
    }[];
  } | null;
  ran_at: string;
}

export interface FormPlanField {
  key: string;
  label: string;
  type: string;
  selector: string;
  value: string;
}

export interface FormPlanStep {
  step: number;
  action: string;
  key?: string;
  label?: string;
  selector?: string;
  value?: string;
  detail?: string;
  status: string;
  error?: string;
}

export interface TailoredResumeResult {
  tailored_filename: string;
  tailored_file_b64: string;
  tailored_text: string;
  tailored_headline: string;
  tailored_summary: string;
  prioritized_skills: string[];
  tailored_bullets: string[];
  changes_made: string[];
  ats_before: ATSReport;
  ats_after: ATSReport;
}

export interface InspectUrlResult {
  job: {
    url: string;
    status_code: number;
    blocked_reason: string | null;
    title: string;
    company: string;
    location: string;
    description: string;
    extracted_skills: string[];
    recruiter_emails: string[];
    apply_url: string;
    has_direct_form: boolean;
  };
  ats_analysis: ATSReport | null;
  email_draft: {
    subject: string;
    body: string;
  };
  tailored_resume: TailoredResumeResult | null;
  form_plan: {
    url: string;
    platform: string;
    fields: FormPlanField[];
    steps: FormPlanStep[];
  };
  has_resume_file: boolean;
  resume_filename: string | null;
}

export interface AutoApplyResult {
  action_id: string;
  job_id: string | null;
  url: string;
  platform: string;
  fields: FormPlanField[];
  steps: FormPlanStep[];
  status: string;
  executed: boolean;
  message: string;
  screenshot_b64: string | null;
}

export interface OrchestrateApplyItem {
  job_id: string;
  title: string;
  company: string;
  match_score: number;
  apply_url: string;
  recipient_email: string | null;
  email_subject: string | null;
  email_status: string;
  form_platform: string | null;
  form_status: string;
  form_message: string | null;
  tailored_filename: string | null;
  steps: { stage: string; status: string; detail: string }[];
}

export interface PlaywrightDiagnostics {
  ready: boolean;
  mode: string;
  source: string;
  is_vercel: boolean;
  playwright_installed: boolean;
  browserless_configured: boolean;
  message: string;
}

export interface AgentChatResponse {
  reply: string;
  actions_taken: { tool: string; status: string; detail: string }[];
  cards: {
    type: string;
    job_id?: string;
    title: string;
    company: string;
    score?: number;
    url?: string;
    email_status?: string;
    form_status?: string;
    recruiter_email?: string | null;
    email_subject?: string;
  }[];
  suggested_links: { label: string; href: string }[];
  playwright: PlaywrightDiagnostics;
  resume_roles: string[];
  timestamp: string;
}

export interface OrchestrateApplyResult {
  run_id: string;
  mode: string;
  status: string;
  summary: string;
  discovery_summary: string | null;
  resume_roles_detected?: string[];
  skipped_role_mismatch?: { title: string; company: string; reason: string }[];
  jobs_evaluated: number;
  emails_sent: number;
  forms_filled: number;
  forms_submitted: number;
  items: OrchestrateApplyItem[];
  ran_at: string;
}

export interface IntegrationStatus {
  provider: string;
  label: string;
  category: string;
  docs_hint: string;
  source: string;
  is_configured: boolean;
  is_enabled: boolean;
  key_hint: string;
  extra_config: Record<string, unknown>;
}
