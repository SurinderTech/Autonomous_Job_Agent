from abc import ABC, abstractmethod
import asyncio
from datetime import datetime, timezone
import re
import time
from typing import Any
from urllib.parse import urlparse

import httpx
from loguru import logger
from pydantic import BaseModel, Field, field_validator
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.config import get_settings
from app.engine.url_security import validate_external_url

COMMON_SKILLS_VOCAB = [
    "python",
    "javascript",
    "typescript",
    "react",
    "next.js",
    "nextjs",
    "fastapi",
    "django",
    "flask",
    "postgresql",
    "postgres",
    "mysql",
    "redis",
    "docker",
    "kubernetes",
    "aws",
    "gcp",
    "azure",
    "git",
    "rest",
    "graphql",
    "sql",
    "node.js",
    "nodejs",
    "java",
    "go",
    "rust",
    "c++",
    "pytorch",
    "tensorflow",
    "langchain",
    "langgraph",
    "llm",
    "ai",
    "machine learning",
    "celery",
    "tailwind",
    "linux",
    "security",
    "cybersecurity",
    "ci/cd",
]


class RateLimitError(Exception):
    """Raised when an upstream source returns HTTP 429."""

    def __init__(self, retry_after: float = 5.0, message: str = "Rate limited") -> None:
        self.retry_after = retry_after
        super().__init__(message)


class NormalizedJob(BaseModel):
    """Common normalized job schema shared across every source adapter."""

    external_id: str
    title: str
    company: str
    location: str | None = None
    department: str | None = None
    employment_type: str | None = None
    workplace_type: str | None = None
    experience_level: str | None = None
    description: str = ""
    required_skills: list[str] = Field(default_factory=list)
    salary_min: int | None = None
    salary_max: int | None = None
    currency: str | None = None
    experience_min: float | None = None
    experience_max: float | None = None
    published_at: datetime | None = None
    discovered_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source: str
    apply_url: str
    raw_payload: dict[str, Any] = Field(default_factory=dict, exclude=True)

    @field_validator("apply_url")
    @classmethod
    def check_apply_url(cls, value: str) -> str:
        return validate_external_url(value)


def extract_skills_from_text(text: str) -> list[str]:
    """Deterministically extract well-known technical skills from job text."""
    lower = f" {(text or '').lower()} "
    found: list[str] = []
    for skill in COMMON_SKILLS_VOCAB:
        pattern = r"(?<![a-z0-9])" + re.escape(skill) + r"(?![a-z0-9])"
        if re.search(pattern, lower):
            canonical = {
                "postgres": "PostgreSQL",
                "postgresql": "PostgreSQL",
                "nextjs": "Next.js",
                "next.js": "Next.js",
                "nodejs": "Node.js",
                "node.js": "Node.js",
                "fastapi": "FastAPI",
                "javascript": "JavaScript",
                "typescript": "TypeScript",
                "python": "Python",
                "react": "React",
                "docker": "Docker",
                "kubernetes": "Kubernetes",
                "aws": "AWS",
                "gcp": "GCP",
                "sql": "SQL",
                "ai": "AI",
                "llm": "LLM",
                "ci/cd": "CI/CD",
                "rest": "REST APIs",
                "graphql": "GraphQL",
            }.get(skill, skill.title() if len(skill) > 3 else skill.upper())
            if canonical not in found:
                found.append(canonical)
    return found


def infer_employment_type(title: str, description: str = "") -> str | None:
    combined = f"{title} {description}".lower()
    if any(k in combined for k in ["intern", "internship", "trainee"]):
        return "internship"
    if any(k in combined for k in ["contract", "freelance", "contractor"]):
        return "contract"
    if "part-time" in combined or "part time" in combined:
        return "part-time"
    if any(k in combined for k in ["full-time", "full time", "permanent"]):
        return "full-time"
    return None


def infer_workplace_type(location: str | None, description: str = "") -> str | None:
    combined = f"{location or ''} {description}".lower()
    if "remote" in combined:
        return "remote"
    if "hybrid" in combined:
        return "hybrid"
    if any(k in combined for k in ["on-site", "onsite", "in-office", "in office"]):
        return "onsite"
    return None


def infer_experience_level(title: str, description: str = "") -> str | None:
    t = (title or "").lower()
    combined = f"{t} {(description or '')[:1200].lower()}"
    if any(k in t for k in ("intern", "internship", "trainee", "apprentice")):
        return "internship"
    if any(k in t for k in ("principal", "staff", "distinguished", "vp ", "director", "head of")):
        return "lead"
    if any(k in t for k in ("senior", "sr.", "sr ", "iii")):
        return "senior"
    if any(k in t for k in ("junior", "jr.", "jr ", "fresher", "entry", "graduate", "new grad")):
        return "entry-level"
    if any(k in combined for k in ("0-1 year", "0–1 year", "0-2 year", "fresher", "entry level")):
        return "entry-level"
    if any(k in combined for k in ("5+ years", "6+ years", "7+ years", "8+ years")):
        return "senior"
    if any(k in combined for k in ("2+ years", "3+ years", "2-4 years", "3-5 years")):
        return "mid-level"
    return None


_DOMAIN_RATE_LOCKS: dict[str, asyncio.Lock] = {}
_DOMAIN_LAST_CALL: dict[str, float] = {}


class JobSource(ABC):
    """Abstract base class for all Autonomous_Job_Agent source adapters."""

    source_name: str = "base"
    allowed_domains: set[str] | None = None
    requires_api_key: bool = False
    optional_api_key: str | None = None
    supports_company_boards: bool = True
    rate_limit_note: str = "Public endpoint · rate-limited & retried with backoff"
    docs_url: str = ""

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._external_client = client

    async def _enforce_rate_limit(self, url: str) -> None:
        if self._external_client is not None:
            return
        min_interval = max(0.0, float(get_settings().CRAWLER_MIN_INTERVAL_SECONDS))
        if min_interval <= 0:
            return
        host = (urlparse(url).hostname or self.source_name).lower()
        lock = _DOMAIN_RATE_LOCKS.setdefault(host, asyncio.Lock())
        async with lock:
            now = time.monotonic()
            last = _DOMAIN_LAST_CALL.get(host, 0.0)
            wait_for = min_interval - (now - last)
            if wait_for > 0:
                await asyncio.sleep(wait_for)
            _DOMAIN_LAST_CALL[host] = time.monotonic()

    async def _request_json(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        validate_external_url(url, allowed_domains=self.allowed_domains)
        await self._enforce_rate_limit(url)
        settings = get_settings()
        merged_headers = {"User-Agent": settings.CRAWLER_USER_AGENT}
        if headers:
            merged_headers.update(headers)

        @retry(
            retry=retry_if_exception_type((httpx.TransportError, RateLimitError)),
            stop=stop_after_attempt(3),
            wait=wait_exponential(multiplier=1, min=1, max=8),
            reraise=True,
        )
        async def _do_call(client: httpx.AsyncClient) -> Any:
            resp = await client.request(
                method,
                url,
                params=params,
                json=json_body,
                headers=merged_headers,
                timeout=settings.CRAWLER_TIMEOUT_SECONDS,
            )
            if resp.status_code == 429:
                retry_after_raw = resp.headers.get("Retry-After", "5")
                try:
                    retry_after = float(retry_after_raw)
                except ValueError:
                    retry_after = 5.0
                logger.warning(f"[{self.source_name}] HTTP 429, retry-after={retry_after}s")
                raise RateLimitError(retry_after=retry_after)
            resp.raise_for_status()
            return resp.json()

        if self._external_client is not None:
            return await _do_call(self._external_client)

        async with httpx.AsyncClient(follow_redirects=False) as client:
            return await _do_call(client)

    async def _request_text(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
    ) -> str:
        validate_external_url(url, allowed_domains=self.allowed_domains)
        await self._enforce_rate_limit(url)
        settings = get_settings()
        merged_headers = {"User-Agent": settings.CRAWLER_USER_AGENT}
        if headers:
            merged_headers.update(headers)

        @retry(
            retry=retry_if_exception_type((httpx.TransportError, RateLimitError)),
            stop=stop_after_attempt(3),
            wait=wait_exponential(multiplier=1, min=1, max=8),
            reraise=True,
        )
        async def _do_call(client: httpx.AsyncClient) -> str:
            resp = await client.get(
                url, headers=merged_headers, timeout=settings.CRAWLER_TIMEOUT_SECONDS
            )
            if resp.status_code == 429:
                raise RateLimitError()
            resp.raise_for_status()
            return resp.text[: settings.MAX_CRAWL_RESPONSE_BYTES]

        if self._external_client is not None:
            return await _do_call(self._external_client)

        async with httpx.AsyncClient(follow_redirects=False) as client:
            return await _do_call(client)

    @abstractmethod
    async def fetch_jobs(self, query: str, **kwargs: Any) -> list[NormalizedJob]:
        """Fetch raw listings from source and return normalized job records."""

    @abstractmethod
    def normalize(self, raw_job: dict[str, Any], **kwargs: Any) -> NormalizedJob:
        """Convert one raw source payload into a NormalizedJob."""
