from datetime import datetime
import re
from typing import Any
import xml.etree.ElementTree as ET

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


def _text(node: ET.Element, tag: str) -> str:
    child = node.find(tag)
    return (child.text or "").strip() if child is not None and child.text else ""


class PersonioSource(JobSource):
    source_name = "personio"
    allowed_domains = {"jobs.personio.de", "jobs.personio.com"}
    requires_api_key = False
    supports_company_boards = True
    docs_url = "https://developer.personio.de/docs/retrieving-open-job-positions"
    rate_limit_note = "No API key required; public XML career feed"

    async def fetch_jobs(self, query: str, **kwargs: Any) -> list[NormalizedJob]:
        raw_slug = query.strip().lower()
        domain_tld = "com" if raw_slug.endswith(".com") else "de"
        company_slug = re.sub(r"\.(de|com)$", "", raw_slug)
        company_name = kwargs.get("company_name") or company_slug.replace("-", " ").title()
        url = f"https://{company_slug}.jobs.personio.{domain_tld}/xml"
        xml_body = await self._request_text(url)
        # Strip any DOCTYPE declaration before ElementTree parsing as defense-in-depth.
        sanitized_xml = re.sub(r"<!DOCTYPE[^>]*>", "", xml_body, flags=re.IGNORECASE)
        root = ET.fromstring(sanitized_xml)
        results: list[NormalizedJob] = []
        for pos in root.findall(".//position"):
            pos_id = _text(pos, "id")
            if not pos_id:
                continue
            descriptions: list[str] = []
            for jd in pos.findall("./jobDescriptions/jobDescription"):
                heading = _text(jd, "name")
                val = _text(jd, "value")
                if heading or val:
                    descriptions.append(f"{heading}\n{clean_html_to_text(val)}".strip())
            raw_item = {
                "id": pos_id,
                "name": _text(pos, "name"),
                "subcompany": _text(pos, "subcompany"),
                "office": _text(pos, "office"),
                "department": _text(pos, "department"),
                "employmentType": _text(pos, "employmentType"),
                "seniority": _text(pos, "seniority"),
                "schedule": _text(pos, "schedule"),
                "createdAt": _text(pos, "createdAt"),
                "applyUrl": _text(pos, "applyUrl"),
                "description": "\n\n".join(descriptions),
                "domain_tld": domain_tld,
            }
            results.append(
                self.normalize(raw_item, company_slug=company_slug, company_name=company_name)
            )
        return results

    def normalize(self, raw_job: dict[str, Any], **kwargs: Any) -> NormalizedJob:
        company_slug = kwargs.get("company_slug", "company")
        domain_tld = raw_job.get("domain_tld", "de")
        title = raw_job.get("name") or "Untitled Role"
        company = raw_job.get("subcompany") or kwargs.get("company_name") or company_slug.title()
        location = raw_job.get("office") or None
        department = raw_job.get("department") or None
        description = raw_job.get("description") or ""
        emp_hint = f"{raw_job.get('schedule') or ''} {raw_job.get('employmentType') or ''} {title}"
        exp_hint = f"{raw_job.get('seniority') or ''} {title}"
        apply_url = (
            raw_job.get("applyUrl")
            or f"https://{company_slug}.jobs.personio.{domain_tld}/job/{raw_job['id']}"
        )
        return NormalizedJob(
            external_id=str(raw_job["id"]),
            title=title,
            company=company,
            location=location,
            department=department[:120] if isinstance(department, str) and department else None,
            employment_type=infer_employment_type(emp_hint, description),
            workplace_type=infer_workplace_type(location, description),
            experience_level=infer_experience_level(exp_hint, description),
            description=description,
            required_skills=extract_skills_from_text(f"{title} {description}"),
            published_at=_parse_iso(raw_job.get("createdAt")),
            source=self.source_name,
            apply_url=apply_url,
            raw_payload=raw_job,
        )
