from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.engine.pipeline import run_source_crawl
from app.engine.url_security import UnsafeURLError, validate_external_url
from app.models.entities import JobSource, SourceMonitor, User
from app.schemas.api import (
    MonitorCreate,
    MonitorResponse,
    SourceCreate,
    SourceResponse,
    SourceToggle,
)
from app.sources.registry import ADAPTER_REGISTRY

router = APIRouter(prefix="/sources", tags=["sources"])


async def _serialize_source(db: AsyncSession, source: JobSource) -> SourceResponse:
    monitors = (
        await db.scalars(select(SourceMonitor).where(SourceMonitor.source_id == source.id))
    ).all()
    return SourceResponse(
        id=source.id,
        name=source.name,
        adapter_type=source.adapter_type,
        category=source.category,
        poll_interval_seconds=source.poll_interval_seconds,
        is_enabled=source.is_enabled,
        health_status=source.health_status,
        last_polled_at=source.last_polled_at,
        last_error=source.last_error,
        monitors=[
            MonitorResponse(
                id=m.id,
                company_name=m.company_name,
                identifier=m.identifier,
                is_enabled=m.is_enabled,
                last_success_at=m.last_success_at,
            )
            for m in monitors
        ],
    )


@router.get("", response_model=list[SourceResponse])
async def list_sources(
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[SourceResponse]:
    sources = (await db.scalars(select(JobSource).order_by(JobSource.name.asc()))).all()
    return [await _serialize_source(db, s) for s in sources]


@router.post("", response_model=SourceResponse, status_code=status.HTTP_201_CREATED)
async def create_source(
    payload: SourceCreate,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SourceResponse:
    if payload.adapter_type.lower() not in ADAPTER_REGISTRY:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported adapter_type '{payload.adapter_type}'",
        )
    existing = await db.scalar(select(JobSource).where(JobSource.name == payload.name))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Source name already exists")
    src = JobSource(
        name=payload.name,
        adapter_type=payload.adapter_type.lower(),
        category=payload.category,
        poll_interval_seconds=payload.poll_interval_seconds,
    )
    db.add(src)
    await db.commit()
    await db.refresh(src)
    return await _serialize_source(db, src)


@router.get("/{source_id}/status", response_model=SourceResponse)
async def get_source_status(
    source_id: str,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SourceResponse:
    src = await db.get(JobSource, source_id)
    if src is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found")
    return await _serialize_source(db, src)


@router.patch("/{source_id}/status", response_model=SourceResponse)
async def toggle_source_status(
    source_id: str,
    payload: SourceToggle,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SourceResponse:
    src = await db.get(JobSource, source_id)
    if src is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found")
    src.is_enabled = payload.is_enabled
    await db.commit()
    await db.refresh(src)
    return await _serialize_source(db, src)


@router.post("/{source_id}/monitors", response_model=MonitorResponse, status_code=status.HTTP_201_CREATED)
async def add_source_monitor(
    source_id: str,
    payload: MonitorCreate,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MonitorResponse:
    src = await db.get(JobSource, source_id)
    if src is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found")
    if src.adapter_type == "rss" or (
        src.adapter_type == "firecrawl"
        and payload.identifier.strip().startswith(("http://", "https://"))
    ):
        try:
            validate_external_url(payload.identifier)
        except UnsafeURLError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    monitor = SourceMonitor(
        source_id=src.id,
        company_name=payload.company_name.strip(),
        identifier=payload.identifier.strip(),
    )
    db.add(monitor)
    await db.commit()
    await db.refresh(monitor)
    return MonitorResponse(
        id=monitor.id,
        company_name=monitor.company_name,
        identifier=monitor.identifier,
        is_enabled=monitor.is_enabled,
        last_success_at=monitor.last_success_at,
    )


@router.post("/{source_id}/crawl", response_model=dict[str, str | int | None])
async def trigger_crawl_now(
    source_id: str,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str | int | None]:
    src = await db.get(JobSource, source_id)
    if src is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found")
    run = await run_source_crawl(db, src)
    return {
        "crawl_run_id": run.id,
        "status": run.status,
        "jobs_fetched": run.jobs_fetched,
        "jobs_created": run.jobs_created,
        "jobs_deduplicated": run.jobs_deduplicated,
        "duration_ms": run.duration_ms,
        "error_message": run.error_message,
    }
