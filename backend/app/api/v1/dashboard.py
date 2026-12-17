from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.entities import (
    AgentActionLog,
    ApplicationTracking,
    CandidateProfile,
    Job,
    JobMatch,
    JobSource,
    Notification,
    SavedJob,
    User,
)

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("")
async def get_dashboard_overview(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    total_jobs = int(await db.scalar(select(func.count(Job.id)).where(Job.is_active.is_(True))) or 0)
    strong_matches = int(
        await db.scalar(
            select(func.count(JobMatch.id)).where(
                JobMatch.user_id == current_user.id,
                JobMatch.overall_score >= 75.0,
                JobMatch.passed_deterministic_filter.is_(True),
            )
        )
        or 0
    )
    saved_count = int(
        await db.scalar(select(func.count(SavedJob.id)).where(SavedJob.user_id == current_user.id))
        or 0
    )
    applied_count = int(
        await db.scalar(
            select(func.count(ApplicationTracking.id)).where(
                ApplicationTracking.user_id == current_user.id,
                ApplicationTracking.status == "applied",
            )
        )
        or 0
    )
    alerts_sent = int(
        await db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == current_user.id,
                Notification.status == "sent",
            )
        )
        or 0
    )
    active_sources = int(
        await db.scalar(select(func.count(JobSource.id)).where(JobSource.is_enabled.is_(True))) or 0
    )

    top_match_rows = (
        await db.execute(
            select(JobMatch, Job)
            .join(Job, JobMatch.job_id == Job.id)
            .where(
                JobMatch.user_id == current_user.id,
                JobMatch.passed_deterministic_filter.is_(True),
            )
            .order_by(JobMatch.overall_score.desc())
            .limit(8)
        )
    ).all()

    all_scores = (
        await db.scalars(
            select(JobMatch.overall_score).where(
                JobMatch.user_id == current_user.id,
                JobMatch.passed_deterministic_filter.is_(True),
            )
        )
    ).all()

    buckets = [
        {"range": "90-100", "count": sum(1 for s in all_scores if s >= 90)},
        {"range": "75-89", "count": sum(1 for s in all_scores if 75 <= s < 90)},
        {"range": "60-74", "count": sum(1 for s in all_scores if 60 <= s < 75)},
        {"range": "<60", "count": sum(1 for s in all_scores if s < 60)},
    ]

    profile = await db.scalar(
        select(CandidateProfile).where(CandidateProfile.user_id == current_user.id)
    )
    recent_actions = (
        await db.scalars(
            select(AgentActionLog)
            .where(AgentActionLog.user_id == current_user.id)
            .order_by(AgentActionLog.created_at.desc())
            .limit(6)
        )
    ).all()

    return {
        "kpis": {
            "total_jobs": total_jobs,
            "strong_matches": strong_matches,
            "saved_jobs": saved_count,
            "applied_jobs": applied_count,
            "alerts_sent": alerts_sent,
            "active_sources": active_sources,
            "ats_score": (
                profile.ats_report.get("overall_score")
                if profile and isinstance(profile.ats_report, dict)
                else None
            ),
            "has_resume": bool(profile and (profile.resume_file_b64 or profile.resume_text)),
            "resume_filename": profile.resume_filename if profile else None,
        },
        "score_distribution": buckets,
        "recent_agent_actions": [
            {
                "id": a.id,
                "action_type": a.action_type,
                "job_title": a.job_title,
                "company": a.company,
                "status": a.status,
                "summary": a.summary,
                "created_at": a.created_at,
            }
            for a in recent_actions
        ],
        "top_matches": [
            {
                "match_id": m.id,
                "job_id": j.id,
                "title": j.title,
                "company": j.company,
                "location": j.location,
                "overall_score": m.overall_score,
                "recommendation": m.recommendation,
                "primary_source": j.primary_source,
                "apply_url": j.apply_url,
                "discovered_at": j.discovered_at,
            }
            for m, j in top_match_rows
        ],
    }
