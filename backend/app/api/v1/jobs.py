from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.engine.geo import (
    classify_workplace,
    estimate_distance_km,
    get_job_map_point,
    infer_location_country_and_state,
    matches_location_within_radius,
    matches_onsite_location,
    resolve_city_coordinates,
)
from app.engine.role_intelligence import (
    evaluate_job_role_alignment,
    extract_candidate_career_intent,
)
from app.models.entities import (
    AgentActionLog,
    ApplicationTracking,
    CandidateProfile,
    CandidateSkill,
    Job,
    JobMatch,
    JobPreference,
    JobSourceRecord,
    SavedJob,
    User,
)
from app.schemas.api import (
    ApplicationRecordResponse,
    JobDetail,
    JobStatusUpdate,
    JobSummary,
    JobsSplitResponse,
    NearbyMapPoint,
    SaveJobRequest,
)

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _build_job_summary(
    job: Job,
    *,
    match: JobMatch | None,
    is_saved: bool,
    current_status: str,
    workplace_normalized: str,
    distance_km: float | None,
    auto_apply_min_score: float,
    auto_apply_enabled: bool,
) -> JobSummary:
    score = match.overall_score if match else None
    auto_eligible = bool(
        auto_apply_enabled
        and score is not None
        and score >= auto_apply_min_score
        and current_status != "applied"
    )
    return JobSummary(
        id=job.id,
        title=job.title,
        company=job.company,
        location=job.location,
        department=job.department,
        employment_type=job.employment_type,
        workplace_type=job.workplace_type,
        workplace_normalized=workplace_normalized,
        distance_km=distance_km,
        auto_apply_eligible=auto_eligible,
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
        match_score=score,
        recommendation=match.recommendation if match else None,
        explanation=match.explanation if match else [],
        is_saved=is_saved,
        application_status=current_status,
    )


def _matches_role_terms(job: Job, terms: list[str]) -> bool:
    if not terms:
        return True
    haystack = " ".join(
        [
            job.title or "",
            job.department or "",
            " ".join(job.required_skills or []),
        ]
    ).lower()
    return any(term.lower() in haystack for term in terms if term.strip())


def _is_excluded_role(job: Job, excluded_roles: list[str]) -> bool:
    title_low = (job.title or "").lower()
    return any(ex.strip().lower() in title_low for ex in excluded_roles if ex and ex.strip())


async def _load_user_job_maps(
    db: AsyncSession, user_id: str, job_ids: list[str]
) -> tuple[dict[str, JobMatch], set[str], dict[str, str]]:
    if not job_ids:
        return {}, set(), {}
    matches = {
        m.job_id: m
        for m in (
            await db.scalars(
                select(JobMatch).where(
                    JobMatch.user_id == user_id, JobMatch.job_id.in_(job_ids)
                )
            )
        ).all()
    }
    saved_ids = {
        s.job_id
        for s in (
            await db.scalars(
                select(SavedJob).where(
                    SavedJob.user_id == user_id, SavedJob.job_id.in_(job_ids)
                )
            )
        ).all()
    }
    tracking = {
        t.job_id: t.status
        for t in (
            await db.scalars(
                select(ApplicationTracking).where(
                    ApplicationTracking.user_id == user_id,
                    ApplicationTracking.job_id.in_(job_ids),
                )
            )
        ).all()
    }
    return matches, saved_ids, tracking


@router.get("", response_model=list[JobSummary])
async def list_jobs(
    q: str | None = Query(default=None),
    role: str | None = Query(default=None),
    source: str | None = Query(default=None),
    workplace_type: str | None = Query(default=None),
    country: str | None = Query(default=None),
    state: str | None = Query(default=None),
    location: str | None = Query(default=None),
    radius_km: int | None = Query(default=None, ge=-1, le=5000),
    employment_type: str | None = Query(default=None),
    max_experience_years: float | None = Query(default=None, ge=0, le=50),
    has_salary_only: bool = Query(default=False),
    recent_days: int | None = Query(default=None, ge=1, le=365),
    min_score: float | None = Query(default=None, ge=0, le=100),
    intelligent_only: bool = Query(default=False),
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
    if has_salary_only:
        stmt = stmt.where(or_(Job.salary_min.is_not(None), Job.salary_max.is_not(None)))
    if recent_days is not None:
        cutoff = datetime.now(timezone.utc) - timedelta(days=recent_days)
        stmt = stmt.where(Job.discovered_at >= cutoff)

    fetch_limit = min(500, max(limit * 4, 200))
    jobs = (await db.scalars(stmt.order_by(Job.discovered_at.desc()).limit(fetch_limit))).all()
    if not jobs:
        return []

    prefs = await db.scalar(select(JobPreference).where(JobPreference.user_id == current_user.id))
    profile = await db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == current_user.id))
    skills = list((await db.scalars(select(CandidateSkill).where(CandidateSkill.user_id == current_user.id))).all())
    intent = (
        await extract_candidate_career_intent(profile, skills, prefs, allow_llm=False)
        if intelligent_only
        else None
    )
    anchor_loc = (
        location.strip()
        if location and location.strip()
        else (
            prefs.preferred_locations[0]
            if prefs and prefs.preferred_locations
            else None
        )
    )
    auto_min = float(getattr(prefs, "auto_apply_min_score", 70.0) or 70.0) if prefs else 70.0
    auto_enabled = bool(getattr(prefs, "auto_apply_enabled", True)) if prefs else True

    role_terms = [r.strip() for r in (role or "").split(",") if r.strip()]
    emp_allowed = {e.strip().lower() for e in (employment_type or "").split(",") if e.strip()}
    wp_filter = (workplace_type or "").strip().lower()

    job_ids = [j.id for j in jobs]
    matches, saved_ids, tracking = await _load_user_job_maps(db, current_user.id, job_ids)

    results: list[JobSummary] = []
    for job in jobs:
        wp = classify_workplace(job.workplace_type, job.location, job.title)
        if wp_filter:
            if wp_filter == "onsite_hybrid":
                if wp not in {"onsite", "hybrid"}:
                    continue
            elif wp != wp_filter:
                continue

        if role_terms and not _matches_role_terms(job, role_terms):
            continue

        if emp_allowed and job.employment_type:
            if job.employment_type.strip().lower() not in emp_allowed:
                continue

        if max_experience_years is not None and job.experience_min is not None:
            if job.experience_min > max_experience_years:
                continue

        match = matches.get(job.id)
        if intelligent_only and intent is not None:
            aligned, _ = evaluate_job_role_alignment(job, intent, existing_match=match)
            if not aligned:
                continue

        dist_km: float | None = None
        if wp != "remote":
            if country or state or (anchor_loc and radius_km is not None):
                target_cc = (
                    (country or "").strip().upper()
                    or (getattr(prefs, "preferred_country", None) if prefs else None)
                    or infer_location_country_and_state(anchor_loc)[0]
                    or "IN"
                )
                target_st = state or (getattr(prefs, "preferred_state", None) if prefs else None)
                ok_near, dist_km = matches_onsite_location(
                    anchor_country=target_cc,
                    anchor_state=target_st,
                    anchor_city=anchor_loc,
                    job_location=job.location,
                    workplace=wp,
                    radius_km=radius_km if radius_km is not None else 100,
                )
                if not ok_near:
                    continue
            elif anchor_loc:
                dist_km = estimate_distance_km(anchor_loc, job.location)

        if min_score is not None and (match is None or match.overall_score < min_score):
            continue
        is_saved = job.id in saved_ids
        if saved_only and not is_saved:
            continue
        current_status = tracking.get(job.id, "new")
        if app_status and current_status != app_status:
            continue

        results.append(
            _build_job_summary(
                job,
                match=match,
                is_saved=is_saved,
                current_status=current_status,
                workplace_normalized=wp,
                distance_km=dist_km,
                auto_apply_min_score=auto_min,
                auto_apply_enabled=auto_enabled,
            )
        )

    return results[offset : offset + limit]


@router.get("/split", response_model=JobsSplitResponse)
async def list_jobs_split(
    role: str | None = Query(default=None),
    country: str | None = Query(default=None),
    state: str | None = Query(default=None),
    location: str | None = Query(default=None),
    radius_km: int | None = Query(default=None, ge=-1, le=5000),
    remote_scope: str | None = Query(default=None),
    workplace_mode: str | None = Query(default=None),
    employment_type: str | None = Query(default=None),
    max_experience_years: float | None = Query(default=None, ge=0, le=50),
    min_score: float = Query(default=65.0, ge=0, le=100),
    has_salary_only: bool | None = Query(default=None),
    recent_days: int | None = Query(default=None, ge=1, le=365),
    strict_roles: bool = Query(default=False),
    intelligent_only: bool = Query(default=True),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> JobsSplitResponse:
    """Return jobs cleanly separated into Remote Jobs vs Nearby Onsite/Hybrid Jobs with strict country isolation and quality gating."""
    prefs = await db.scalar(select(JobPreference).where(JobPreference.user_id == current_user.id))
    profile = await db.scalar(
        select(CandidateProfile).where(CandidateProfile.user_id == current_user.id)
    )
    skills = list(
        (await db.scalars(select(CandidateSkill).where(CandidateSkill.user_id == current_user.id))).all()
    )
    intent = await extract_candidate_career_intent(profile, skills, prefs, allow_llm=False)

    city_anchor = (
        (location or "").strip()
        or (prefs.preferred_locations[0] if prefs and prefs.preferred_locations else "")
        or (profile.location if profile and profile.location else "")
        or "Mohali, Punjab"
    )
    inferred_cc, inferred_st = infer_location_country_and_state(city_anchor)
    city_country = (
        (country or "").strip().upper()
        or (getattr(prefs, "preferred_country", None) or "").strip().upper()
        or inferred_cc
        or "IN"
    )
    city_state = (
        (state or "").strip()
        or (getattr(prefs, "preferred_state", None) or "").strip()
        or inferred_st
        or None
    )
    anchor_full = ", ".join(p for p in [city_anchor, city_state] if p and p.lower() not in city_anchor.lower()) or city_anchor
    anchor_coords = resolve_city_coordinates(anchor_full)
    effective_radius = (
        radius_km
        if radius_km is not None
        else (
            prefs.max_distance_km
            if prefs and getattr(prefs, "max_distance_km", None) is not None
            else 100
        )
    )
    effective_remote_scope = (
        (remote_scope or "").strip().lower()
        or (getattr(prefs, "remote_scope", None) or "worldwide").strip().lower()
    )

    if workplace_mode in {"both", "remote", "onsite"}:
        effective_mode = workplace_mode
    elif prefs and prefs.workplace_types:
        wps = {w.strip().lower() for w in prefs.workplace_types}
        has_r = "remote" in wps
        has_o = "onsite" in wps or "hybrid" in wps
        effective_mode = "both" if (has_r and has_o) else ("remote" if has_r else "onsite")
    else:
        effective_mode = "both"

    role_terms = [r.strip() for r in (role or "").split(",") if r.strip()]
    if role_terms:
        from app.engine.role_intelligence import _infer_families_from_phrases

        intent.target_roles = role_terms
        intent.role_families = _infer_families_from_phrases(role_terms, intent.core_skills)
        intent.allow_senior = any(
            any(kw in r.lower() for kw in ("senior", "staff", "principal", "lead", "architect", "manager"))
            for r in role_terms
        )

    emp_allowed = {
        e.strip().lower()
        for e in (
            employment_type.split(",")
            if employment_type is not None
            else (prefs.employment_types if prefs else [])
        )
        if e and e.strip()
    }
    excluded_roles = list(prefs.excluded_roles or []) if prefs else []
    exp_cap = (
        max_experience_years
        if max_experience_years is not None
        else (prefs.max_experience_years if prefs else None)
    )
    if exp_cap is not None:
        intent.experience_ceiling = float(exp_cap)
    salary_only = (
        has_salary_only
        if has_salary_only is not None
        else bool(getattr(prefs, "has_salary_only", False) if prefs else False)
    )
    days_cap = (
        recent_days
        if recent_days is not None
        else (getattr(prefs, "recent_days", None) if prefs else None)
    )
    auto_min = float(getattr(prefs, "auto_apply_min_score", 70.0) or 70.0) if prefs else 70.0
    auto_enabled = bool(getattr(prefs, "auto_apply_enabled", True)) if prefs else True

    stmt = select(Job).where(Job.is_active.is_(True))
    if days_cap is not None:
        stmt = stmt.where(Job.discovered_at >= datetime.now(timezone.utc) - timedelta(days=days_cap))
    jobs = (await db.scalars(stmt.order_by(Job.discovered_at.desc()).limit(500))).all()

    job_ids = [j.id for j in jobs]
    matches, saved_ids, tracking = await _load_user_job_maps(db, current_user.id, job_ids)

    remote_items: list[JobSummary] = []
    nearby_items: list[JobSummary] = []
    onsite_pool_total = 0
    filtered_irrelevant_count = 0
    map_points: list[NearbyMapPoint] = []

    target_role_hints = [r.strip().lower() for r in (intent.target_roles or []) if r]

    for job in jobs:
        if excluded_roles and _is_excluded_role(job, excluded_roles):
            filtered_irrelevant_count += 1
            continue
        if salary_only and job.salary_min is None and job.salary_max is None:
            continue
        if emp_allowed and job.employment_type and job.employment_type.strip().lower() not in emp_allowed:
            continue
        if exp_cap is not None and job.experience_min is not None and job.experience_min > exp_cap:
            filtered_irrelevant_count += 1
            continue

        match = matches.get(job.id)
        if strict_roles and role_terms and not _matches_role_terms(job, role_terms):
            filtered_irrelevant_count += 1
            continue
        if intelligent_only:
            aligned, _ = evaluate_job_role_alignment(job, intent, existing_match=None)
            if not aligned:
                filtered_irrelevant_count += 1
                continue

        eff_score = match.overall_score if match else None
        if (
            match is not None
            and not match.passed_deterministic_filter
            and (match.filter_rejection_reason or "").startswith("Location ")
        ):
            # Re-score cleanly when user dynamically switches country/state/radius in the filter UI
            from app.engine.matcher import _score_deterministic, compute_semantic_similarity, _normalize_weights

            weights = _normalize_weights(prefs.scoring_weights if prefs else None)
            cand_text = " ".join(
                [profile.headline if profile else "", " ".join(s.name for s in skills), " ".join(intent.target_roles)]
            )
            job_text = f"{job.title} {job.company} {job.location or ''} {' '.join(job.required_skills or [])}"
            sim = compute_semantic_similarity(cand_text, job_text)
            ratios, _, _, _ = _score_deterministic(job, profile, skills, prefs, sim)
            ratios["location_preference"] = 1.0
            eff_score = round(min(100.0, max(0.0, sum(ratios[k] * weights[k] for k in weights))), 1)

        if min_score > 0 and (eff_score is None or eff_score < min_score):
            continue

        wp = classify_workplace(job.workplace_type, job.location, job.title)
        is_saved = job.id in saved_ids
        current_status = tracking.get(job.id, "new")

        if wp == "remote":
            if effective_remote_scope == "country" and city_country != "ALL":
                job_cc, _ = infer_location_country_and_state(job.location)
                if job_cc is not None and job_cc != city_country:
                    filtered_irrelevant_count += 1
                    continue
            summary = _build_job_summary(
                job,
                match=match,
                is_saved=is_saved,
                current_status=current_status,
                workplace_normalized="remote",
                distance_km=None,
                auto_apply_min_score=auto_min,
                auto_apply_enabled=auto_enabled,
            )
            remote_items.append(summary)
        else:
            onsite_pool_total += 1
            is_near, dist_km = matches_onsite_location(
                anchor_country=city_country,
                anchor_state=city_state,
                anchor_city=city_anchor,
                job_location=job.location,
                workplace=wp,
                radius_km=effective_radius,
            )
            if is_near:
                summary = _build_job_summary(
                    job,
                    match=match,
                    is_saved=is_saved,
                    current_status=current_status,
                    workplace_normalized=wp,
                    distance_km=dist_km,
                    auto_apply_min_score=auto_min,
                    auto_apply_enabled=auto_enabled,
                )
                nearby_items.append(summary)
                pt = get_job_map_point(anchor_full, job.location)
                if pt is not None and len(map_points) < 12:
                    map_points.append(
                        NearbyMapPoint(
                            id=job.id,
                            title=job.title,
                            company=job.company,
                            label=pt["label"],
                            lat=pt["lat"],
                            lon=pt["lon"],
                            delta_lat=pt["delta_lat"],
                            delta_lon=pt["delta_lon"],
                            distance_km=pt["distance_km"],
                            match_score=summary.match_score,
                            apply_url=job.apply_url,
                        )
                    )

    # Sort Remote jobs: role relevance boost + match_score desc + freshness desc
    def _remote_sort_key(item: JobSummary) -> tuple[float, int, float]:
        title_low = item.title.lower()
        role_hit = 1 if any(r in title_low for r in target_role_hints) else 0
        return (
            item.match_score if item.match_score is not None else -1.0,
            role_hit,
            item.discovered_at.timestamp() if item.discovered_at else 0.0,
        )

    remote_items.sort(key=_remote_sort_key, reverse=True)

    # Sort Nearby jobs: closest distance first, then highest match score
    nearby_items.sort(
        key=lambda item: (
            item.distance_km if item.distance_km is not None else 99999.0,
            -(item.match_score if item.match_score is not None else -1.0),
        )
    )

    remote_total = len(remote_items)
    nearby_total = len(nearby_items)
    auto_apply_ready = sum(
        1 for j in (remote_items + nearby_items) if j.auto_apply_eligible
    )

    return JobsSplitResponse(
        city_anchor=city_anchor,
        city_country=city_country,
        city_state=city_state,
        remote_scope=effective_remote_scope,
        anchor_lat=anchor_coords[1] if anchor_coords else None,
        anchor_lon=anchor_coords[2] if anchor_coords else None,
        radius_km=effective_radius,
        workplace_mode=effective_mode,
        remote_jobs=remote_items[:limit] if effective_mode != "onsite" else [],
        remote_total=remote_total,
        nearby_jobs=nearby_items[:limit] if effective_mode != "remote" else [],
        nearby_total=nearby_total,
        nearby_exact_count=nearby_total,
        onsite_pool_total=onsite_pool_total,
        filtered_irrelevant_count=filtered_irrelevant_count,
        intent_roles=intent.target_roles[:6],
        auto_apply_ready_count=auto_apply_ready,
        map_points=map_points if effective_mode != "remote" else [],
        active_filters={
            "target_roles": prefs.target_roles if prefs else [],
            "excluded_roles": excluded_roles,
            "preferred_locations": prefs.preferred_locations if prefs else [city_anchor],
            "workplace_types": prefs.workplace_types if prefs else ["remote", "hybrid", "onsite"],
            "employment_types": sorted(emp_allowed),
            "max_experience_years": exp_cap,
            "max_distance_km": effective_radius,
            "min_score": min_score,
            "auto_apply_min_score": auto_min,
            "auto_apply_enabled": auto_enabled,
            "has_salary_only": salary_only,
            "recent_days": days_cap,
        },
    )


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
