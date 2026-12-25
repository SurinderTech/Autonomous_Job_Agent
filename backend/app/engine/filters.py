from dataclasses import dataclass

from app.engine.geo import (
    classify_workplace,
    infer_location_country_and_state,
    matches_onsite_location,
)
from app.models.entities import CandidateProfile, Job, JobPreference


@dataclass
class FilterResult:
    passed: bool
    reason: str | None = None


def evaluate_deterministic_filters(
    job: Job,
    profile: CandidateProfile | None,
    preferences: JobPreference | None,
) -> FilterResult:
    """
    Stage 1 deterministic filter before calling embeddings or an LLM.
    Rejects expired, excluded roles, incompatible employment types,
    excessive experience requirements, and out-of-preference locations.
    """
    if job.is_active is False:
        return FilterResult(False, "Listing is inactive or closed")

    if preferences is None:
        return FilterResult(True, None)

    title_lower = (job.title or "").lower()

    # Excluded roles
    for excluded in preferences.excluded_roles or []:
        if excluded and excluded.strip().lower() in title_lower:
            return FilterResult(False, f"Matches excluded role: {excluded}")

    # Employment type filter (only enforce if job specifies an employment type)
    if job.employment_type and preferences.employment_types:
        allowed_emp = {e.strip().lower() for e in preferences.employment_types if e}
        if allowed_emp and job.employment_type.strip().lower() not in allowed_emp:
            return FilterResult(
                False,
                f"Employment type '{job.employment_type}' outside preferred {sorted(allowed_emp)}",
            )

    # Experience eligibility check
    max_allowed = preferences.max_experience_years
    if max_allowed is None and profile is not None:
        max_allowed = profile.experience_years + 1.5
    if max_allowed is not None and job.experience_min is not None:
        if job.experience_min > max_allowed:
            return FilterResult(
                False,
                f"Requires at least {job.experience_min} yrs experience (max allowed {max_allowed})",
            )

    # Workplace / location radius preference check
    allowed_workplaces = {w.strip().lower() for w in (preferences.workplace_types or []) if w}
    explicit_wp = (job.workplace_type or "").strip().lower()
    if explicit_wp and allowed_workplaces and explicit_wp not in allowed_workplaces:
        return FilterResult(
            False,
            f"Workplace '{job.workplace_type}' outside preferred {sorted(allowed_workplaces)}",
        )

    job_workplace = classify_workplace(job.workplace_type, job.location, job.title)
    preferred_locs = [
        loc.strip() for loc in (preferences.preferred_locations or []) if loc and loc.strip()
    ]
    preferred_country = getattr(preferences, "preferred_country", None)
    preferred_state = getattr(preferences, "preferred_state", None)
    radius_km = getattr(preferences, "max_distance_km", 100)
    if (preferred_locs or preferred_country) and job_workplace != "remote" and job.location:
        if any(
            matches_onsite_location(
                anchor_country=preferred_country or (infer_location_country_and_state(anchor)[0] or "ALL"),
                anchor_state=preferred_state or infer_location_country_and_state(anchor)[1],
                anchor_city=anchor,
                job_location=job.location,
                workplace=job_workplace,
                radius_km=radius_km if radius_km is not None else 100,
            )[0]
            for anchor in (preferred_locs or [""])
        ):
            return FilterResult(True, None)
        return FilterResult(
            False,
            f"Location '{job.location}' outside preferred region/radius",
        )

    return FilterResult(True, None)
