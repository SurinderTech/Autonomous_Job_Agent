import hashlib
import re
from typing import Any
from urllib.parse import urljoin

from loguru import logger
from pydantic import ValidationError

from app.core.config import get_settings
from app.engine.url_security import UnsafeURLError, normalize_url, validate_external_url
from app.sources.base import (
    JobSource,
    NormalizedJob,
    extract_skills_from_text,
    infer_employment_type,
    infer_workplace_type,
)

FIRECRAWL_SCRAPE_URL = "https://api.firecrawl.dev/v2/scrape"
FIRECRAWL_SEARCH_URL = "https://api.firecrawl.dev/v2/search"

_JOB_EXTRACT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "jobs": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "company": {"type": "string"},
                    "location": {"type": "string"},
                    "employment_type": {"type": "string"},
                    "workplace_type": {"type": "string"},
                    "apply_url": {"type": "string"},
                    "description": {"type": "string"},
                },
                "required": ["title", "apply_url"],
            },
        }
    },
    "required": ["jobs"],
}

_MARKDOWN_LINK_RE = re.compile(r"\[([^\]]{3,160})\]\((https?://[^\s\)]+|/[^\s\)]+)\)")
_JOB_LINK_HINTS = ("job", "career", "role", "position", "intern", "engineer", "developer", "opening", "apply")


def _stable_external_id(url: str, title: str) -> str:
    try:
        key = normalize_url(url)
    except UnsafeURLError:
        key = f"{url}|{title}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]


def _extract_markdown_job_candidates(markdown: str, base_url: str, company_name: str) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    for label, href in _MARKDOWN_LINK_RE.findall(markdown or ""):
        clean_label = " ".join(label.split()).strip()
        lowered = f"{clean_label} {href}".lower()
        if not any(hint in lowered for hint in _JOB_LINK_HINTS):
            continue
        abs_url = urljoin(base_url, href)
        if abs_url in seen_urls:
            continue
        seen_urls.add(abs_url)
        candidates.append(
            {
                "title": clean_label,
                "company": company_name,
                "apply_url": abs_url,
                "description": clean_label,
            }
        )
        if len(candidates) >= 25:
            break
    return candidates


class FirecrawlSource(JobSource):
    """Job discovery adapter powered by Firecrawl (/v1/scrape and /v1/search)."""

    source_name = "firecrawl"
    requires_api_key = True
    optional_api_key = "FIRECRAWL_API_KEY"
    supports_company_boards = True
    docs_url = "https://docs.firecrawl.dev/"
    rate_limit_note = "Optional API key in .env for JS/AI career-page extraction; skipped when unconfigured"
    allowed_domains = {"api.firecrawl.dev"}

    async def fetch_jobs(self, query: str, **kwargs: Any) -> list[NormalizedJob]:
        settings = get_settings()
        if not settings.FIRECRAWL_API_KEY:
            return []

        cleaned = (query or "").strip()
        if not cleaned:
            return []

        company_name = kwargs.get("company_name") or "Unknown"
        headers = {"Authorization": f"Bearer {settings.FIRECRAWL_API_KEY}"}

        if cleaned.startswith(("http://", "https://")):
            return await self._scrape_career_page(cleaned, company_name, headers)
        return await self._search_jobs(cleaned, company_name, headers, limit=int(kwargs.get("limit", 10)))

    async def _scrape_career_page(
        self, target_url: str, company_name: str, headers: dict[str, str]
    ) -> list[NormalizedJob]:
        validate_external_url(target_url)
        payload = {
            "url": target_url,
            "formats": [
                "markdown",
                {
                    "type": "json",
                    "schema": _JOB_EXTRACT_SCHEMA,
                    "prompt": "Extract all open job listings on this careers page with title, company, location, employment_type, workplace_type, apply_url, and short description.",
                },
            ],
            "onlyMainContent": True,
        }
        resp = await self._request_json("POST", FIRECRAWL_SCRAPE_URL, json_body=payload, headers=headers)
        data = resp.get("data") if isinstance(resp, dict) else None
        if not isinstance(data, dict):
            return []

        extracted_jobs = (data.get("json") or {}).get("jobs") if isinstance(data.get("json"), dict) else None
        raw_items = extracted_jobs if isinstance(extracted_jobs, list) and extracted_jobs else _extract_markdown_job_candidates(
            data.get("markdown", ""), target_url, company_name
        )

        return self._normalize_items(raw_items, base_url=target_url, company_name=company_name)

    async def _search_jobs(
        self, query: str, company_name: str, headers: dict[str, str], *, limit: int
    ) -> list[NormalizedJob]:
        payload = {
            "query": query,
            "limit": max(1, min(limit, 25)),
            "sources": ["web"],
            "scrapeOptions": {"formats": ["markdown"], "onlyMainContent": True},
        }
        resp = await self._request_json("POST", FIRECRAWL_SEARCH_URL, json_body=payload, headers=headers)
        if not isinstance(resp, dict):
            return []
        data = resp.get("data")
        if isinstance(data, dict):
            raw_items = data.get("web") or []
        elif isinstance(data, list):
            raw_items = data
        else:
            raw_items = resp.get("web") or []
        if not isinstance(raw_items, list):
            return []
        return self._normalize_items(raw_items, company_name=company_name)

    def _normalize_items(
        self,
        raw_items: list[dict[str, Any]],
        *,
        base_url: str | None = None,
        company_name: str = "Unknown",
    ) -> list[NormalizedJob]:
        normalized: list[NormalizedJob] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            try:
                normalized.append(self.normalize(item, base_url=base_url, company_name=company_name))
            except (UnsafeURLError, ValidationError, ValueError) as exc:
                logger.debug(f"[firecrawl] Skipping invalid job item: {exc}")
        return normalized

    def normalize(self, raw_job: dict[str, Any], **kwargs: Any) -> NormalizedJob:
        raw_url = (raw_job.get("apply_url") or raw_job.get("url") or "").strip()
        base_url = kwargs.get("base_url")
        apply_url = urljoin(base_url, raw_url) if base_url and raw_url else raw_url
        if not apply_url:
            raise ValueError("Missing apply_url/url in Firecrawl item")

        title = (raw_job.get("title") or "Untitled Role").strip()
        company = (raw_job.get("company") or kwargs.get("company_name") or "Unknown").strip()
        location = raw_job.get("location")
        description = (
            raw_job.get("description")
            or raw_job.get("markdown")
            or raw_job.get("snippet")
            or ""
        ).strip()
        employment_type = raw_job.get("employment_type") or infer_employment_type(title, description)
        workplace_type = raw_job.get("workplace_type") or infer_workplace_type(location, f"{title} {description}")

        return NormalizedJob(
            external_id=str(raw_job.get("id") or _stable_external_id(apply_url, title)),
            title=title[:255],
            company=company[:255],
            location=str(location)[:255] if location else None,
            employment_type=employment_type,
            workplace_type=workplace_type,
            description=description[:12000],
            required_skills=extract_skills_from_text(f"{title} {description}"),
            source=self.source_name,
            apply_url=apply_url,
            raw_payload={"title": title, "apply_url": apply_url},
        )
