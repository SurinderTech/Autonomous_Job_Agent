from dataclasses import dataclass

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

    # Workplace / location preference check
    allowed_workplaces = {w.strip().lower() for w in (preferences.workplace_types or []) if w}
    job_workplace = (job.workplace_type or "").strip().lower()
    if job_workplace and allowed_workplaces and job_workplace not in allowed_workplaces:
        return FilterResult(
            False,
            f"Workplace '{job.workplace_type}' outside preferred {sorted(allowed_workplaces)}",
        )

    preferred_locs = [loc.strip().lower() for loc in (preferences.preferred_locations or []) if loc]
    if preferred_locs and job_workplace != "remote" and job.location:
        job_loc_lower = job.location.lower()
        if "remote" not in job_loc_lower and not any(loc in job_loc_lower for loc in preferred_locs):
            return FilterResult(
                False,
                f"Location '{job.location}' outside preferred locations",
            )

    return FilterResult(True, None)
