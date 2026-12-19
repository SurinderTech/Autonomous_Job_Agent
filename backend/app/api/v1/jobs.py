from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.entities import (
    AgentActionLog,
    ApplicationTracking,
    Job,
    JobMatch,
    JobSourceRecord,
    SavedJob,
    User,
)
from app.schemas.api import (
    ApplicationRecordResponse,
    JobDetail,
    JobStatusUpdate,
    JobSummary,
    SaveJobRequest,
)

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("", response_model=list[JobSummary])
async def list_jobs(
    q: str | None = Query(default=None),
    source: str | None = Query(default=None),
    workplace_type: str | None = Query(default=None),
    min_score: float | None = Query(default=None, ge=0, le=100),
    saved_only: bool = Query(default=False),
    app_status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[JobSummary]:
    stmt = select(Job).where(Job.is_active.is_(True))
    if q:
        like_q = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Job.title.ilike(like_q),
                Job.company.ilike(like_q),
                Job.location.ilike(like_q),
            )
        )
    if source:
        stmt = stmt.where(Job.primary_source == source)
    if workplace_type:
        stmt = stmt.where(Job.workplace_type == workplace_type)

    jobs = (await db.scalars(stmt.order_by(Job.discovered_at.desc()).limit(limit).offset(offset))).all()
    if not jobs:
        return []

    job_ids = [j.id for j in jobs]
    matches = {
        m.job_id: m
        for m in (
            await db.scalars(
                select(JobMatch).where(
                    JobMatch.user_id == current_user.id, JobMatch.job_id.in_(job_ids)
                )
            )
        ).all()
    }
    saved_ids = {
        s.job_id
        for s in (
            await db.scalars(
                select(SavedJob).where(
                    SavedJob.user_id == current_user.id, SavedJob.job_id.in_(job_ids)
                )
            )
        ).all()
    }
    tracking = {
        t.job_id: t.status
        for t in (
            await db.scalars(
                select(ApplicationTracking).where(
                    ApplicationTracking.user_id == current_user.id,
                    ApplicationTracking.job_id.in_(job_ids),
                )
            )
        ).all()
    }

    results: list[JobSummary] = []
    for job in jobs:
        match = matches.get(job.id)
        if min_score is not None and (match is None or match.overall_score < min_score):
            continue
        is_saved = job.id in saved_ids
        if saved_only and not is_saved:
            continue
        current_status = tracking.get(job.id, "new")
        if app_status and current_status != app_status:
            continue
        results.append(
            JobSummary(
                id=job.id,
                title=job.title,
                company=job.company,
                location=job.location,
                department=job.department,
                employment_type=job.employment_type,
                workplace_type=job.workplace_type,
                experience_level=job.experience_level,
                required_skills=job.required_skills,
                salary_min=job.salary_min,
                salary_max=job.salary_max,
                currency=job.currency,
                primary_source=job.primary_source,
                apply_url=job.apply_url,
                published_at=job.published_at,
                discovered_at=job.discovered_at,
                is_active=job.is_active,
                match_score=match.overall_score if match else None,
                recommendation=match.recommendation if match else None,
                explanation=match.explanation if match else [],
                is_saved=is_saved,
                application_status=current_status,
            )
        )
    return results


@router.get("/applications", response_model=list[ApplicationRecordResponse])
async def list_tracked_applications(
    status_filter: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ApplicationRecordResponse]:
    """Return tracked applications joined with job metadata and Brevo/Playwright delivery receipts."""
    stmt = (
        select(ApplicationTracking, Job)
        .join(Job, ApplicationTracking.job_id == Job.id)
        .where(ApplicationTracking.user_id == current_user.id)
    )
    if status_filter == "applied_only":
        stmt = stmt.where(
            ApplicationTracking.status.in_(["applied", "interviewing", "rejected"])
        )
    elif status_filter:
        stmt = stmt.where(ApplicationTracking.status == status_filter)

    rows = (
        await db.execute(
            stmt.order_by(
                ApplicationTracking.applied_at.desc().nulls_last(),
                ApplicationTracking.updated_at.desc(),
            )
        )
    ).all()
    if not rows:
        return []

    job_ids = [j.id for _, j in rows]
    matches = {
        m.job_id: m.overall_score
        for m in (
            await db.scalars(
                select(JobMatch).where(
                    JobMatch.user_id == current_user.id, JobMatch.job_id.in_(job_ids)
                )
            )
        ).all()
    }
    action_logs = (
        await db.scalars(
            select(AgentActionLog)
            .where(
                AgentActionLog.user_id == current_user.id,
                AgentActionLog.action_type.in_(["email_apply", "auto_apply"]),
            )
            .order_by(AgentActionLog.created_at.desc())
            .limit(100)
        )
    ).all()

    logs_by_job_id: dict[str, AgentActionLog] = {}
    logs_by_url: dict[str, AgentActionLog] = {}
    for log in action_logs:
        p_job = (log.payload or {}).get("job_id") if isinstance(log.payload, dict) else None
        if isinstance(p_job, str) and p_job not in logs_by_job_id:
            logs_by_job_id[p_job] = log
        if log.target_url and log.target_url not in logs_by_url:
            logs_by_url[log.target_url] = log

    out: list[ApplicationRecordResponse] = []
    for track, job in rows:
        matched_log = logs_by_job_id.get(job.id) or logs_by_url.get(job.apply_url)
        provider_msg_id: str | None = None
        bcc_copy = False
        if matched_log is not None:
            payload = matched_log.payload if isinstance(matched_log.payload, dict) else {}
            raw_mid = payload.get("provider_message_id")
            if isinstance(raw_mid, str) and raw_mid:
                provider_msg_id = raw_mid
            elif isinstance(matched_log.steps, list):
                for st in matched_log.steps:
                    if isinstance(st, dict) and st.get("action") == "send_brevo" and st.get("status") == "done":
                        detail = str(st.get("detail") or "")
                        if detail:
                            provider_msg_id = detail
            bcc_copy = bool(payload.get("bcc_copy") or payload.get("receipt_sent"))

        out.append(
            ApplicationRecordResponse(
                job_id=job.id,
                title=job.title,
                company=job.company,
                location=job.location,
                primary_source=job.primary_source,
                apply_url=job.apply_url,
                status=track.status,
                notes=track.notes,
                applied_at=track.applied_at,
                updated_at=track.updated_at,
                match_score=matches.get(job.id),
                method=matched_log.action_type if matched_log else None,
                recipient_email=matched_log.recipient_email if matched_log else None,
                provider_message_id=provider_msg_id,
                bcc_copy=bcc_copy,
                has_screenshot=bool(matched_log and matched_log.screenshot_b64),
                delivery_summary=matched_log.summary if matched_log else None,
            )
        )
    return out


@router.get("/{job_id}", response_model=JobDetail)
async def get_job_detail(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> JobDetail:
    job = await db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    match = await db.scalar(
        select(JobMatch).where(JobMatch.user_id == current_user.id, JobMatch.job_id == job_id)
    )
    saved = await db.scalar(
        select(SavedJob).where(SavedJob.user_id == current_user.id, SavedJob.job_id == job_id)
    )
    track = await db.scalar(
        select(ApplicationTracking).where(
            ApplicationTracking.user_id == current_user.id,
            ApplicationTracking.job_id == job_id,
        )
    )
    records = (
        await db.scalars(select(JobSourceRecord).where(JobSourceRecord.job_id == job_id))
    ).all()

    return JobDetail(
        id=job.id,
        title=job.title,
        company=job.company,
        location=job.location,
        department=job.department,
        employment_type=job.employment_type,
        workplace_type=job.workplace_type,
        experience_level=job.experience_level,
        required_skills=job.required_skills,
        salary_min=job.salary_min,
        salary_max=job.salary_max,
        currency=job.currency,
        primary_source=job.primary_source,
        apply_url=job.apply_url,
        published_at=job.published_at,
        discovered_at=job.discovered_at,
        is_active=job.is_active,
        match_score=match.overall_score if match else None,
        recommendation=match.recommendation if match else None,
        explanation=match.explanation if match else [],
        is_saved=saved is not None,
        application_status=track.status if track else "new",
        description=job.description,
        experience_min=job.experience_min,
        experience_max=job.experience_max,
        score_breakdown=match.score_breakdown if match else {},
        matched_skills=match.matched_skills if match else [],
        missing_skills=match.missing_skills if match else [],
        sources_found=list(dict.fromkeys(r.source_name for r in records)) or [job.primary_source],
    )


@router.post("/{job_id}/save", status_code=status.HTTP_200_OK)
async def save_job(
    job_id: str,
    payload: SaveJobRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str | bool]:
    job = await db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    existing = await db.scalar(
        select(SavedJob).where(SavedJob.user_id == current_user.id, SavedJob.job_id == job_id)
    )
    if existing is None:
        db.add(
            SavedJob(
                user_id=current_user.id,
                job_id=job_id,
                notes=payload.notes if payload else "",
            )
        )
        await db.commit()
    return {"saved": True, "job_id": job_id}


@router.delete("/{job_id}/save", status_code=status.HTTP_200_OK)
async def unsave_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str | bool]:
    existing = await db.scalar(
        select(SavedJob).where(SavedJob.user_id == current_user.id, SavedJob.job_id == job_id)
    )
    if existing is not None:
        await db.delete(existing)
        await db.commit()
    return {"saved": False, "job_id": job_id}


@router.put("/{job_id}/status", status_code=status.HTTP_200_OK)
async def update_job_status(
    job_id: str,
    payload: JobStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    job = await db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    track = await db.scalar(
        select(ApplicationTracking).where(
            ApplicationTracking.user_id == current_user.id,
            ApplicationTracking.job_id == job_id,
        )
    )
    if track is None:
        track = ApplicationTracking(
            user_id=current_user.id,
            job_id=job_id,
            status=payload.status,
            notes=payload.notes,
            applied_at=datetime.now(timezone.utc) if payload.status == "applied" else None,
        )
        db.add(track)
    else:
        track.status = payload.status
        track.notes = payload.notes
        if payload.status == "applied" and track.applied_at is None:
            track.applied_at = datetime.now(timezone.utc)
    await db.commit()
    return {"job_id": job_id, "status": track.status}
