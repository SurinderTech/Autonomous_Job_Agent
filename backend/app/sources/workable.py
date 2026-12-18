from datetime import datetime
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


class WorkableSource(JobSource):
    source_name = "workable"
    allowed_domains = {"apply.workable.com"}
    requires_api_key = False
    supports_company_boards = True
    docs_url = "https://apply.workable.com/"
    rate_limit_note = "No API key required for public Workable job boards"

    async def fetch_jobs(self, query: str, **kwargs: Any) -> list[NormalizedJob]:
        account_slug = query.strip()
        company_name = kwargs.get("company_name") or account_slug.replace("-", " ").title()
        url = f"https://apply.workable.com/api/v3/accounts/{account_slug}/jobs"
        data = await self._request_json(
            "POST", url, json_body={"query": "", "department": [], "worktype": []}
        )
        jobs = data.get("results", []) if isinstance(data, dict) else []
        return [
            self.normalize(item, company_name=company_name, account_slug=account_slug)
            for item in jobs
        ]

    def normalize(self, raw_job: dict[str, Any], **kwargs: Any) -> NormalizedJob:
        title = raw_job.get("title", "Untitled Role")
        loc = raw_job.get("location") or {}
        location = ", ".join(p for p in [loc.get("city"), loc.get("country")] if p) or None
        depts = raw_job.get("department")
        department = (
            ", ".join(depts)
            if isinstance(depts, list) and depts
            else (str(depts) if isinstance(depts, str) and depts else None)
        )
        shortcode = raw_job.get("shortcode") or raw_job.get("id")
        account_slug = kwargs.get("account_slug", "")
        apply_url = raw_job.get("url") or f"https://apply.workable.com/{account_slug}/j/{shortcode}/"
        description = clean_html_to_text(raw_job.get("description", ""))
        published_raw = raw_job.get("published")
        published_at = None
        if published_raw:
            try:
                published_at = datetime.fromisoformat(published_raw.replace("Z", "+00:00"))
            except ValueError:
                published_at = None
        workplace = "remote" if raw_job.get("remote") else infer_workplace_type(location, description)
        return NormalizedJob(
            external_id=str(shortcode),
            title=title,
            company=kwargs.get("company_name") or "Unknown",
            location=location,
            department=department[:120] if department else None,
            employment_type=(raw_job.get("type") or "").lower()
            or infer_employment_type(title, description),
            workplace_type=workplace,
            experience_level=infer_experience_level(title, description),
            description=description,
            required_skills=extract_skills_from_text(f"{title} {description}"),
            published_at=published_at,
            source=self.source_name,
            apply_url=apply_url,
            raw_payload=raw_job,
        )
