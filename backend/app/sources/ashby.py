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


def _extract_ashby_compensation(raw_job: dict[str, Any]) -> tuple[int | None, int | None, str | None]:
    comp = raw_job.get("compensation")
    if not isinstance(comp, dict):
        return None, None, None
    comps = comp.get("summaryComponents") or []
    for item in comps:
        if not isinstance(item, dict):
            continue
        if item.get("compensationType") in {"Salary", "BaseSalary", None}:
            min_v = item.get("minValue")
            max_v = item.get("maxValue")
            cur = item.get("currencyCode")
            if isinstance(min_v, (int, float)) or isinstance(max_v, (int, float)):
                return (
                    int(min_v) if isinstance(min_v, (int, float)) else None,
                    int(max_v) if isinstance(max_v, (int, float)) else None,
                    str(cur) if cur else None,
                )
    return None, None, None


class AshbySource(JobSource):
    source_name = "ashby"
    allowed_domains = {"api.ashbyhq.com"}
    requires_api_key = False
    supports_company_boards = True
    docs_url = "https://developers.ashbyhq.com/docs/public-job-posting-api"
    rate_limit_note = "No API key required for public job boards"

    async def fetch_jobs(self, query: str, **kwargs: Any) -> list[NormalizedJob]:
        board_name = query.strip()
        company_name = kwargs.get("company_name") or board_name.replace("-", " ").title()
        url = f"https://api.ashbyhq.com/posting-api/job-board/{board_name}"
        data = await self._request_json("GET", url, params={"includeCompensation": "true"})
        jobs = data.get("jobs", []) if isinstance(data, dict) else []
        return [self.normalize(item, company_name=company_name) for item in jobs]

    def normalize(self, raw_job: dict[str, Any], **kwargs: Any) -> NormalizedJob:
        title = raw_job.get("title", "Untitled Role")
        location = raw_job.get("location")
        department = raw_job.get("department") or raw_job.get("team")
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
        wt = raw_job.get("workplaceType")
        if is_remote:
            workplace = "remote"
        elif isinstance(wt, str) and wt.strip():
            workplace = wt.lower()
        else:
            workplace = infer_workplace_type(location, description)

        emp_type = (raw_job.get("employmentType") or "").lower() or infer_employment_type(
            title, description
        )
        sal_min, sal_max, currency = _extract_ashby_compensation(raw_job)
        return NormalizedJob(
            external_id=str(raw_job["id"]),
            title=title,
            company=kwargs.get("company_name") or "Unknown",
            location=location,
            department=str(department)[:120] if department else None,
            employment_type=emp_type,
            workplace_type=workplace,
            experience_level=infer_experience_level(title, description),
            description=description,
            required_skills=extract_skills_from_text(f"{title} {description}"),
            salary_min=sal_min,
            salary_max=sal_max,
            currency=currency,
            published_at=published_at,
            source=self.source_name,
            apply_url=raw_job.get("jobUrl") or raw_job["applyUrl"],
            raw_payload=raw_job,
        )
