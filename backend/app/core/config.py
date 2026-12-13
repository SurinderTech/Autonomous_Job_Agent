from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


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

    # CORS
    CORS_ORIGINS: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )
    CORS_ORIGIN_REGEX: str | None = (
        r"^https?://(localhost|127\.0\.0\.1|\[::1\]|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+)(:\d+)?$"
    )

    # Job Source APIs
    ADZUNA_APP_ID: str = ""
    ADZUNA_APP_KEY: str = ""
    JOOBLE_API_KEY: str = ""
    BRAVE_SEARCH_API_KEY: str = ""
    SERPAPI_API_KEY: str = ""
    FIRECRAWL_API_KEY: str = ""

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
    CRAWLER_USER_AGENT: str = "Autonomous_Job_Agent/1.0"
    CRAWLER_TIMEOUT_SECONDS: float = 15.0
    MAX_CRAWL_RESPONSE_BYTES: int = 5 * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
