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


class AshbySource(JobSource):
    source_name = "ashby"
    allowed_domains = {"api.ashbyhq.com"}

    async def fetch_jobs(self, query: str, **kwargs: Any) -> list[NormalizedJob]:
        board_name = query.strip()
        company_name = kwargs.get("company_name") or board_name.replace("-", " ").title()
        url = f"https://api.ashbyhq.com/posting-api/job-board/{board_name}"
        data = await self._request_json("GET", url)
        jobs = data.get("jobs", []) if isinstance(data, dict) else []
        return [self.normalize(item, company_name=company_name) for item in jobs]

    def normalize(self, raw_job: dict[str, Any], **kwargs: Any) -> NormalizedJob:
        title = raw_job.get("title", "Untitled Role")
        location = raw_job.get("location")
        description = clean_html_to_text(
            raw_job.get("descriptionHtml") or raw_job.get("descriptionPlain", "")
        )
        published_raw = raw_job.get("publishedAt")
        published_at = None
        if published_raw:
            try:
                published_at = datetime.fromisoformat(published_raw.replace("Z", "+00:00"))
            except ValueError:
                published_at = None

        is_remote = raw_job.get("isRemote")
        workplace = "remote" if is_remote else infer_workplace_type(location, description)
        emp_type = (raw_job.get("employmentType") or "").lower() or infer_employment_type(
            title, description
        )
        return NormalizedJob(
            external_id=str(raw_job["id"]),
            title=title,
            company=kwargs.get("company_name") or "Unknown",
            location=location,
            employment_type=emp_type,
            workplace_type=workplace,
            description=description,
            required_skills=extract_skills_from_text(f"{title} {description}"),
            published_at=published_at,
            source=self.source_name,
            apply_url=raw_job["jobUrl"],
            raw_payload=raw_job,
        )
