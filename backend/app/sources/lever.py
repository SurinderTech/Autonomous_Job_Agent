from datetime import datetime, timezone
from typing import Any

from app.engine.url_security import clean_html_to_text
from app.sources.base import (
    JobSource,
    NormalizedJob,
    extract_skills_from_text,
    infer_employment_type,
    infer_experience_level,
    infer_workplace_type,
)


class LeverSource(JobSource):
    source_name = "lever"
    allowed_domains = {"api.lever.co"}
    requires_api_key = False
    supports_company_boards = True
    docs_url = "https://github.com/lever/postings-api"
    rate_limit_note = "No API key required for public postings"

    async def fetch_jobs(self, query: str, **kwargs: Any) -> list[NormalizedJob]:
        company_slug = query.strip()
        company_name = kwargs.get("company_name") or company_slug.replace("-", " ").title()
        url = f"https://api.lever.co/v0/postings/{company_slug}"
        data = await self._request_json("GET", url, params={"mode": "json"})
        jobs = data if isinstance(data, list) else []
        return [self.normalize(item, company_name=company_name) for item in jobs]

    def normalize(self, raw_job: dict[str, Any], **kwargs: Any) -> NormalizedJob:
        title = raw_job.get("text", "Untitled Role")
        categories = raw_job.get("categories") or {}
        location = categories.get("location")
        department = (
            categories.get("department") or categories.get("team") or None
        )
        commitment = (categories.get("commitment") or "").lower() or None
        description = clean_html_to_text(
            raw_job.get("description") or raw_job.get("descriptionPlain", "")
        )
        additional = clean_html_to_text(
            raw_job.get("additional") or raw_job.get("additionalPlain", "")
        )
        if additional:
            description = f"{description}\n\n{additional}".strip()
        created_ms = raw_job.get("createdAt")
        published_at = (
            datetime.fromtimestamp(created_ms / 1000, tz=timezone.utc)
            if isinstance(created_ms, (int, float))
            else None
        )
        company = kwargs.get("company_name") or "Unknown"
        workplace = raw_job.get("workplaceType") or infer_workplace_type(location, description)
        apply_url = raw_job.get("hostedUrl") or raw_job.get("applyUrl")
        return NormalizedJob(
            external_id=str(raw_job["id"]),
            title=title,
            company=company,
            location=location,
            department=str(department)[:120] if department else None,
            employment_type=commitment or infer_employment_type(title, description),
            workplace_type=workplace.lower() if isinstance(workplace, str) else None,
            experience_level=infer_experience_level(title, description),
            description=description,
            required_skills=extract_skills_from_text(f"{title} {description}"),
            published_at=published_at,
            source=self.source_name,
            apply_url=apply_url,
            raw_payload=raw_job,
        )
