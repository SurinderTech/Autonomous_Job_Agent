from datetime import datetime
from typing import Any

from pydantic import BaseModel, EmailStr, Field, field_validator


# --- Auth ---
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=255)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    is_verified: bool = False
    verification_email_sent: bool = False


class UserResponse(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    is_verified: bool = False
    created_at: datetime


class VerifyEmailRequest(BaseModel):
    email: EmailStr
    code: str = Field(min_length=6, max_length=6)


class EmailActionRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    code: str = Field(min_length=6, max_length=6)
    new_password: str = Field(min_length=8, max_length=128)


class MessageResponse(BaseModel):
    message: str
    email_sent: bool = False
    verified: bool = False
    access_token: str | None = None


# --- Profile & Skills ---
class SkillCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    category: str = "technical"
    proficiency: str = "intermediate"
    years_used: float = Field(default=1.0, ge=0.0, le=50.0)


class SkillResponse(BaseModel):
    id: str
    name: str
    category: str
    proficiency: str
    years_used: float


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=255)
    headline: str = Field(default="", max_length=255)
    summary: str = ""
    experience_years: float = Field(default=0.0, ge=0.0, le=60.0)
    experience_level: str = "entry-level"
    phone: str | None = Field(default=None, max_length=64)
    location: str | None = Field(default=None, max_length=255)
    education: list[dict[str, Any]] = Field(default_factory=list)
    experience_history: list[dict[str, Any]] = Field(default_factory=list)
    portfolio_url: str | None = None
    github_url: str | None = None
    linkedin_url: str | None = None


class ProfileResponse(ProfileUpdate):
    id: str
    user_id: str
    email: str = ""
    resume_filename: str | None = None
    resume_content_type: str | None = None
    has_resume_file: bool = False
    resume_text: str = ""
    ats_report: dict[str, Any] | None = None
    skills: list[SkillResponse] = Field(default_factory=list)


# --- Preferences ---
class PreferencesUpdate(BaseModel):
    target_roles: list[str] = Field(default_factory=list)
    excluded_roles: list[str] = Field(default_factory=list)
    preferred_locations: list[str] = Field(default_factory=list)
    workplace_types: list[str] = Field(default_factory=lambda: ["remote", "hybrid", "onsite"])
    employment_types: list[str] = Field(default_factory=lambda: ["full-time", "internship"])
    min_salary: int | None = Field(default=None, ge=0)
    salary_currency: str = "INR"
    max_experience_years: float | None = Field(default=None, ge=0.0, le=50.0)
    max_distance_km: int = Field(default=100, ge=-1, le=5000)
    preferred_country: str = Field(default="IN", max_length=16)
    preferred_state: str | None = Field(default=None, max_length=120)
    remote_scope: str = Field(default="worldwide", max_length=32)
    auto_apply_min_score: float = Field(default=70.0, ge=0.0, le=100.0)
    auto_apply_enabled: bool = True
    has_salary_only: bool = False
    recent_days: int | None = Field(default=None, ge=1, le=365)
    scoring_weights: dict[str, int] | None = None

    @field_validator("scoring_weights")
    @classmethod
    def validate_weights(cls, weights: dict[str, int] | None) -> dict[str, int] | None:
        if weights is None:
            return None
        if any(v < 0 for v in weights.values()):
            raise ValueError("Scoring weights cannot be negative.")
        if sum(weights.values()) <= 0:
            raise ValueError("Total scoring weight must be positive.")
        return weights


class LocationsUpdate(BaseModel):
    preferred_locations: list[str]
    workplace_types: list[str] | None = None
    max_distance_km: int | None = Field(default=None, ge=-1, le=5000)
    preferred_country: str | None = None
    preferred_state: str | None = None


class DetectLocationRequest(BaseModel):
    lat: float = Field(ge=-90.0, le=90.0)
    lon: float = Field(ge=-180.0, le=180.0)


class PreferencesResponse(PreferencesUpdate):
    id: str
    user_id: str


# --- Jobs & Matches ---
class JobSummary(BaseModel):
    id: str
    title: str
    company: str
    location: str | None = None
    department: str | None = None
    employment_type: str | None = None
    workplace_type: str | None = None
    workplace_normalized: str = "remote"
    distance_km: float | None = None
    auto_apply_eligible: bool = False
    experience_level: str | None = None
    required_skills: list[str] = Field(default_factory=list)
    salary_min: int | None = None
    salary_max: int | None = None
    currency: str | None = None
    primary_source: str
    apply_url: str
    published_at: datetime | None = None
    discovered_at: datetime
    is_active: bool = True
    match_score: float | None = None
    recommendation: str | None = None
    explanation: list[str] = Field(default_factory=list)
    is_saved: bool = False
    application_status: str = "new"


class NearbyMapPoint(BaseModel):
    id: str
    title: str
    company: str
    label: str
    lat: float
    lon: float
    delta_lat: float
    delta_lon: float
    distance_km: float
    match_score: float | None = None
    apply_url: str


class JobsSplitResponse(BaseModel):
    city_anchor: str
    city_country: str = "IN"
    city_state: str | None = None
    remote_scope: str = "worldwide"
    anchor_lat: float | None = None
    anchor_lon: float | None = None
    radius_km: int
    workplace_mode: str = "both"
    remote_jobs: list[JobSummary] = Field(default_factory=list)
    remote_total: int = 0
    nearby_jobs: list[JobSummary] = Field(default_factory=list)
    nearby_total: int = 0
    nearby_exact_count: int = 0
    onsite_pool_total: int = 0
    filtered_irrelevant_count: int = 0
    intent_roles: list[str] = Field(default_factory=list)
    auto_apply_ready_count: int = 0
    map_points: list[NearbyMapPoint] = Field(default_factory=list)
    active_filters: dict[str, Any] = Field(default_factory=dict)


class JobDetail(JobSummary):
    description: str
    experience_min: float | None = None
    experience_max: float | None = None
    score_breakdown: dict[str, Any] = Field(default_factory=dict)
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    sources_found: list[str] = Field(default_factory=list)


class JobStatusUpdate(BaseModel):
    status: str = Field(
        pattern="^(new|viewed|saved|applied|interviewing|rejected|archived)$"
    )
    notes: str = ""


class SaveJobRequest(BaseModel):
    notes: str = ""


class ApplicationRecordResponse(BaseModel):
    job_id: str
    title: str
    company: str
    location: str | None = None
    primary_source: str
    apply_url: str
    status: str
    notes: str = ""
    applied_at: datetime | None = None
    updated_at: datetime
    match_score: float | None = None
    method: str | None = None
    recipient_email: str | None = None
    provider_message_id: str | None = None
    bcc_copy: bool = False
    has_screenshot: bool = False
    delivery_summary: str | None = None


class MatchResponse(BaseModel):
    id: str
    job_id: str
    job_title: str
    company: str
    location: str | None = None
    apply_url: str
    overall_score: float
    semantic_similarity: float
    passed_deterministic_filter: bool
    filter_rejection_reason: str | None = None
    score_breakdown: dict[str, Any]
    matched_skills: list[str]
    missing_skills: list[str]
    explanation: list[str]
    recommendation: str
    llm_model_used: str | None = None
    evaluated_at: datetime


# --- Sources ---
class MonitorCreate(BaseModel):
    company_name: str = Field(min_length=1, max_length=255)
    identifier: str = Field(min_length=1, max_length=255)
    careers_url: str | None = Field(default=None, max_length=512)
    is_enabled: bool = True


class MonitorUpdate(BaseModel):
    company_name: str | None = Field(default=None, min_length=1, max_length=255)
    identifier: str | None = Field(default=None, min_length=1, max_length=255)
    careers_url: str | None = Field(default=None, max_length=512)
    is_enabled: bool | None = None


class MonitorValidateRequest(BaseModel):
    adapter_type: str = Field(min_length=1, max_length=64)
    identifier: str = Field(min_length=1, max_length=255)
    company_name: str = ""
    careers_url: str | None = Field(default=None, max_length=512)


class MonitorValidateResponse(BaseModel):
    valid: bool
    adapter_type: str
    identifier: str
    jobs_found: int = 0
    sample_titles: list[str] = Field(default_factory=list)
    error: str | None = None


class MonitorResponse(BaseModel):
    id: str
    source_id: str
    adapter_type: str
    company_name: str
    identifier: str
    careers_url: str | None = None
    is_enabled: bool
    last_success_at: datetime | None = None
    last_error: str | None = None
    last_jobs_count: int = 0
    total_jobs_collected: int = 0


class SourceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    adapter_type: str
    category: str = "ats"
    poll_interval_seconds: int = Field(default=300, ge=60, le=86400)


class SourceToggle(BaseModel):
    is_enabled: bool


class SourceResponse(BaseModel):
    id: str
    name: str
    adapter_type: str
    category: str
    poll_interval_seconds: int
    is_enabled: bool
    health_status: str
    last_polled_at: datetime | None = None
    last_error: str | None = None
    requires_api_key: bool = False
    optional_api_key: str | None = None
    supports_company_boards: bool = True
    docs_url: str | None = None
    rate_limit_note: str | None = None
    total_jobs_collected: int = 0
    monitors: list[MonitorResponse] = Field(default_factory=list)


class CrawlRunSummary(BaseModel):
    id: str
    source_id: str
    source_name: str
    adapter_type: str
    monitor_id: str | None = None
    status: str
    jobs_fetched: int
    jobs_created: int
    jobs_deduplicated: int
    jobs_expired: int
    duration_ms: int | None = None
    error_message: str | None = None
    started_at: datetime
    finished_at: datetime | None = None


class FailedSyncLogItem(BaseModel):
    id: str
    level: str
    component: str
    message: str
    context: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class PlatformJobCount(BaseModel):
    adapter_type: str
    name: str
    category: str
    health_status: str
    is_enabled: bool
    requires_api_key: bool = False
    companies_tracked: int = 0
    jobs_collected: int = 0
    active_jobs: int = 0
    last_polled_at: datetime | None = None


class SourcesOverviewResponse(BaseModel):
    connected_sources: int
    enabled_sources: int
    zero_key_sources: int
    total_companies_tracked: int
    active_companies_tracked: int
    total_jobs_collected: int
    active_jobs: int
    expired_jobs: int
    last_sync_at: datetime | None = None
    jobs_by_platform: list[PlatformJobCount] = Field(default_factory=list)
    recent_crawl_runs: list[CrawlRunSummary] = Field(default_factory=list)
    failed_logs: list[FailedSyncLogItem] = Field(default_factory=list)


# --- Notifications ---
class NotificationPrefUpdate(BaseModel):
    whatsapp_enabled: bool = False
    whatsapp_number: str | None = None
    email_enabled: bool = True
    notification_email: EmailStr | None = None
    min_match_score: float = Field(default=75.0, ge=0.0, le=100.0)
    max_alerts_per_day: int = Field(default=15, ge=1, le=200)
    quiet_hours_start: int | None = Field(default=None, ge=0, le=23)
    quiet_hours_end: int | None = Field(default=None, ge=0, le=23)
    email_fallback_on_whatsapp_failure: bool = True


class NotificationPrefResponse(NotificationPrefUpdate):
    id: str
    user_id: str


class NotificationLogResponse(BaseModel):
    id: str
    job_id: str
    job_title: str
    company: str
    channel: str
    status: str
    provider_message_id: str | None = None
    error_message: str | None = None
    sent_at: datetime | None = None
    latency_seconds: float | None = None
    created_at: datetime


# --- ATS, Agent & Auto-Apply ---
class ATSAnalyzeRequest(BaseModel):
    resume_text: str | None = None
    target_job_title: str | None = Field(default=None, max_length=255)
    target_job_description: str | None = None
    target_job_url: str | None = None


class AgentStartRequest(BaseModel):
    keywords: list[str] = Field(default_factory=list)
    location: str | None = Field(default=None, max_length=255)
    workplace_mode: str = Field(default="both", pattern="^(both|remote|onsite)$")
    country: str | None = Field(default=None, max_length=16)
    state: str | None = Field(default=None, max_length=120)
    radius_km: int | None = Field(default=None, ge=-1, le=5000)
    auto_apply: bool | None = None
    source_adapters: list[str] = Field(default_factory=list)


class InspectJobUrlRequest(BaseModel):
    url: str = Field(min_length=5, max_length=1024)
    custom_description: str | None = None
    custom_notes: str = ""
    auto_tailor: bool = True


class TailorResumeRequest(BaseModel):
    url: str | None = Field(default=None, max_length=1024)
    job_title: str = Field(default="Target Role", min_length=1, max_length=255)
    company: str = Field(default="Target Company", min_length=1, max_length=255)
    job_description: str = ""


class ApplyByEmailRequest(BaseModel):
    url: str | None = Field(default=None, max_length=1024)
    job_title: str = Field(min_length=1, max_length=255)
    company: str = Field(min_length=1, max_length=255)
    recipient_email: EmailStr
    subject: str = Field(min_length=1, max_length=255)
    body: str = Field(min_length=10)
    attach_resume: bool = True
    custom_attachment_b64: str | None = None
    custom_attachment_filename: str | None = Field(default=None, max_length=255)


class AutoApplyRequest(BaseModel):
    url: str = Field(min_length=5, max_length=1024)
    custom_answers: dict[str, str] = Field(default_factory=dict)
    submit: bool = False
    custom_resume_b64: str | None = None
    custom_resume_filename: str | None = Field(default=None, max_length=255)


class OrchestrateApplyRequest(BaseModel):
    keywords: list[str] = Field(default_factory=list)
    location: str | None = Field(default=None, max_length=255)
    min_match_score: float = Field(default=70.0, ge=0.0, le=100.0)
    max_applications: int = Field(default=3, ge=1, le=5)
    run_discovery: bool = False
    enable_email_apply: bool = True
    enable_form_apply: bool = True
    dry_run: bool = True
    submit_forms: bool = False
    restrict_to_resume_roles: bool = True


class AgentChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    auto_apply_mode: bool = False


class IntegrationUpsertRequest(BaseModel):
    api_key: str = Field(min_length=1, max_length=1024)
    extra_config: dict[str, Any] = Field(default_factory=dict)
    is_enabled: bool = True


class IntegrationStatusResponse(BaseModel):
    provider: str
    label: str
    category: str
    docs_hint: str
    source: str  # env | user | none
    is_configured: bool
    is_enabled: bool
    key_hint: str = ""
    extra_config: dict[str, Any] = Field(default_factory=dict)
