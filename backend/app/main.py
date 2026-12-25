from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.base import Base
from app.db.session import AsyncSessionLocal, engine
import app.models  # noqa: F401
from app.sources.seed import DEFAULT_SOURCES, seed_default_sources


def _ensure_preference_columns(sync_conn) -> None:
    """Idempotently add newer preference columns onto existing databases."""
    columns = [
        ("max_distance_km", "INTEGER NOT NULL DEFAULT 100"),
        ("preferred_country", "VARCHAR(16) NOT NULL DEFAULT 'IN'"),
        ("preferred_state", "VARCHAR(120)"),
        ("remote_scope", "VARCHAR(32) NOT NULL DEFAULT 'worldwide'"),
        ("auto_apply_min_score", "DOUBLE PRECISION NOT NULL DEFAULT 70.0"),
        ("auto_apply_enabled", "BOOLEAN NOT NULL DEFAULT TRUE"),
        ("has_salary_only", "BOOLEAN NOT NULL DEFAULT FALSE"),
        ("recent_days", "INTEGER"),
    ]
    dialect = sync_conn.dialect.name
    if dialect == "postgresql":
        for col_name, col_def in columns:
            sync_conn.execute(
                text(
                    f"ALTER TABLE job_preferences ADD COLUMN IF NOT EXISTS {col_name} {col_def}"
                )
            )
    elif dialect == "sqlite":
        existing = {
            row[1]
            for row in sync_conn.execute(text("PRAGMA table_info(job_preferences)")).fetchall()
        }
        for col_name, col_def in columns:
            if col_name not in existing:
                sqlite_def = col_def.replace("DOUBLE PRECISION", "REAL")
                sync_conn.execute(
                    text(f"ALTER TABLE job_preferences ADD COLUMN {col_name} {sqlite_def}")
                )


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    configure_logging(settings.DEBUG)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            await conn.run_sync(_ensure_preference_columns)
        async with AsyncSessionLocal() as db:
            await seed_default_sources(db)
    except Exception as exc:
        # Never crash ASGI startup on transient serverless database cold-start wakes.
        logger.warning(f"Startup DB initialization deferred: {exc}")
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
