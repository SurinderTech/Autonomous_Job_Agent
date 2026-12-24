from datetime import datetime
from typing import Any

from app.core.config import get_settings
from app.engine.geo import infer_country_code
from app.engine.url_security import clean_html_to_text
from app.sources.base import (
    JobSource,
    NormalizedJob,
    extract_skills_from_text,
    infer_employment_type,
    infer_workplace_type,
)


class AdzunaSource(JobSource):
    source_name = "adzuna"
    allowed_domains = {"api.adzuna.com"}
    requires_api_key = True
    optional_api_key = "ADZUNA_APP_ID / ADZUNA_APP_KEY"
    supports_company_boards = False
    docs_url = "https://developer.adzuna.com/"
    rate_limit_note = "Optional free-tier API credentials in .env; skipped when unconfigured"

    async def fetch_jobs(self, query: str, **kwargs: Any) -> list[NormalizedJob]:
        settings = get_settings()
        if not settings.ADZUNA_APP_ID or not settings.ADZUNA_APP_KEY:
            return []

        raw_query = (query or "").strip()
        location = (kwargs.get("location") or "").strip()
        if "|" in raw_query and not location:
            raw_query, location = [part.strip() for part in raw_query.split("|", 1)]

        country = kwargs.get("country") or infer_country_code(location or raw_query)
        page = kwargs.get("page", 1)
        url = f"https://api.adzuna.com/v1/api/jobs/{country}/search/{page}"
        params: dict[str, Any] = {
            "app_id": settings.ADZUNA_APP_ID,
            "app_key": settings.ADZUNA_APP_KEY,
            "what": raw_query or "Software Engineer",
            "results_per_page": kwargs.get("limit", 25),
            "content-type": "application/json",
        }
        if location and location.lower() not in {"remote", "anywhere", "worldwide"}:
            # Adzuna `where` matches cleaner with city name (e.g. "Mohali" vs "Mohali, Punjab")
            params["where"] = location.split(",")[0].strip()

        data = await self._request_json("GET", url, params=params)
        results = data.get("results", []) if isinstance(data, dict) else []
        return [self.normalize(item, country=country) for item in results]

    def normalize(self, raw_job: dict[str, Any], **kwargs: Any) -> NormalizedJob:
        title = raw_job.get("title", "Untitled Role")
        company = (raw_job.get("company") or {}).get("display_name") or "Unknown"
        location = (raw_job.get("location") or {}).get("display_name")
        description = clean_html_to_text(raw_job.get("description", ""))
        created_raw = raw_job.get("created")
        published_at = None
        if created_raw:
            try:
                published_at = datetime.fromisoformat(created_raw.replace("Z", "+00:00"))
            except ValueError:
                published_at = None
        country = kwargs.get("country", "in")
        currency = "INR" if country == "in" else ("GBP" if country == "gb" else "USD")
        salary_min = raw_job.get("salary_min")
        salary_max = raw_job.get("salary_max")
        return NormalizedJob(
            external_id=str(raw_job["id"]),
            title=title,
            company=company,
            location=location,
            employment_type=raw_job.get("contract_time") or infer_employment_type(title, description),
            workplace_type=infer_workplace_type(location, description),
            description=description,
            required_skills=extract_skills_from_text(f"{title} {description}"),
            salary_min=int(salary_min) if salary_min is not None else None,
            salary_max=int(salary_max) if salary_max is not None else None,
            currency=currency if (salary_min or salary_max) else None,
            published_at=published_at,
            source=self.source_name,
            apply_url=raw_job["redirect_url"],
            raw_payload=raw_job,
        )
