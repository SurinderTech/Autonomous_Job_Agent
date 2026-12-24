from datetime import datetime
from typing import Any

from app.core.config import get_settings
from app.engine.url_security import clean_html_to_text
from app.sources.base import (
    JobSource,
    NormalizedJob,
    extract_skills_from_text,
    infer_employment_type,
    infer_workplace_type,
)


class JoobleSource(JobSource):
    source_name = "jooble"
    allowed_domains = {"jooble.org"}
    requires_api_key = True
    optional_api_key = "JOOBLE_API_KEY"
    supports_company_boards = False
    docs_url = "https://jooble.org/api/about"
    rate_limit_note = "Optional free API key (JOOBLE_API_KEY)"
    requires_api_key = True
    optional_api_key = "JOOBLE_API_KEY"
    supports_company_boards = False
    docs_url = "https://jooble.org/api/about"
    rate_limit_note = "Optional free API key in .env; skipped when unconfigured"

    async def fetch_jobs(self, query: str, **kwargs: Any) -> list[NormalizedJob]:
        settings = get_settings()
        if not settings.JOOBLE_API_KEY:
            return []
        raw_query = (query or "").strip()
        location = (kwargs.get("location") or "").strip()
        if "|" in raw_query and not location:
            raw_query, location = [part.strip() for part in raw_query.split("|", 1)]
        url = f"https://jooble.org/api/{settings.JOOBLE_API_KEY}"
        body = {"keywords": raw_query or "Software Engineer", "location": location or "India", "page": kwargs.get("page", 1)}
        data = await self._request_json("POST", url, json_body=body)
        jobs = data.get("jobs", []) if isinstance(data, dict) else []
        return [self.normalize(item) for item in jobs]

    def normalize(self, raw_job: dict[str, Any], **kwargs: Any) -> NormalizedJob:
        title = raw_job.get("title", "Untitled Role")
        company = raw_job.get("company") or "Unknown"
        location = raw_job.get("location")
        description = clean_html_to_text(raw_job.get("snippet", ""))
        updated = raw_job.get("updated")
        published_at = None
        if updated:
            try:
                published_at = datetime.fromisoformat(updated.replace("Z", "+00:00"))
            except ValueError:
                published_at = None
        return NormalizedJob(
            external_id=str(raw_job.get("id") or raw_job.get("link")),
            title=title,
            company=company,
            location=location,
            employment_type=(raw_job.get("type") or "").lower() or infer_employment_type(title, description),
            workplace_type=infer_workplace_type(location, description),
            description=description,
            required_skills=extract_skills_from_text(f"{title} {description}"),
            published_at=published_at,
            source=self.source_name,
            apply_url=raw_job["link"],
            raw_payload=raw_job,
        )
