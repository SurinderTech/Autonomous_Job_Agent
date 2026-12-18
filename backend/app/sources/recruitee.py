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


class RecruiteeSource(JobSource):
    source_name = "recruitee"
    allowed_domains = {"recruitee.com"}
    requires_api_key = False
    supports_company_boards = True
    docs_url = "https://docs.recruitee.com/reference/getting-started-1"
    rate_limit_note = "No API key required; public company offers API"

    async def fetch_jobs(self, query: str, **kwargs: Any) -> list[NormalizedJob]:
        company_slug = query.strip().lower()
        company_name = kwargs.get("company_name") or company_slug.replace("-", " ").title()
        url = f"https://{company_slug}.recruitee.com/api/offers/"
        data = await self._request_json("GET", url)
        offers = data.get("offers", []) if isinstance(data, dict) else []
        return [
            self.normalize(item, company_slug=company_slug, company_name=company_name)
            for item in offers
            if isinstance(item, dict) and item.get("status", "published") == "published"
        ]

    def normalize(self, raw_job: dict[str, Any], **kwargs: Any) -> NormalizedJob:
        company_slug = kwargs.get("company_slug", "company")
        title = raw_job.get("title") or "Untitled Role"
        company = raw_job.get("company_name") or kwargs.get("company_name") or company_slug.title()
        location = raw_job.get("location") or ", ".join(
            part for part in [raw_job.get("city"), raw_job.get("country")] if part
        ) or None
        department = raw_job.get("department")
        raw_desc = (raw_job.get("description") or "") + "\n" + (raw_job.get("requirements") or "")
        description = clean_html_to_text(raw_desc)
        workplace = (
            "remote"
            if raw_job.get("remote") is True
            else ("hybrid" if raw_job.get("hybrid") is True else infer_workplace_type(location, description))
        )
        emp_hint = raw_job.get("employment_type_code") or title
        exp_hint = f"{title} {raw_job.get('experience_code') or ''}".strip()
        apply_url = (
            raw_job.get("careers_apply_url")
            or raw_job.get("careers_url")
            or raw_job.get("url")
            or f"https://{company_slug}.recruitee.com/o/{raw_job.get('slug', raw_job.get('id', ''))}"
        )
        return NormalizedJob(
            external_id=str(raw_job["id"]),
            title=title,
            company=company,
            location=location,
            department=department[:120] if isinstance(department, str) and department else None,
            employment_type=infer_employment_type(str(emp_hint), description),
            workplace_type=workplace,
            experience_level=infer_experience_level(exp_hint, description),
            description=description,
            required_skills=extract_skills_from_text(f"{title} {description}"),
            salary_min=_to_int(raw_job.get("min_salary")),
            salary_max=_to_int(raw_job.get("max_salary")),
            currency=raw_job.get("currency"),
            published_at=_parse_iso(raw_job.get("published_at") or raw_job.get("created_at")),
            source=self.source_name,
            apply_url=apply_url,
            raw_payload=raw_job,
        )
