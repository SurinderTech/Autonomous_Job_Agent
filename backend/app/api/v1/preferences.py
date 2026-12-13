from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.entities import CandidateSkill, JobPreference, User
from app.schemas.api import (
    LocationsUpdate,
    PreferencesResponse,
    PreferencesUpdate,
    SkillCreate,
    SkillResponse,
)

router = APIRouter(prefix="/preferences", tags=["preferences"])


async def _get_or_create_prefs(db: AsyncSession, user_id: str) -> JobPreference:
    prefs = await db.scalar(select(JobPreference).where(JobPreference.user_id == user_id))
    if prefs is None:
        prefs = JobPreference(user_id=user_id)
        db.add(prefs)
        await db.commit()
        await db.refresh(prefs)
    return prefs


@router.get("", response_model=PreferencesResponse)
async def get_preferences(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PreferencesResponse:
    prefs = await _get_or_create_prefs(db, current_user.id)
    return PreferencesResponse(
        id=prefs.id,
        user_id=prefs.user_id,
        target_roles=prefs.target_roles,
        excluded_roles=prefs.excluded_roles,
        preferred_locations=prefs.preferred_locations,
        workplace_types=prefs.workplace_types,
        employment_types=prefs.employment_types,
        min_salary=prefs.min_salary,
        salary_currency=prefs.salary_currency,
        max_experience_years=prefs.max_experience_years,
        scoring_weights=prefs.scoring_weights,
    )


@router.put("", response_model=PreferencesResponse)
async def update_preferences(
    payload: PreferencesUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PreferencesResponse:
    prefs = await _get_or_create_prefs(db, current_user.id)
    data = payload.model_dump()
    if data.get("scoring_weights") is None:
        data.pop("scoring_weights", None)
    for field, value in data.items():
        setattr(prefs, field, value)
    await db.commit()
    await db.refresh(prefs)
    return PreferencesResponse(
        id=prefs.id,
        user_id=prefs.user_id,
        target_roles=prefs.target_roles,
        excluded_roles=prefs.excluded_roles,
        preferred_locations=prefs.preferred_locations,
        workplace_types=prefs.workplace_types,
        employment_types=prefs.employment_types,
        min_salary=prefs.min_salary,
        salary_currency=prefs.salary_currency,
        max_experience_years=prefs.max_experience_years,
        scoring_weights=prefs.scoring_weights,
    )


@router.put("/locations", response_model=PreferencesResponse)
async def update_locations(
    payload: LocationsUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PreferencesResponse:
    prefs = await _get_or_create_prefs(db, current_user.id)
    prefs.preferred_locations = payload.preferred_locations
    if payload.workplace_types is not None:
        prefs.workplace_types = payload.workplace_types
    await db.commit()
    await db.refresh(prefs)
    return PreferencesResponse(
        id=prefs.id,
        user_id=prefs.user_id,
        target_roles=prefs.target_roles,
        excluded_roles=prefs.excluded_roles,
        preferred_locations=prefs.preferred_locations,
        workplace_types=prefs.workplace_types,
        employment_types=prefs.employment_types,
        min_salary=prefs.min_salary,
        salary_currency=prefs.salary_currency,
        max_experience_years=prefs.max_experience_years,
        scoring_weights=prefs.scoring_weights,
    )


@router.get("/skills", response_model=list[SkillResponse])
async def list_skills(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[SkillResponse]:
    skills = (
        await db.scalars(select(CandidateSkill).where(CandidateSkill.user_id == current_user.id))
    ).all()
    return [
        SkillResponse(
            id=s.id,
            name=s.name,
            category=s.category,
            proficiency=s.proficiency,
            years_used=s.years_used,
        )
        for s in skills
    ]


@router.post("/skills", response_model=SkillResponse, status_code=status.HTTP_201_CREATED)
async def add_skill(
    payload: SkillCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillResponse:
    existing = await db.scalar(
        select(CandidateSkill).where(
            CandidateSkill.user_id == current_user.id,
            CandidateSkill.name == payload.name.strip(),
        )
    )
    if existing is not None:
        existing.category = payload.category
        existing.proficiency = payload.proficiency
        existing.years_used = payload.years_used
        await db.commit()
        await db.refresh(existing)
        skill = existing
    else:
        skill = CandidateSkill(
            user_id=current_user.id,
            name=payload.name.strip(),
            category=payload.category,
            proficiency=payload.proficiency,
            years_used=payload.years_used,
        )
        db.add(skill)
        await db.commit()
        await db.refresh(skill)
    return SkillResponse(
        id=skill.id,
        name=skill.name,
        category=skill.category,
        proficiency=skill.proficiency,
        years_used=skill.years_used,
    )


@router.delete("/skills/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_skill(
    skill_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    skill = await db.scalar(
        select(CandidateSkill).where(
            CandidateSkill.id == skill_id, CandidateSkill.user_id == current_user.id
        )
    )
    if skill is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not found")
    await db.delete(skill)
    await db.commit()
