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


DIRECT_ATS_HINTS = (
    "greenhouse.io",
    "lever.co",
    "ashbyhq.com",
    "workable.com",
    "smartrecruiters.com",
    "recruitee.com",
    "bamboohr.com",
    "myworkdayjobs.com",
    "zohorecruit",
    "darwinbox",
    "keka.com",
    "rippling.com",
)
AGGREGATOR_HINTS = (
    "simplyhired.",
    "shine.com",
    "talent.com",
    "jobrapido.",
    "jooble.",
    "neuvoo.",
    "adzuna.",
    "foundit.",
    "timesjobs.",
    "naukri.com",
    "indeed.",
    "glassdoor.",
    "ambitionbox.",
    "linkedin.com",
    "ziprecruiter.",
)


def _rank_apply_option(opt: dict[str, Any]) -> tuple[int, str]:
    link = str(opt.get("link") or "").strip().lower()
    title = str(opt.get("title") or "").strip().lower()
    if any(d in link for d in DIRECT_ATS_HINTS):
        return (0, link)
    if "company website" in title or "apply on company" in title or "careers" in link:
        return (1, link)
    if any(d in link for d in AGGREGATOR_HINTS):
        # Put SimplyHired/aggregators behind direct career sites, LinkedIn/Naukri slightly ahead of SimplyHired
        if "simplyhired." in link:
            return (4, link)
        return (3, link)
    return (2, link)


class GoogleJobsSerpApiSource(JobSource):
    """
    Local onsite, hybrid & remote job search powered by SerpAPI Google Jobs
    (aggregates LinkedIn, Naukri, Indeed, Glassdoor, Wellfound & company career pages).
    """

    source_name = "google_jobs"
    allowed_domains = {"serpapi.com"}
    requires_api_key = True
    optional_api_key = "SERPAPI_API_KEY"
    supports_company_boards = False
    docs_url = "https://serpapi.com/google-jobs-api"
    rate_limit_note = "Optional API key (SERPAPI_API_KEY) for live Google Jobs local & onsite discovery"

    async def fetch_jobs(self, query: str, **kwargs: Any) -> list[NormalizedJob]:
        settings = get_settings()
        if not settings.SERPAPI_API_KEY:
            return []

        raw_query = (query or "").strip()
        location = (kwargs.get("location") or "").strip()
        if "|" in raw_query and not location:
            raw_query, location = [part.strip() for part in raw_query.split("|", 1)]
        if not raw_query:
            raw_query = "Software Engineer"

        search_q = f"{raw_query} {location}".strip() if location else raw_query
        country = kwargs.get("country") or infer_country_code(location or raw_query)

        params: dict[str, Any] = {
            "engine": "google_jobs",
            "q": search_q,
            "gl": country,
            "hl": "en",
            "api_key": settings.SERPAPI_API_KEY,
        }
        if location and location.lower() not in {"remote", "anywhere", "worldwide"}:
            # Google Jobs works cleanly with City, Region or City, Country
            loc_str = location if ("," in location or country != "in") else f"{location}, India"
            if country == "in" and "india" not in loc_str.lower():
                loc_str = f"{loc_str}, India"
            params["location"] = loc_str

        data = await self._request_json(
            "GET", "https://serpapi.com/search.json", params=params
        )
        jobs = data.get("jobs_results", []) if isinstance(data, dict) else []
        out: list[NormalizedJob] = []
        for item in jobs[: int(kwargs.get("limit", 15))]:
            if not isinstance(item, dict):
                continue
            try:
                out.append(self.normalize(item, fallback_location=location))
            except Exception:
                continue
        return out

    def normalize(self, raw_job: dict[str, Any], **kwargs: Any) -> NormalizedJob:
        title = str(raw_job.get("title") or "Untitled Role").strip()
        company = str(raw_job.get("company_name") or "Unknown Company").strip()
        location = raw_job.get("location") or kwargs.get("fallback_location")
        description = clean_html_to_text(str(raw_job.get("description") or ""))

        detected = raw_job.get("detected_extensions") or {}
        if not isinstance(detected, dict):
            detected = {}
        extensions = raw_job.get("extensions") or []
        ext_text = " ".join(str(x) for x in extensions if x)

        apply_options = raw_job.get("apply_options") or []
        apply_url = ""
        if isinstance(apply_options, list):
            valid_opts = [
                opt
                for opt in apply_options
                if isinstance(opt, dict) and str(opt.get("link") or "").strip()
            ]
            if valid_opts:
                valid_opts.sort(key=_rank_apply_option)
                apply_url = str(valid_opts[0]["link"]).strip()
        if not apply_url:
            apply_url = str(raw_job.get("share_link") or "").strip()

        schedule_type = str(detected.get("schedule_type") or "")
        emp_type = (
            schedule_type.lower()
            if schedule_type
            else (infer_employment_type(title, f"{description} {ext_text}") or "")
        )
        if "intern" in emp_type:
            emp_type = "internship"
        elif "part" in emp_type:
            emp_type = "part-time"
        elif "contract" in emp_type:
            emp_type = "contract"
        else:
            emp_type = "full-time"

        if detected.get("work_from_home") is True or "work from home" in ext_text.lower():
            wp = "remote"
        elif "hybrid" in f"{title} {location or ''} {description[:400]}".lower():
            wp = "hybrid"
        else:
            wp = infer_workplace_type(location, f"{title} {ext_text}")

        return NormalizedJob(
            external_id=str(raw_job.get("job_id") or apply_url)[:250],
            title=title[:255],
            company=company[:255],
            location=str(location)[:255] if location else None,
            employment_type=emp_type,
            workplace_type=wp,
            description=description[:12000],
            required_skills=extract_skills_from_text(f"{title} {description}"),
            source=self.source_name,
            apply_url=apply_url,
            raw_payload={"title": title, "company": company, "location": location},
        )
