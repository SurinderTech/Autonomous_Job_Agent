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


def _to_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        num = int(float(value))
        return num if num > 0 else None
    except (TypeError, ValueError):
        return None


class RemoteOKSource(JobSource):
    source_name = "remoteok"
    allowed_domains = {"remoteok.com"}
    requires_api_key = False
    supports_company_boards = False
    docs_url = "https://remoteok.com/api"
    rate_limit_note = "No API key required; public remote JSON feed"

    async def fetch_jobs(self, query: str = "", **kwargs: Any) -> list[NormalizedJob]:
        data = await self._request_json("GET", "https://remoteok.com/api")
        if not isinstance(data, list):
            return []
        limit = int(kwargs.get("limit", 50))
        q = (query or "").strip().lower()
        ignore_filter = q in {"", "all", "default", "remote"}
        jobs: list[NormalizedJob] = []
        for item in data:
            if not isinstance(item, dict) or not item.get("id") or not item.get("position"):
                continue
            if not ignore_filter:
                haystack = " ".join(
                    [
                        str(item.get("position", "")),
                        str(item.get("company", "")),
                        " ".join(str(t) for t in (item.get("tags") or [])),
                    ]
                ).lower()
                if not any(tok in haystack for tok in q.split()):
                    continue
            jobs.append(self.normalize(item))
            if len(jobs) >= limit:
                break
        return jobs

    def normalize(self, raw_job: dict[str, Any], **kwargs: Any) -> NormalizedJob:
        title = raw_job.get("position") or "Untitled Role"
        company = raw_job.get("company") or "Unknown"
        location = raw_job.get("location") or "Remote"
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
        apply_url = raw_job.get("apply_url") or raw_job.get("url") or f"https://remoteok.com/remote-jobs/{raw_job['id']}"
        s_min = _to_int(raw_job.get("salary_min"))
        s_max = _to_int(raw_job.get("salary_max"))
        return NormalizedJob(
            external_id=str(raw_job["id"]),
            title=title,
            company=company,
            location=location,
            employment_type=infer_employment_type(title, description),
            workplace_type="remote",
            experience_level=infer_experience_level(title, description),
            description=description,
            required_skills=merged_skills,
            salary_min=s_min,
            salary_max=s_max,
            currency="USD" if (s_min or s_max) else None,
            published_at=_parse_iso(raw_job.get("date")),
            source=self.source_name,
            apply_url=apply_url,
            raw_payload=raw_job,
        )
