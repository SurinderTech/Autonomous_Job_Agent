from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)) -> dict[str, str]:
    await db.execute(text("SELECT 1"))
    bind = db.get_bind()
    dialect = bind.dialect.name if bind is not None else "unknown"
    return {
        "status": "ok",
        "service": "autonomous-job-agent-backend",
        "database": "ok",
        "database_backend": dialect,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
