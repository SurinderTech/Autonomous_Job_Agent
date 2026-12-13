from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.entities import CandidateProfile, CandidateSkill, User
from app.schemas.api import ProfileResponse, ProfileUpdate, SkillResponse

router = APIRouter(prefix="/profile", tags=["profile"])


async def _get_or_create_profile(db: AsyncSession, user_id: str) -> CandidateProfile:
    profile = await db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user_id))
    if profile is None:
        profile = CandidateProfile(user_id=user_id)
        db.add(profile)
        await db.commit()
        await db.refresh(profile)
    return profile


async def _build_profile_response(
    db: AsyncSession, profile: CandidateProfile
) -> ProfileResponse:
    skills = (
        await db.scalars(select(CandidateSkill).where(CandidateSkill.user_id == profile.user_id))
    ).all()
    return ProfileResponse(
        id=profile.id,
        user_id=profile.user_id,
        headline=profile.headline,
        summary=profile.summary,
        experience_years=profile.experience_years,
        experience_level=profile.experience_level,
        education=profile.education,
        experience_history=profile.experience_history,
        portfolio_url=profile.portfolio_url,
        github_url=profile.github_url,
        linkedin_url=profile.linkedin_url,
        resume_filename=profile.resume_filename,
        resume_text=profile.resume_text,
        skills=[
            SkillResponse(
                id=s.id,
                name=s.name,
                category=s.category,
                proficiency=s.proficiency,
                years_used=s.years_used,
            )
            for s in skills
        ],
    )


@router.get("", response_model=ProfileResponse)
async def get_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProfileResponse:
    profile = await _get_or_create_profile(db, current_user.id)
    return await _build_profile_response(db, profile)


@router.put("", response_model=ProfileResponse)
async def update_profile(
    payload: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProfileResponse:
    profile = await _get_or_create_profile(db, current_user.id)
    for field, value in payload.model_dump().items():
        setattr(profile, field, value)
    await db.commit()
    await db.refresh(profile)
    return await _build_profile_response(db, profile)


@router.post("/resume", response_model=ProfileResponse)
async def upload_resume(
    resume_text: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProfileResponse:
    profile = await _get_or_create_profile(db, current_user.id)
    if file is not None:
        raw_bytes = await file.read()
        profile.resume_filename = file.filename
        try:
            decoded = raw_bytes.decode("utf-8", errors="ignore")
        except Exception:
            decoded = ""
        if decoded.strip():
            profile.resume_text = decoded[:30000]
    if resume_text is not None:
        profile.resume_text = resume_text[:30000]
    await db.commit()
    await db.refresh(profile)
    return await _build_profile_response(db, profile)
