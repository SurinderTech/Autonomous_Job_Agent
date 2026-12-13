from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.engine.matcher import evaluate_job_match
from app.models.entities import (
    CandidateProfile,
    CandidateSkill,
    Job,
    JobMatch,
    JobPreference,
    User,
)
from app.schemas.api import MatchResponse

router = APIRouter(prefix="/matches", tags=["matches"])


def _to_match_response(match: JobMatch, job: Job) -> MatchResponse:
    return MatchResponse(
        id=match.id,
        job_id=job.id,
        job_title=job.title,
        company=job.company,
        location=job.location,
        apply_url=job.apply_url,
        overall_score=match.overall_score,
        semantic_similarity=match.semantic_similarity,
        passed_deterministic_filter=match.passed_deterministic_filter,
        filter_rejection_reason=match.filter_rejection_reason,
        score_breakdown=match.score_breakdown,
        matched_skills=match.matched_skills,
        missing_skills=match.missing_skills,
        explanation=match.explanation,
        recommendation=match.recommendation,
        llm_model_used=match.llm_model_used,
        evaluated_at=match.evaluated_at,
    )


@router.get("", response_model=list[MatchResponse])
async def list_matches(
    min_score: float = Query(default=0.0, ge=0.0, le=100.0),
    passed_only: bool = Query(default=True),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[MatchResponse]:
    stmt = (
        select(JobMatch, Job)
        .join(Job, JobMatch.job_id == Job.id)
        .where(JobMatch.user_id == current_user.id, JobMatch.overall_score >= min_score)
    )
    if passed_only:
        stmt = stmt.where(JobMatch.passed_deterministic_filter.is_(True))
    rows = (await db.execute(stmt.order_by(JobMatch.overall_score.desc()).limit(limit))).all()
    return [_to_match_response(match, job) for match, job in rows]


@router.post("/recompute", response_model=dict[str, int])
async def recompute_matches(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, int]:
    profile = await db.scalar(
        select(CandidateProfile).where(CandidateProfile.user_id == current_user.id)
    )
    skills = list(
        (await db.scalars(select(CandidateSkill).where(CandidateSkill.user_id == current_user.id))).all()
    )
    prefs = await db.scalar(select(JobPreference).where(JobPreference.user_id == current_user.id))
    jobs = (await db.scalars(select(Job).where(Job.is_active.is_(True)).limit(200))).all()

    updated = 0
    for job in jobs:
        eval_res = await evaluate_job_match(job, profile, skills, prefs, allow_llm=False)
        existing = await db.scalar(
            select(JobMatch).where(JobMatch.user_id == current_user.id, JobMatch.job_id == job.id)
        )
        if existing is None:
            db.add(
                JobMatch(
                    user_id=current_user.id,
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
            )
        else:
            existing.overall_score = eval_res.overall_score
            existing.semantic_similarity = eval_res.semantic_similarity
            existing.passed_deterministic_filter = eval_res.passed_deterministic_filter
            existing.filter_rejection_reason = eval_res.filter_rejection_reason
            existing.score_breakdown = eval_res.score_breakdown.model_dump()
            existing.matched_skills = eval_res.matched_skills
            existing.missing_skills = eval_res.missing_skills
            existing.explanation = eval_res.explanation
            existing.recommendation = eval_res.recommendation
        updated += 1

    await db.commit()
    return {"evaluated": updated}


@router.get("/{match_id}", response_model=MatchResponse)
async def get_match(
    match_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MatchResponse:
    match = await db.scalar(
        select(JobMatch).where(JobMatch.id == match_id, JobMatch.user_id == current_user.id)
    )
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")
    job = await db.get(Job, match.job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return _to_match_response(match, job)
