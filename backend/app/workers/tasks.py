from contextlib import asynccontextmanager
import asyncio
from datetime import datetime, timezone

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.db.session import create_db_engine
from app.engine.pipeline import run_source_crawl
from app.models.entities import JobSource, SystemLog
from app.workers.celery_app import celery_app


@asynccontextmanager
async def _task_db_session():
    """Create a per-event-loop async session so asyncio.run() tasks never reuse closed loops."""
    settings = get_settings()
    task_engine = create_db_engine(settings.DATABASE_URL, use_pool=False)
    session_factory = async_sessionmaker(
        bind=task_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    try:
        async with session_factory() as db:
            yield db
    finally:
        await task_engine.dispose()


async def _poll_category_async(category: str) -> dict[str, int]:
    crawled = 0
    failed = 0
    async with _task_db_session() as db:
        sources = (
            await db.scalars(
                select(JobSource).where(
                    JobSource.category == category,
                    JobSource.is_enabled.is_(True),
                )
            )
        ).all()
        for source in sources:
            if source.last_polled_at is not None:
                polled_at = (
                    source.last_polled_at
                    if source.last_polled_at.tzinfo is not None
                    else source.last_polled_at.replace(tzinfo=timezone.utc)
                )
                elapsed = (datetime.now(timezone.utc) - polled_at).total_seconds()
                if elapsed < max(0, source.poll_interval_seconds - 15):
                    continue
            try:
                run = await run_source_crawl(db, source)
                crawled += 1
                if run.status == "failed":
                    failed += 1
            except Exception as exc:
                failed += 1
                logger.exception(f"Source {source.name} failed unexpectedly: {exc}")
                db.add(
                    SystemLog(
                        level="ERROR",
                        component="celery_worker",
                        message=f"Unexpected failure polling {source.name}: {exc}",
                        context={"source_id": source.id, "category": category},
                    )
                )
                await db.commit()
    return {"crawled": crawled, "failed": failed}


async def _crawl_single_source_async(
    source_id: str, monitor_id: str | None = None
) -> dict[str, str | int]:
    async with _task_db_session() as db:
        source = await db.get(JobSource, source_id)
        if source is None:
            return {"status": "not_found"}
        run = await run_source_crawl(db, source, monitor_id=monitor_id)
        return {
            "status": run.status,
            "jobs_created": run.jobs_created,
            "jobs_expired": run.jobs_expired,
        }


@celery_app.task(
    name="app.workers.tasks.poll_sources_by_category",
    queue="crawl",
    bind=True,
    max_retries=3,
    default_retry_delay=30,
)
def poll_sources_by_category(self, category: str) -> dict[str, int]:
    try:
        return asyncio.run(_poll_category_async(category))
    except Exception as exc:
        if self.request.retries >= self.max_retries:
            celery_app.send_task(
                "app.workers.tasks.handle_dead_letter",
                args=["poll_sources_by_category", str(exc), {"category": category}],
                queue="dlq",
            )
            raise
        raise self.retry(exc=exc, countdown=2 ** self.request.retries * 15)


@celery_app.task(
    name="app.workers.tasks.crawl_source_task",
    queue="crawl",
    bind=True,
    max_retries=3,
)
def crawl_source_task(
    self, source_id: str, monitor_id: str | None = None
) -> dict[str, str | int]:
    try:
        return asyncio.run(_crawl_single_source_async(source_id, monitor_id=monitor_id))
    except Exception as exc:
        if self.request.retries >= self.max_retries:
            celery_app.send_task(
                "app.workers.tasks.handle_dead_letter",
                args=[
                    "crawl_source_task",
                    str(exc),
                    {"source_id": source_id, "monitor_id": monitor_id},
                ],
                queue="dlq",
            )
            raise
        raise self.retry(exc=exc, countdown=2 ** self.request.retries * 10)


@celery_app.task(name="app.workers.tasks.handle_dead_letter", queue="dlq")
def handle_dead_letter(task_name: str, error: str, payload: dict) -> dict[str, str]:
    logger.error(f"[DLQ] Task {task_name} exhausted retries: {error} | payload={payload}")
    return {"status": "logged_dlq", "task": task_name}
