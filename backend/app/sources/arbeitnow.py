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


class ArbeitnowSource(JobSource):
    source_name = "arbeitnow"
    allowed_domains = {"www.arbeitnow.com", "arbeitnow.com"}
    requires_api_key = False
    supports_company_boards = False
    docs_url = "https://www.arbeitnow.com/api/job-board-api"
    rate_limit_note = "No API key required; public European & remote jobs API"
    requires_api_key = False
    supports_company_boards = False
    docs_url = "https://www.arbeitnow.com/api/job-board-api"
    rate_limit_note = "No API key required; public European & remote job feed"

    async def fetch_jobs(self, query: str = "", **kwargs: Any) -> list[NormalizedJob]:
        url = "https://www.arbeitnow.com/api/job-board-api"
        data = await self._request_json("GET", url)
        jobs = data.get("data", []) if isinstance(data, dict) else []
        q_lower = query.strip().lower()
        normalized: list[NormalizedJob] = []
        for item in jobs:
            job = self.normalize(item)
            if not q_lower or q_lower in job.title.lower() or q_lower in job.description.lower():
                normalized.append(job)
        return normalized

    def normalize(self, raw_job: dict[str, Any], **kwargs: Any) -> NormalizedJob:
        title = raw_job.get("title", "Untitled Role")
        company = raw_job.get("company_name") or "Unknown"
        location = raw_job.get("location")
        description = clean_html_to_text(raw_job.get("description", ""))
        tags = raw_job.get("tags") or []
        skills = list(dict.fromkeys(tags + extract_skills_from_text(f"{title} {description}")))
        created_ts = raw_job.get("created_at")
        published_at = (
            datetime.fromtimestamp(created_ts, tz=timezone.utc)
            if isinstance(created_ts, (int, float))
            else None
        )
        workplace = "remote" if raw_job.get("remote") else infer_workplace_type(location, description)
        return NormalizedJob(
            external_id=str(raw_job.get("slug") or raw_job["url"]),
            title=title,
            company=company,
            location=location,
            employment_type=infer_employment_type(title, description),
            workplace_type=workplace,
            description=description,
            required_skills=skills,
            published_at=published_at,
            source=self.source_name,
            apply_url=raw_job["url"],
            raw_payload=raw_job,
        )
