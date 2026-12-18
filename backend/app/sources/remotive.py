from datetime import datetime
from typing import Any

from app.engine.url_security import clean_html_to_text
from app.sources.base import (
    JobSource,
    NormalizedJob,
    extract_skills_from_text,
    infer_employment_type,
    infer_experience_level,
)


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


class RemotiveSource(JobSource):
    source_name = "remotive"
    allowed_domains = {"remotive.com"}
    requires_api_key = False
    supports_company_boards = False
    docs_url = "https://remotive.com/api-documentation"
    rate_limit_note = "No API key required; global remote jobs API (limit 50 per poll)"

    async def fetch_jobs(self, query: str = "", **kwargs: Any) -> list[NormalizedJob]:
        params: dict[str, Any] = {"limit": int(kwargs.get("limit", 50))}
        clean_query = (query or "").strip()
        if clean_query and clean_query.lower() not in {"all", "default", "remote", "software engineer"}:
            params["search"] = clean_query
        data = await self._request_json(
            "GET",
            "https://remotive.com/api/remote-jobs",
            params=params,
        )
        jobs = data.get("jobs", []) if isinstance(data, dict) else []
        return [self.normalize(item) for item in jobs if isinstance(item, dict)]

    def normalize(self, raw_job: dict[str, Any], **kwargs: Any) -> NormalizedJob:
        title = raw_job.get("title") or "Untitled Role"
        company = raw_job.get("company_name") or "Unknown"
        location = raw_job.get("candidate_required_location") or "Remote"
        department = raw_job.get("category") or None
        description = clean_html_to_text(raw_job.get("description") or "")
        tags = [str(t).strip() for t in (raw_job.get("tags") or []) if t]
        extracted = extract_skills_from_text(f"{title} {description} {' '.join(tags)}")
        seen_lower = {s.lower() for s in extracted}
        merged_skills = list(extracted)
        for tag in tags:
            if len(tag) <= 30 and tag.lower() not in seen_lower:
                seen_lower.add(tag.lower())
                merged_skills.append(tag)
        merged_skills = merged_skills[:25]
        return NormalizedJob(
            external_id=str(raw_job["id"]),
            title=title,
            company=company,
            location=location,
            department=department[:120] if isinstance(department, str) and department else None,
            employment_type=infer_employment_type(raw_job.get("job_type") or title, description),
            workplace_type="remote",
            experience_level=infer_experience_level(title, description),
            description=description,
            required_skills=merged_skills,
            published_at=_parse_iso(raw_job.get("publication_date")),
            source=self.source_name,
            apply_url=raw_job["url"],
            raw_payload=raw_job,
        )
