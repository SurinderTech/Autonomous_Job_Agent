import hmac

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import case, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.engine.pipeline import run_source_crawl
from app.engine.url_security import UnsafeURLError, validate_external_url
from app.models.entities import CrawlRun, Job, JobSource, JobSourceRecord, SourceMonitor, SystemLog, User
from app.schemas.api import (
    CrawlRunSummary,
    FailedSyncLogItem,
    MonitorCreate,
    MonitorResponse,
    MonitorUpdate,
    MonitorValidateRequest,
    MonitorValidateResponse,
    PlatformJobCount,
    SourceCreate,
    SourceResponse,
    SourcesOverviewResponse,
    SourceToggle,
)
from app.sources.registry import ADAPTER_REGISTRY, get_source_adapter
from app.sources.seed import seed_default_sources

router = APIRouter(prefix="/sources", tags=["sources"])

GLOBAL_ZERO_KEY_ADAPTERS = {"arbeitnow", "remotive", "remoteok"}


def _adapter_meta(adapter_type: str) -> dict[str, object]:
    cls = ADAPTER_REGISTRY.get(adapter_type.lower())
    if cls is None:
        return {
            "requires_api_key": False,
            "optional_api_key": None,
            "supports_company_boards": True,
            "docs_url": None,
            "rate_limit_note": None,
        }
    return {
        "requires_api_key": bool(getattr(cls, "requires_api_key", False)),
        "optional_api_key": getattr(cls, "optional_api_key", None),
        "supports_company_boards": bool(getattr(cls, "supports_company_boards", True)),
        "docs_url": getattr(cls, "docs_url", None),
        "rate_limit_note": getattr(cls, "rate_limit_note", None),
    }


def _serialize_monitor(m: SourceMonitor, adapter_type: str) -> MonitorResponse:
    return MonitorResponse(
        id=m.id,
        source_id=m.source_id,
        adapter_type=adapter_type,
        company_name=m.company_name,
        identifier=m.identifier,
        careers_url=m.careers_url,
        is_enabled=m.is_enabled,
        last_success_at=m.last_success_at,
        last_error=m.last_error,
        last_jobs_count=m.last_jobs_count,
        total_jobs_collected=m.total_jobs_collected,
    )


async def _serialize_source(db: AsyncSession, source: JobSource) -> SourceResponse:
    monitors = (
        await db.scalars(
            select(SourceMonitor)
            .where(SourceMonitor.source_id == source.id)
            .order_by(SourceMonitor.company_name.asc())
        )
    ).all()
    jobs_count = int(
        (
            await db.scalar(
                select(func.count(Job.id)).where(Job.primary_source == source.adapter_type)
            )
        )
        or 0
    )
    meta = _adapter_meta(source.adapter_type)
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
        requires_api_key=bool(meta["requires_api_key"]),
        optional_api_key=meta["optional_api_key"],  # type: ignore[arg-type]
        supports_company_boards=bool(meta["supports_company_boards"]),
        docs_url=meta["docs_url"],  # type: ignore[arg-type]
        rate_limit_note=meta["rate_limit_note"],  # type: ignore[arg-type]
        total_jobs_collected=jobs_count,
        monitors=[_serialize_monitor(m, source.adapter_type) for m in monitors],
    )


@router.get("/overview", response_model=SourcesOverviewResponse)
async def get_sources_overview(
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SourcesOverviewResponse:
    await seed_default_sources(db)
    sources = (await db.scalars(select(JobSource).order_by(JobSource.name.asc()))).all()
    source_by_id = {s.id: s for s in sources}

    monitors = (await db.scalars(select(SourceMonitor))).all()
    monitors_by_source: dict[str, int] = {}
    for m in monitors:
        monitors_by_source[m.source_id] = monitors_by_source.get(m.source_id, 0) + 1

    # Aggregate jobs per primary_source cleanly in one query
    job_stats_rows = (
        await db.execute(
            select(
                Job.primary_source,
                func.count(Job.id).label("total"),
                func.sum(case((Job.is_active.is_(True), 1), else_=0)).label("active"),
            ).group_by(Job.primary_source)
        )
    ).all()
    job_counts: dict[str, tuple[int, int]] = {
        row.primary_source: (int(row.total or 0), int(row.active or 0)) for row in job_stats_rows
    }

    total_jobs = sum(v[0] for v in job_counts.values())
    active_jobs = sum(v[1] for v in job_counts.values())
    expired_jobs = max(0, total_jobs - active_jobs)

    platforms: list[PlatformJobCount] = []
    zero_key_sources = 0
    enabled_sources = 0
    last_sync_candidates = [s.last_polled_at for s in sources if s.last_polled_at is not None]

    for src in sources:
        meta = _adapter_meta(src.adapter_type)
        req_key = bool(meta["requires_api_key"])
        if not req_key:
            zero_key_sources += 1
        if src.is_enabled:
            enabled_sources += 1
        tot, act = job_counts.get(src.adapter_type, (0, 0))
        platforms.append(
            PlatformJobCount(
                adapter_type=src.adapter_type,
                name=src.name,
                category=src.category,
                health_status=src.health_status,
                is_enabled=src.is_enabled,
                requires_api_key=req_key,
                companies_tracked=monitors_by_source.get(src.id, 0),
                jobs_collected=tot,
                active_jobs=act,
                last_polled_at=src.last_polled_at,
            )
        )

    runs = (
        await db.scalars(select(CrawlRun).order_by(CrawlRun.started_at.desc()).limit(20))
    ).all()
    recent_runs: list[CrawlRunSummary] = []
    for run in runs:
        src = source_by_id.get(run.source_id)
        recent_runs.append(
            CrawlRunSummary(
                id=run.id,
                source_id=run.source_id,
                source_name=src.name if src else "Unknown",
                adapter_type=src.adapter_type if src else "unknown",
                monitor_id=run.monitor_id,
                status=run.status,
                jobs_fetched=run.jobs_fetched,
                jobs_created=run.jobs_created,
                jobs_deduplicated=run.jobs_deduplicated,
                jobs_expired=run.jobs_expired,
                duration_ms=run.duration_ms,
                error_message=run.error_message,
                started_at=run.started_at,
                finished_at=run.finished_at,
            )
        )

    logs = (
        await db.scalars(
            select(SystemLog)
            .where(SystemLog.level == "ERROR")
            .order_by(SystemLog.created_at.desc())
            .limit(20)
        )
    ).all()
    failed_logs = [
        FailedSyncLogItem(
            id=log.id,
            level=log.level,
            component=log.component,
            message=log.message,
            context=log.context,
            created_at=log.created_at,
        )
        for log in logs
    ]

    return SourcesOverviewResponse(
        connected_sources=len(sources),
        enabled_sources=enabled_sources,
        zero_key_sources=zero_key_sources,
        total_companies_tracked=len(monitors),
        active_companies_tracked=sum(1 for m in monitors if m.is_enabled),
        total_jobs_collected=total_jobs,
        active_jobs=active_jobs,
        expired_jobs=expired_jobs,
        last_sync_at=max(last_sync_candidates) if last_sync_candidates else None,
        jobs_by_platform=platforms,
        recent_crawl_runs=recent_runs,
        failed_logs=failed_logs,
    )


async def _run_enabled_sources_sync(db: AsyncSession) -> dict[str, int]:
    """Run incremental synchronization across all enabled sources with monitors or global free feeds."""
    await seed_default_sources(db)
    sources = (
        await db.scalars(select(JobSource).where(JobSource.is_enabled.is_(True)))
    ).all()
    sources_synced = 0
    jobs_fetched = 0
    jobs_created = 0
    jobs_expired = 0
    errors = 0

    for src in sources:
        has_monitor = (
            await db.scalar(
                select(SourceMonitor.id)
                .where(SourceMonitor.source_id == src.id, SourceMonitor.is_enabled.is_(True))
                .limit(1)
            )
            is not None
        )
        if not has_monitor and src.adapter_type not in GLOBAL_ZERO_KEY_ADAPTERS:
            continue
        run = await run_source_crawl(db, src)
        sources_synced += 1
        jobs_fetched += run.jobs_fetched
        jobs_created += run.jobs_created
        jobs_expired += run.jobs_expired
        if run.status == "failed":
            errors += 1

    return {
        "sources_synced": sources_synced,
        "jobs_fetched": jobs_fetched,
        "jobs_created": jobs_created,
        "jobs_expired": jobs_expired,
        "errors": errors,
    }


@router.post("/sync-all", response_model=dict[str, int])
async def sync_all_sources(
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, int]:
    """Run incremental synchronization across all enabled sources with monitors or global free feeds."""
    return await _run_enabled_sources_sync(db)


@router.post("/scheduled-sync", response_model=dict[str, int])
async def scheduled_sync_sources(
    authorization: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> dict[str, int]:
    """Scheduled Vercel / cron webhook protected by CRON_SECRET."""
    cron_secret = get_settings().CRON_SECRET.strip()
    if not cron_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="CRON_SECRET is not configured",
        )
    expected = f"Bearer {cron_secret}"
    if not authorization or not hmac.compare_digest(authorization, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid scheduled sync credentials",
        )
    sync_stats = await _run_enabled_sources_sync(db)

    # When users have Auto-Apply ON + resume uploaded, automatically submit matching roles and send Gmail/WhatsApp reports
    settings = get_settings()
    if settings.BREVO_API_KEY or settings.BROWSERLESS_API_KEY:
        from app.engine.orchestrator import run_orchestrated_auto_applier
        from app.models.entities import CandidateProfile, JobPreference

        prefs_list = (
            await db.scalars(
                select(JobPreference).where(JobPreference.auto_apply_enabled.is_(True))
            )
        ).all()
        auto_emails = 0
        auto_forms = 0
        for pref in prefs_list[:5]:
            user = await db.get(User, pref.user_id)
            profile = await db.scalar(
                select(CandidateProfile).where(CandidateProfile.user_id == pref.user_id)
            )
            if not user or not user.is_active or not profile or not (profile.resume_file_b64 or profile.resume_text):
                continue
            try:
                res = await run_orchestrated_auto_applier(
                    db,
                    user,
                    min_match_score=float(getattr(pref, "auto_apply_min_score", 70.0) or 70.0),
                    max_applications=2,
                    run_discovery=False,
                    enable_email_apply=True,
                    enable_form_apply=True,
                    dry_run=False,
                    submit_forms=True,
                    restrict_to_resume_roles=True,
                )
                auto_emails += int(res.get("emails_sent") or 0)
                auto_forms += int(res.get("forms_submitted") or 0)
            except Exception:
                continue
        sync_stats["auto_emails_sent"] = auto_emails
        sync_stats["auto_forms_submitted"] = auto_forms

    return sync_stats


@router.post("/monitors/validate", response_model=MonitorValidateResponse)
async def validate_company_monitor(
    payload: MonitorValidateRequest,
    _: User = Depends(get_current_user),
) -> MonitorValidateResponse:
    """Validate a public ATS board identifier live before saving it to the registry."""
    adapter_type = payload.adapter_type.strip().lower()
    identifier = payload.identifier.strip()
    if adapter_type not in ADAPTER_REGISTRY:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported ATS adapter '{payload.adapter_type}'",
        )
    if payload.careers_url:
        try:
            validate_external_url(payload.careers_url.strip())
        except UnsafeURLError as exc:
            return MonitorValidateResponse(
                valid=False,
                adapter_type=adapter_type,
                identifier=identifier,
                error=f"Invalid careers URL: {exc}",
            )
    if adapter_type == "rss" or (
        adapter_type == "firecrawl" and identifier.startswith(("http://", "https://"))
    ):
        try:
            validate_external_url(identifier)
        except UnsafeURLError as exc:
            return MonitorValidateResponse(
                valid=False,
                adapter_type=adapter_type,
                identifier=identifier,
                error=str(exc),
            )

    adapter = get_source_adapter(adapter_type)
    try:
        items = await adapter.fetch_jobs(
            identifier,
            company_name=payload.company_name.strip() or identifier,
        )
        return MonitorValidateResponse(
            valid=True,
            adapter_type=adapter_type,
            identifier=identifier,
            jobs_found=len(items),
            sample_titles=[j.title for j in items[:5]],
        )
    except Exception as exc:
        return MonitorValidateResponse(
            valid=False,
            adapter_type=adapter_type,
            identifier=identifier,
            error=str(exc)[:400],
        )


@router.patch("/monitors/{monitor_id}", response_model=MonitorResponse)
async def update_company_monitor(
    monitor_id: str,
    payload: MonitorUpdate,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MonitorResponse:
    monitor = await db.get(SourceMonitor, monitor_id)
    if monitor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company monitor not found")
    source = await db.get(JobSource, monitor.source_id)
    adapter_type = source.adapter_type if source else "unknown"

    if payload.company_name is not None:
        monitor.company_name = payload.company_name.strip()
    if payload.identifier is not None:
        clean_id = payload.identifier.strip()
        if adapter_type == "rss" or (
            adapter_type == "firecrawl" and clean_id.startswith(("http://", "https://"))
        ):
            try:
                validate_external_url(clean_id)
            except UnsafeURLError as exc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        monitor.identifier = clean_id
    if payload.careers_url is not None:
        clean_url = payload.careers_url.strip()
        if clean_url:
            try:
                validate_external_url(clean_url)
            except UnsafeURLError as exc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
            monitor.careers_url = clean_url
        else:
            monitor.careers_url = None
    if payload.is_enabled is not None:
        monitor.is_enabled = payload.is_enabled

    await db.commit()
    await db.refresh(monitor)
    return _serialize_monitor(monitor, adapter_type)


@router.delete("/monitors/{monitor_id}", response_model=dict[str, str | bool])
async def delete_company_monitor(
    monitor_id: str,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str | bool]:
    monitor = await db.get(SourceMonitor, monitor_id)
    if monitor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company monitor not found")
    await db.execute(
        update(JobSourceRecord)
        .where(JobSourceRecord.monitor_id == monitor_id)
        .values(monitor_id=None)
    )
    await db.execute(
        update(CrawlRun)
        .where(CrawlRun.monitor_id == monitor_id)
        .values(monitor_id=None)
    )
    await db.delete(monitor)
    await db.commit()
    return {"deleted": True, "id": monitor_id}


@router.post("/monitors/{monitor_id}/sync", response_model=dict[str, str | int | None])
async def sync_single_monitor(
    monitor_id: str,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str | int | None]:
    monitor = await db.get(SourceMonitor, monitor_id)
    if monitor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company monitor not found")
    source = await db.get(JobSource, monitor.source_id)
    if source is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parent source not found")
    run = await run_source_crawl(db, source, monitor_id=monitor.id)
    return {
        "crawl_run_id": run.id,
        "monitor_id": monitor.id,
        "status": run.status,
        "jobs_fetched": run.jobs_fetched,
        "jobs_created": run.jobs_created,
        "jobs_deduplicated": run.jobs_deduplicated,
        "jobs_expired": run.jobs_expired,
        "duration_ms": run.duration_ms,
        "error_message": run.error_message,
    }


@router.get("", response_model=list[SourceResponse])
async def list_sources(
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[SourceResponse]:
    await seed_default_sources(db)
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

    clean_identifier = payload.identifier.strip()
    if src.adapter_type == "rss" or (
        src.adapter_type == "firecrawl" and clean_identifier.startswith(("http://", "https://"))
    ):
        try:
            validate_external_url(clean_identifier)
        except UnsafeURLError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    clean_careers_url: str | None = None
    if payload.careers_url and payload.careers_url.strip():
        clean_careers_url = payload.careers_url.strip()
        try:
            validate_external_url(clean_careers_url)
        except UnsafeURLError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    duplicate = await db.scalar(
        select(SourceMonitor).where(
            SourceMonitor.source_id == src.id,
            SourceMonitor.identifier == clean_identifier,
        )
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Company board '{clean_identifier}' is already registered under {src.name}",
        )

    monitor = SourceMonitor(
        source_id=src.id,
        company_name=payload.company_name.strip(),
        identifier=clean_identifier,
        careers_url=clean_careers_url,
        is_enabled=payload.is_enabled,
    )
    db.add(monitor)
    await db.commit()
    await db.refresh(monitor)
    return _serialize_monitor(monitor, src.adapter_type)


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
        "jobs_expired": run.jobs_expired,
        "duration_ms": run.duration_ms,
        "error_message": run.error_message,
    }
