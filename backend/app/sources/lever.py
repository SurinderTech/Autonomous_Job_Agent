from datetime import datetime, timezone
from typing import Any

from app.engine.url_security import clean_html_to_text
from app.sources.base import (
    JobSource,
    NormalizedJob,
    extract_skills_from_text,
    infer_employment_type,
    infer_workplace_type,
)


class LeverSource(JobSource):
    source_name = "lever"
    allowed_domains = {"api.lever.co"}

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
        commitment = (categories.get("commitment") or "").lower() or None
        description = clean_html_to_text(
            raw_job.get("description") or raw_job.get("descriptionPlain", "")
        )
        created_ms = raw_job.get("createdAt")
        published_at = (
            datetime.fromtimestamp(created_ms / 1000, tz=timezone.utc)
            if isinstance(created_ms, (int, float))
            else None
        )
        company = kwargs.get("company_name") or "Unknown"
        workplace = raw_job.get("workplaceType") or infer_workplace_type(location, description)
        return NormalizedJob(
            external_id=str(raw_job["id"]),
            title=title,
            company=company,
            location=location,
            employment_type=commitment or infer_employment_type(title, description),
            workplace_type=workplace.lower() if isinstance(workplace, str) else None,
            description=description,
            required_skills=extract_skills_from_text(f"{title} {description}"),
            published_at=published_at,
            source=self.source_name,
            apply_url=raw_job["hostedUrl"],
            raw_payload=raw_job,
        )
