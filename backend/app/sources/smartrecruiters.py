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


class SmartRecruitersSource(JobSource):
    source_name = "smartrecruiters"
    allowed_domains = {"api.smartrecruiters.com"}

    async def fetch_jobs(self, query: str, **kwargs: Any) -> list[NormalizedJob]:
        company_id = query.strip()
        company_name = kwargs.get("company_name") or company_id.replace("-", " ").title()
        url = f"https://api.smartrecruiters.com/v1/companies/{company_id}/postings"
        data = await self._request_json("GET", url, params={"limit": kwargs.get("limit", 50)})
        postings = data.get("content", []) if isinstance(data, dict) else []
        return [self.normalize(item, company_name=company_name) for item in postings]

    def normalize(self, raw_job: dict[str, Any], **kwargs: Any) -> NormalizedJob:
        title = raw_job.get("name", "Untitled Role")
        loc_obj = raw_job.get("location") or {}
        location_parts = [p for p in [loc_obj.get("city"), loc_obj.get("country")] if p]
        location = ", ".join(location_parts) or None
        company = (raw_job.get("company") or {}).get("name") or kwargs.get("company_name", "Unknown")
        ref_url = raw_job.get("ref") or f"https://jobs.smartrecruiters.com/{company}/{raw_job['id']}"
        description = clean_html_to_text(raw_job.get("jobAd", {}).get("sections", {}).get("jobDescription", {}).get("text", ""))
        released_raw = raw_job.get("releasedDate")
        published_at = None
        if released_raw:
            try:
                published_at = datetime.fromisoformat(released_raw.replace("Z", "+00:00"))
            except ValueError:
                published_at = None

        workplace = "remote" if loc_obj.get("remote") else infer_workplace_type(location, description)
        emp = ((raw_job.get("typeOfEmployment") or {}).get("label") or "").lower() or infer_employment_type(title, description)
        return NormalizedJob(
            external_id=str(raw_job["id"]),
            title=title,
            company=company,
            location=location,
            employment_type=emp,
            workplace_type=workplace,
            description=description,
            required_skills=extract_skills_from_text(f"{title} {description}"),
            published_at=published_at,
            source=self.source_name,
            apply_url=ref_url,
            raw_payload=raw_job,
        )
