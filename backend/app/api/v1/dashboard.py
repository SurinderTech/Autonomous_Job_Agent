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
    JobPreference,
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
    prefs = await db.scalar(
        select(JobPreference).where(JobPreference.user_id == current_user.id)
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
        "preferences": {
            "target_roles": prefs.target_roles if prefs else [],
            "excluded_roles": prefs.excluded_roles if prefs else [],
            "preferred_locations": (
                prefs.preferred_locations
                if prefs and prefs.preferred_locations
                else ([profile.location] if profile and profile.location else ["Mohali, Punjab"])
            ),
            "workplace_types": prefs.workplace_types if prefs else ["remote", "hybrid", "onsite"],
            "employment_types": prefs.employment_types if prefs else ["full-time", "internship"],
            "max_experience_years": prefs.max_experience_years if prefs else None,
            "max_distance_km": (
                prefs.max_distance_km
                if prefs and getattr(prefs, "max_distance_km", None) is not None
                else 100
            ),
            "preferred_country": getattr(prefs, "preferred_country", "IN") if prefs else "IN",
            "preferred_state": getattr(prefs, "preferred_state", None) if prefs else None,
            "remote_scope": getattr(prefs, "remote_scope", "worldwide") if prefs else "worldwide",
            "auto_apply_min_score": float(getattr(prefs, "auto_apply_min_score", 70.0) or 70.0) if prefs else 70.0,
            "auto_apply_enabled": bool(getattr(prefs, "auto_apply_enabled", True)) if prefs else True,
            "has_salary_only": bool(getattr(prefs, "has_salary_only", False)) if prefs else False,
            "recent_days": getattr(prefs, "recent_days", None) if prefs else None,
        },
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
