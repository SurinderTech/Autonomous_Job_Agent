from datetime import datetime
from typing import Any

from app.engine.url_security import clean_html_to_text
from app.sources.base import (
    JobSource,
    NormalizedJob,
    extract_skills_from_text,
    infer_employment_type,
    infer_workplace_type,
)


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


class GreenhouseSource(JobSource):
    source_name = "greenhouse"
    allowed_domains = {"boards-api.greenhouse.io"}

    async def fetch_jobs(self, query: str, **kwargs: Any) -> list[NormalizedJob]:
        company_slug = query.strip()
        company_name = kwargs.get("company_name") or company_slug.replace("-", " ").title()
        url = f"https://boards-api.greenhouse.io/v1/boards/{company_slug}/jobs"
        data = await self._request_json("GET", url, params={"content": "true"})
        jobs = data.get("jobs", []) if isinstance(data, dict) else []
        return [self.normalize(item, company_name=company_name) for item in jobs]

    def normalize(self, raw_job: dict[str, Any], **kwargs: Any) -> NormalizedJob:
        title = raw_job.get("title", "Untitled Role")
        location = (raw_job.get("location") or {}).get("name")
        description = clean_html_to_text(raw_job.get("content", ""))
        company = kwargs.get("company_name") or raw_job.get("company", "Unknown")
        return NormalizedJob(
            external_id=str(raw_job["id"]),
            title=title,
            company=company,
            location=location,
            employment_type=infer_employment_type(title, description),
            workplace_type=infer_workplace_type(location, description),
            description=description,
            required_skills=extract_skills_from_text(f"{title} {description}"),
            published_at=_parse_iso(raw_job.get("updated_at")),
            source=self.source_name,
            apply_url=raw_job["absolute_url"],
            raw_payload=raw_job,
        )
