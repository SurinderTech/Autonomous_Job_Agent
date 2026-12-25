import asyncio
from datetime import datetime, timezone
import time

from loguru import logger
from sqlalchemy import distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.engine.deduplicator import upsert_canonical_job
from app.engine.matcher import evaluate_job_match
from app.models.entities import (
    CandidateProfile,
    CandidateSkill,
    CrawlRun,
    Job,
    JobMatch,
    JobPreference,
    JobSource,
    JobSourceRecord,
    NotificationPreference,
    SourceMonitor,
    SystemLog,
    User,
)
from app.notifications.dispatcher import dispatch_notifications_for_match
from app.sources.base import NormalizedJob
from app.sources.registry import get_source_adapter


async def process_normalized_jobs_for_users(
    db: AsyncSession,
    normalized_jobs: list[NormalizedJob],
    source_id: str | None = None,
    monitor_id: str | None = None,
    target_user_ids: list[str] | None = None,
    skip_llm: bool = False,
    skip_discovery_alerts_if_auto_apply: bool = False,
) -> dict[str, int]:
    """Deduplicate normalized jobs, match against active users, and dispatch alerts."""
    created_jobs: list[Job] = []
    dedup_count = 0

    for norm_job in normalized_jobs:
        job, is_new = await upsert_canonical_job(
            db, norm_job, source_id=source_id, monitor_id=monitor_id
        )
        if is_new:
            created_jobs.append(job)
        else:
            dedup_count += 1

    if not created_jobs:
        return {"created": 0, "deduplicated": dedup_count, "matches": 0, "alerts": 0}

    user_stmt = select(User).where(User.is_active.is_(True))
    if target_user_ids:
        user_stmt = user_stmt.where(User.id.in_(target_user_ids))
    users = (await db.scalars(user_stmt)).all()
    match_count = 0
    alert_count = 0

    for user in users:
        profile = await db.scalar(
            select(CandidateProfile).where(CandidateProfile.user_id == user.id)
        )
        skills = (
            await db.scalars(select(CandidateSkill).where(CandidateSkill.user_id == user.id))
        ).all()
        prefs = await db.scalar(select(JobPreference).where(JobPreference.user_id == user.id))
        notif_pref = await db.scalar(
            select(NotificationPreference).where(NotificationPreference.user_id == user.id)
        )

        created_ids = [j.id for j in created_jobs]
        already_matched = set(
            (
                await db.scalars(
                    select(JobMatch.job_id).where(
                        JobMatch.user_id == user.id,
                        JobMatch.job_id.in_(created_ids),
                    )
                )
            ).all()
        )
        pending_jobs = [job for job in created_jobs if job.id not in already_matched]
        if not pending_jobs:
            continue

        skills_list = list(skills)
        # Fast deterministic pre-scoring across the whole batch, then concurrent LLM refinement for top candidates.
        det_results = [
            await evaluate_job_match(job, profile, skills_list, prefs, allow_llm=False)
            for job in pending_jobs
        ]
        top_llm_indices = (
            set()
            if skip_llm
            else {
                idx
                for idx, _ in sorted(
                    (
                        (idx, res.overall_score)
                        for idx, res in enumerate(det_results)
                        if res.passed_deterministic_filter and res.overall_score >= 45
                    ),
                    key=lambda pair: pair[1],
                    reverse=True,
                )[:10]
            }
        )
        if top_llm_indices:
            sem = asyncio.Semaphore(5)

            async def _refine(idx: int) -> None:
                async with sem:
                    det_results[idx] = await evaluate_job_match(
                        pending_jobs[idx], profile, skills_list, prefs, allow_llm=True
                    )

            await asyncio.gather(*(_refine(idx) for idx in top_llm_indices))

        for job, eval_res in zip(pending_jobs, det_results):
            match_row = JobMatch(
                user_id=user.id,
                job_id=job.id,
                overall_score=eval_res.overall_score,
                semantic_similarity=eval_res.semantic_similarity,
                passed_deterministic_filter=eval_res.passed_deterministic_filter,
                filter_rejection_reason=eval_res.filter_rejection_reason,
                score_breakdown=eval_res.score_breakdown.model_dump(),
                matched_skills=eval_res.matched_skills,
                missing_skills=eval_res.missing_skills,
                explanation=eval_res.explanation,
                recommendation=eval_res.recommendation,
                llm_model_used=eval_res.llm_model_used,
            )
            db.add(match_row)
            await db.flush()
            match_count += 1

            if skip_discovery_alerts_if_auto_apply and prefs and getattr(prefs, "auto_apply_enabled", False):
                continue

            notifs = await dispatch_notifications_for_match(
                db, user, job, match_row, notif_pref
            )
            alert_count += sum(1 for n in notifs if n.status == "sent")

    await db.commit()
    return {
        "created": len(created_jobs),
        "deduplicated": dedup_count,
        "matches": match_count,
        "alerts": alert_count,
    }


async def _mark_expired_monitor_jobs(
    db: AsyncSession,
    monitor_id: str,
    active_external_ids: set[str],
) -> int:
    """
    Mark active JobSourceRecords for a monitor inactive when omitted from a healthy
    full-board ATS snapshot, and mark canonical Jobs inactive when zero active sources remain.
    """
    active_records = (
        await db.scalars(
            select(JobSourceRecord).where(
                JobSourceRecord.monitor_id == monitor_id,
                JobSourceRecord.is_active.is_(True),
            )
        )
    ).all()
    touched_job_ids: set[str] = set()
    for rec in active_records:
        if rec.external_id not in active_external_ids:
            rec.is_active = False
            touched_job_ids.add(rec.job_id)

    if not touched_job_ids:
        return 0

    await db.flush()
    expired_jobs = 0
    for job_id in touched_job_ids:
        remaining_active = await db.scalar(
            select(func.count(JobSourceRecord.id)).where(
                JobSourceRecord.job_id == job_id,
                JobSourceRecord.is_active.is_(True),
            )
        )
        if (remaining_active or 0) == 0:
            job = await db.get(Job, job_id)
            if job is not None and job.is_active:
                job.is_active = False
                expired_jobs += 1
    await db.flush()
    return expired_jobs


async def run_source_crawl(
    db: AsyncSession,
    source: JobSource,
    monitor_id: str | None = None,
    target_user_ids: list[str] | None = None,
    skip_llm: bool = False,
    skip_discovery_alerts_if_auto_apply: bool = False,
) -> CrawlRun:
    """Execute one crawl run for a JobSource across its enabled SourceMonitors (or a single monitor)."""
    start = time.monotonic()
    now = datetime.now(timezone.utc)
    crawl_run = CrawlRun(
        source_id=source.id,
        monitor_id=monitor_id,
        status="running",
        started_at=now,
    )
    db.add(crawl_run)
    await db.flush()

    adapter = get_source_adapter(source.adapter_type)
    monitor_stmt = select(SourceMonitor).where(SourceMonitor.source_id == source.id)
    if monitor_id is not None:
        monitor_stmt = monitor_stmt.where(SourceMonitor.id == monitor_id)
    else:
        monitor_stmt = monitor_stmt.where(SourceMonitor.is_enabled.is_(True))
    targets = (await db.scalars(monitor_stmt)).all()

    total_fetched = 0
    total_created = 0
    total_deduplicated = 0
    total_expired = 0
    errors: list[str] = []

    if not targets and monitor_id is None and source.adapter_type in {"arbeitnow", "remotive", "remoteok"}:
        # Global public job feeds can be polled without a per-company monitor
        try:
            items = await adapter.fetch_jobs("")
            total_fetched += len(items)
            stats = await process_normalized_jobs_for_users(
                db,
                items,
                source_id=source.id,
                target_user_ids=target_user_ids,
                skip_llm=skip_llm,
                skip_discovery_alerts_if_auto_apply=skip_discovery_alerts_if_auto_apply,
            )
            total_created += stats["created"]
            total_deduplicated += stats["deduplicated"]
        except Exception as exc:
            logger.error(f"[{source.name}] Global feed crawl failed: {exc}")
            errors.append(str(exc))

    for monitor in targets:
        try:
            items = await adapter.fetch_jobs(
                monitor.identifier,
                company_name=monitor.company_name,
                **(monitor.metadata_json or {}),
            )
            total_fetched += len(items)
            stats = await process_normalized_jobs_for_users(
                db,
                items,
                source_id=source.id,
                monitor_id=monitor.id,
                target_user_ids=target_user_ids,
                skip_llm=skip_llm,
                skip_discovery_alerts_if_auto_apply=skip_discovery_alerts_if_auto_apply,
            )
            total_created += stats["created"]
            total_deduplicated += stats["deduplicated"]

            if getattr(adapter, "supports_company_boards", True):
                total_expired += await _mark_expired_monitor_jobs(
                    db, monitor.id, {item.external_id for item in items}
                )

            monitor.last_success_at = datetime.now(timezone.utc)
            monitor.last_error = None
            monitor.last_jobs_count = len(items)
            monitor.total_jobs_collected = int(
                (
                    await db.scalar(
                        select(func.count(distinct(JobSourceRecord.job_id))).where(
                            JobSourceRecord.monitor_id == monitor.id,
                            JobSourceRecord.is_active.is_(True),
                        )
                    )
                )
                or 0
            )
        except Exception as exc:
            logger.error(f"[{source.name}] Monitor {monitor.identifier} failed: {exc}")
            monitor.last_error = str(exc)[:1000]
            errors.append(f"{monitor.identifier}: {exc}")

    elapsed_ms = int((time.monotonic() - start) * 1000)
    crawl_run.jobs_fetched = total_fetched
    crawl_run.jobs_created = total_created
    crawl_run.jobs_deduplicated = total_deduplicated
    crawl_run.jobs_expired = total_expired
    crawl_run.duration_ms = elapsed_ms
    crawl_run.finished_at = datetime.now(timezone.utc)

    source.last_polled_at = crawl_run.finished_at
    if errors and total_fetched == 0:
        crawl_run.status = "failed"
        crawl_run.error_message = "; ".join(errors)[:2000]
        source.health_status = "failing"
        source.last_error = crawl_run.error_message
        db.add(
            SystemLog(
                level="ERROR",
                component="crawler",
                message=f"Crawl failed for source {source.name}",
                context={"source_id": source.id, "errors": errors},
            )
        )
    elif errors:
        crawl_run.status = "completed"
        crawl_run.error_message = "; ".join(errors)[:2000]
        source.health_status = "degraded"
        source.last_error = crawl_run.error_message
    else:
        crawl_run.status = "completed"
        source.health_status = "healthy"
        source.last_error = None

    await db.commit()
    await db.refresh(crawl_run)
    return crawl_run
