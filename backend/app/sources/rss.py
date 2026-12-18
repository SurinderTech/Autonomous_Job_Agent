from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
from typing import Any

import feedparser

from app.engine.url_security import clean_html_to_text
from app.sources.base import (
    JobSource,
    NormalizedJob,
    extract_skills_from_text,
    infer_employment_type,
    infer_workplace_type,
)


class RSSSource(JobSource):
    source_name = "rss"
    requires_api_key = False
    supports_company_boards = True
    docs_url = "https://www.rssboard.org/rss-specification"
    rate_limit_note = "No API key required; supply public RSS/Atom feed URL"
    requires_api_key = False
    supports_company_boards = True
    rate_limit_note = "No API key required; add valid public RSS/Atom job feed URLs"

    async def fetch_jobs(self, query: str, **kwargs: Any) -> list[NormalizedJob]:
        feed_url = query.strip()
        company_name = kwargs.get("company_name") or "RSS Feed"
        xml_text = await self._request_text(feed_url)
        parsed = feedparser.parse(xml_text)
        entries = parsed.get("entries", [])
        return [self.normalize(dict(entry), company_name=company_name) for entry in entries]

    def normalize(self, raw_job: dict[str, Any], **kwargs: Any) -> NormalizedJob:
        title = raw_job.get("title", "Untitled Role")
        link = raw_job.get("link", "")
        summary = clean_html_to_text(raw_job.get("summary") or raw_job.get("description", ""))
        external_id = raw_job.get("id") or hashlib.sha256(link.encode("utf-8")).hexdigest()[:24]
        published_at = None
        if raw_job.get("published"):
            try:
                dt = parsedate_to_datetime(raw_job["published"])
                published_at = dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
            except (TypeError, ValueError):
                published_at = None
        company = raw_job.get("author") or kwargs.get("company_name", "Unknown")
        return NormalizedJob(
            external_id=str(external_id),
            title=title,
            company=company,
            location=None,
            employment_type=infer_employment_type(title, summary),
            workplace_type=infer_workplace_type(None, f"{title} {summary}"),
            description=summary,
            required_skills=extract_skills_from_text(f"{title} {summary}"),
            published_at=published_at,
            source=self.source_name,
            apply_url=link,
            raw_payload={"title": title, "link": link},
        )
