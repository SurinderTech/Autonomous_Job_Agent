from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_admin_user
from app.db.session import get_db
from app.models.entities import CrawlRun, JobSource, SystemLog, User

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/overview")
async def admin_overview(
    _: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    sources = (await db.scalars(select(JobSource))).all()
    recent_runs = (
        await db.scalars(select(CrawlRun).order_by(CrawlRun.started_at.desc()).limit(25))
    ).all()
    logs = (
        await db.scalars(select(SystemLog).order_by(SystemLog.created_at.desc()).limit(50))
    ).all()

    return {
        "sources": [
            {
                "id": s.id,
                "name": s.name,
                "adapter_type": s.adapter_type,
                "health_status": s.health_status,
                "last_polled_at": s.last_polled_at,
                "last_error": s.last_error,
            }
            for s in sources
        ],
        "recent_crawl_runs": [
            {
                "id": r.id,
                "source_id": r.source_id,
                "status": r.status,
                "jobs_fetched": r.jobs_fetched,
                "jobs_created": r.jobs_created,
                "jobs_deduplicated": r.jobs_deduplicated,
                "duration_ms": r.duration_ms,
                "error_message": r.error_message,
                "started_at": r.started_at,
            }
            for r in recent_runs
        ],
        "system_logs": [
            {
                "id": l.id,
                "level": l.level,
                "component": l.component,
                "message": l.message,
                "created_at": l.created_at,
            }
            for l in logs
        ],
    }
