from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.engine.geo import LOCATION_CATALOG, POPULAR_LOCATION_HUBS, reverse_geocode_coords
from app.models.entities import CandidateSkill, JobPreference, User
from app.schemas.api import (
    DetectLocationRequest,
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


def _to_prefs_response(prefs: JobPreference) -> PreferencesResponse:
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
        max_distance_km=(
            prefs.max_distance_km
            if getattr(prefs, "max_distance_km", None) is not None
            else 100
        ),
        preferred_country=getattr(prefs, "preferred_country", "IN") or "IN",
        preferred_state=getattr(prefs, "preferred_state", None),
        remote_scope=getattr(prefs, "remote_scope", "worldwide") or "worldwide",
        auto_apply_min_score=float(getattr(prefs, "auto_apply_min_score", 70.0) or 70.0),
        auto_apply_enabled=bool(getattr(prefs, "auto_apply_enabled", True)),
        has_salary_only=bool(getattr(prefs, "has_salary_only", False)),
        recent_days=getattr(prefs, "recent_days", None),
        scoring_weights=prefs.scoring_weights,
    )


@router.get("", response_model=PreferencesResponse)
async def get_preferences(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PreferencesResponse:
    prefs = await _get_or_create_prefs(db, current_user.id)
    return _to_prefs_response(prefs)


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
    return _to_prefs_response(prefs)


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
    if payload.max_distance_km is not None:
        prefs.max_distance_km = payload.max_distance_km
    if payload.preferred_country is not None:
        prefs.preferred_country = payload.preferred_country
    if payload.preferred_state is not None:
        prefs.preferred_state = payload.preferred_state
    await db.commit()
    await db.refresh(prefs)
    return _to_prefs_response(prefs)


@router.get("/hubs")
async def list_location_hubs() -> dict[str, list[str]]:
    return {"hubs": POPULAR_LOCATION_HUBS}


@router.get("/locations-catalog")
async def get_locations_catalog() -> dict[str, dict]:
    """Return structured Country -> States/UTs -> Cities catalog for detailed filter selectors."""
    return {"countries": LOCATION_CATALOG}


@router.post("/detect-location")
async def detect_location_from_coords(
    payload: DetectLocationRequest,
    current_user: User = Depends(get_current_user),
) -> dict[str, float | str]:
    label, cc, st, lat, lon = reverse_geocode_coords(payload.lat, payload.lon)
    return {"location": label, "country": cc, "state": st, "lat": lat, "lon": lon}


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
