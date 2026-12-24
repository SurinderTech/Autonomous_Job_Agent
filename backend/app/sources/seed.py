from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import JobSource

DEFAULT_SOURCES = [
    ("Greenhouse ATS", "greenhouse", "ats", 180),
    ("Lever ATS", "lever", "ats", 180),
    ("Ashby ATS", "ashby", "ats", 180),
    ("SmartRecruiters ATS", "smartrecruiters", "ats", 300),
    ("Workable ATS", "workable", "ats", 300),
    ("Recruitee ATS", "recruitee", "ats", 300),
    ("Personio ATS", "personio", "ats", 300),
    ("Remotive Remote Feed", "remotive", "aggregator", 3600),
    ("RemoteOK Feed", "remoteok", "aggregator", 900),
    ("Arbeitnow Feed", "arbeitnow", "aggregator", 600),
    ("RSS Job Feeds", "rss", "rss", 600),
    ("Adzuna Search", "adzuna", "aggregator", 900),
    ("Jooble Search", "jooble", "aggregator", 900),
    ("Google Jobs (SerpAPI)", "google_jobs", "search", 900),
    ("Firecrawl Career Scraper", "firecrawl", "search", 900),
]


async def seed_default_sources(db: AsyncSession) -> bool:
    """Ensure every registered default source adapter exists in JobSource."""
    existing_adapters = set((await db.scalars(select(JobSource.adapter_type))).all())
    added = False
    for name, adapter_type, category, interval in DEFAULT_SOURCES:
        if adapter_type in existing_adapters:
            continue
        db.add(
            JobSource(
                name=name,
                adapter_type=adapter_type,
                category=category,
                poll_interval_seconds=interval,
                is_enabled=True,
                health_status="healthy",
            )
        )
        added = True
    if added:
        await db.commit()
    return added
