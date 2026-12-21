import json
from functools import lru_cache
from typing import Any
from urllib.parse import urlparse

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_CORS_ORIGIN_REGEX = (
    r"^https?://(localhost|127\.0\.0\.1|\[::1\]|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+)(:\d+)?$"
)


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Autonomous_Job_Agent"
    APP_ENV: str = "development"
    API_V1_PREFIX: str = "/api/v1"
    FRONTEND_URL: str = "http://localhost:3000"
    DEBUG: bool = False

    # Database (Self-hosted PostgreSQL or local SQLite)
    DATABASE_URL: str = "sqlite+aiosqlite:///./autonomous_job_agent.db"
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_RECYCLE: int = 1800

    # Redis & Celery
    REDIS_URL: str = "redis://localhost:6379/0"

    # Auth & Encryption
    SECRET_KEY: str = "dev-secret-key-change-me-in-production-32chars"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    REQUIRE_EMAIL_VERIFICATION: bool | None = None
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/v1/auth/google/callback"

    @property
    def effective_require_email_verification(self) -> bool:
        if self.REQUIRE_EMAIL_VERIFICATION is not None:
            return self.REQUIRE_EMAIL_VERIFICATION
        return self.APP_ENV == "production"

    # CORS
    CORS_ORIGINS: list[str] | str = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )
    CORS_ORIGIN_REGEX: str | None = None

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def _normalize_database_url(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        url = value.strip()
        if url.startswith("postgres://"):
            return "postgresql+asyncpg://" + url[len("postgres://") :]
        if url.startswith("postgresql://"):
            return "postgresql+asyncpg://" + url[len("postgresql://") :]
        return url

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: Any) -> list[str]:
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return []
            if raw.startswith("["):
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return [str(item).strip().rstrip("/") for item in parsed if str(item).strip()]
            return [item.strip().rstrip("/") for item in raw.split(",") if item.strip()]
        if isinstance(value, list):
            return [str(item).strip().rstrip("/") for item in value if str(item).strip()]
        return []

    @property
    def effective_cors_origins(self) -> list[str]:
        origins = list(self.CORS_ORIGINS) if isinstance(self.CORS_ORIGINS, list) else []
        frontend = self.FRONTEND_URL.strip().rstrip("/")
        if frontend:
            parsed = urlparse(frontend)
            if parsed.scheme and parsed.netloc:
                origin = f"{parsed.scheme}://{parsed.netloc}"
                if origin not in origins:
                    origins.append(origin)
        return list(dict.fromkeys(origins))

    @property
    def effective_cors_origin_regex(self) -> str | None:
        if self.CORS_ORIGIN_REGEX:
            return self.CORS_ORIGIN_REGEX
        if self.APP_ENV == "development":
            return _DEV_CORS_ORIGIN_REGEX
        return None

    # Job Source & ATS APIs
    ADZUNA_APP_ID: str = ""
    ADZUNA_APP_KEY: str = ""
    JOOBLE_API_KEY: str = ""
    BRAVE_SEARCH_API_KEY: str = ""
    SERPAPI_API_KEY: str = ""
    FIRECRAWL_API_KEY: str = ""
    GREENHOUSE_API_KEY: str = ""
    LEVER_API_KEY: str = ""
    ASHBY_API_KEY: str = ""
    SMARTRECRUITERS_API_KEY: str = ""
    WORKABLE_API_TOKEN: str = ""

    # Browser Automation / Playwright Auto-Apply
    PLAYWRIGHT_WS_ENDPOINT: str = ""
    BROWSERLESS_API_KEY: str = ""
    AUTO_APPLY_ENABLED: bool = True

    # LLM Providers (LiteLLM compatible)
    LLM_MODEL: str = "openrouter/openai/gpt-4o-mini"
    OPENROUTER_API_KEY: str = ""
    GROQ_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    ENABLE_LOCAL_EMBEDDINGS: bool = False

    # Notifications
    BREVO_API_KEY: str = ""
    BREVO_SENDER_EMAIL: str = "alerts@autonomous-job-agent.ai"
    BREVO_SENDER_NAME: str = "Autonomous_Job_Agent"
    WHATSAPP_PROVIDER: str = "meta"  # "meta" or "brevo"
    WHATSAPP_ACCESS_TOKEN: str = ""
    WHATSAPP_PHONE_NUMBER_ID: str = ""
    WHATSAPP_BUSINESS_ACCOUNT_ID: str = ""
    WHATSAPP_TEMPLATE_NAME: str = "job_alert_v1"

    # Crawler safety & limits
    CRON_SECRET: str = ""
    CRAWLER_USER_AGENT: str = "Autonomous_Job_Agent/1.0"
    CRAWLER_TIMEOUT_SECONDS: float = 15.0
    CRAWLER_MIN_INTERVAL_SECONDS: float = 0.25
    MAX_CRAWL_RESPONSE_BYTES: int = 5 * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
