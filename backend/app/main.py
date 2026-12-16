from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.base import Base
from app.db.session import AsyncSessionLocal, engine
import app.models  # noqa: F401
from app.models.entities import JobSource

DEFAULT_SOURCES = [
    ("Greenhouse ATS", "greenhouse", "ats", 180),
    ("Lever ATS", "lever", "ats", 180),
    ("Ashby ATS", "ashby", "ats", 180),
    ("SmartRecruiters ATS", "smartrecruiters", "ats", 300),
    ("Workable ATS", "workable", "ats", 300),
    ("Adzuna Search", "adzuna", "aggregator", 900),
    ("Jooble Search", "jooble", "aggregator", 900),
    ("Arbeitnow Feed", "arbeitnow", "aggregator", 600),
    ("RSS Job Feeds", "rss", "rss", 600),
    ("Firecrawl Career Scraper", "firecrawl", "search", 900),
]


async def seed_default_sources(db: AsyncSession) -> None:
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


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    configure_logging(settings.DEBUG)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncSessionLocal() as db:
        await seed_default_sources(db)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.effective_cors_origins,
        allow_origin_regex=settings.effective_cors_origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)

    @app.get("/", tags=["health"])
    async def root() -> dict[str, str]:
        return {
            "service": settings.APP_NAME,
            "status": "ok",
            "docs": "/docs",
            "api_prefix": settings.API_V1_PREFIX,
        }

    return app


app = create_app()
