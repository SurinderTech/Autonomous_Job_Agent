from app.sources.adzuna import AdzunaSource
from app.sources.arbeitnow import ArbeitnowSource
from app.sources.ashby import AshbySource
from app.sources.base import JobSource
from app.sources.firecrawl import FirecrawlSource
from app.sources.greenhouse import GreenhouseSource
from app.sources.jooble import JoobleSource
from app.sources.lever import LeverSource
from app.sources.personio import PersonioSource
from app.sources.recruitee import RecruiteeSource
from app.sources.remoteok import RemoteOKSource
from app.sources.remotive import RemotiveSource
from app.sources.rss import RSSSource
from app.sources.serpapi_jobs import GoogleJobsSerpApiSource
from app.sources.smartrecruiters import SmartRecruitersSource
from app.sources.workable import WorkableSource

ADAPTER_REGISTRY: dict[str, type[JobSource]] = {
    "greenhouse": GreenhouseSource,
    "lever": LeverSource,
    "ashby": AshbySource,
    "smartrecruiters": SmartRecruitersSource,
    "workable": WorkableSource,
    "recruitee": RecruiteeSource,
    "personio": PersonioSource,
    "remotive": RemotiveSource,
    "remoteok": RemoteOKSource,
    "adzuna": AdzunaSource,
    "jooble": JoobleSource,
    "arbeitnow": ArbeitnowSource,
    "rss": RSSSource,
    "firecrawl": FirecrawlSource,
    "google_jobs": GoogleJobsSerpApiSource,
}


def get_source_adapter(adapter_type: str) -> JobSource:
    cls = ADAPTER_REGISTRY.get(adapter_type.lower())
    if cls is None:
        raise ValueError(f"Unsupported source adapter type: {adapter_type!r}")
    return cls()
