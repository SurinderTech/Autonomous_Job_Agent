import hashlib
import re
from typing import Tuple

from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.engine.url_security import normalize_url
from app.models.entities import Job, JobSourceRecord
from app.sources.base import NormalizedJob


def _norm_text(value: str | None) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", (value or "").lower())).strip()


def compute_canonical_hash(company: str, title: str, location: str | None) -> str:
    base = f"{_norm_text(company)}|{_norm_text(title)}|{_norm_text(location)}"
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


def _norm_company(value: str | None) -> str:
    cleaned = _norm_text(value)
    suffixes = {"pvt", "ltd", "limited", "inc", "llc", "corp", "corporation", "plc", "gmbh"}
    tokens = [tok for tok in cleaned.split() if tok not in suffixes]
    return " ".join(tokens)


def is_fuzzy_duplicate(candidate: NormalizedJob, existing: Job) -> bool:
    company_sim = fuzz.token_sort_ratio(_norm_company(candidate.company), _norm_company(existing.company))
    if company_sim < 88:
        return False
    title_sim = fuzz.token_sort_ratio(_norm_text(candidate.title), _norm_text(existing.title))
    if title_sim < 90:
        return False
    if candidate.location and existing.location:
        loc_sim = fuzz.token_set_ratio(_norm_text(candidate.location), _norm_text(existing.location))
        if loc_sim < 70 and "remote" not in f"{candidate.location} {existing.location}".lower():
            return False
    return True


def _enrich_canonical_job(existing_job: Job, normalized: NormalizedJob) -> None:
    """Re-activate and fill missing standardized attributes on an existing canonical job."""
    existing_job.is_active = True
    if not existing_job.department and normalized.department:
        existing_job.department = normalized.department
    if not existing_job.experience_level and normalized.experience_level:
        existing_job.experience_level = normalized.experience_level
    if not existing_job.employment_type and normalized.employment_type:
        existing_job.employment_type = normalized.employment_type
    if not existing_job.workplace_type and normalized.workplace_type:
        existing_job.workplace_type = normalized.workplace_type
    if not existing_job.location and normalized.location:
        existing_job.location = normalized.location
    if not existing_job.description and normalized.description:
        existing_job.description = normalized.description
    if normalized.salary_min and not existing_job.salary_min:
        existing_job.salary_min = normalized.salary_min
        existing_job.salary_max = normalized.salary_max
        existing_job.currency = normalized.currency
    if normalized.required_skills:
        merged_skills = list(
            dict.fromkeys((existing_job.required_skills or []) + normalized.required_skills)
        )
        existing_job.required_skills = merged_skills


async def upsert_canonical_job(
    db: AsyncSession,
    normalized: NormalizedJob,
    source_id: str | None = None,
    monitor_id: str | None = None,
) -> Tuple[Job, bool]:
    """
    Insert or link a NormalizedJob to a canonical Job record.
    Returns (canonical_job, created_new_job).
    """
    norm_apply_url = normalize_url(normalized.apply_url)

    # 1. Exact (source, external_id) match
    existing_rec = await db.scalar(
        select(JobSourceRecord).where(
            JobSourceRecord.source_name == normalized.source,
            JobSourceRecord.external_id == normalized.external_id,
        )
    )
    if existing_rec is not None:
        existing_rec.is_active = True
        if source_id and not existing_rec.source_id:
            existing_rec.source_id = source_id
        if monitor_id and not existing_rec.monitor_id:
            existing_rec.monitor_id = monitor_id
        job = await db.get(Job, existing_rec.job_id)
        if job is not None:
            _enrich_canonical_job(job, normalized)
            await db.flush()
            return job, False

    # 2. Exact normalized apply URL match
    existing_job = await db.scalar(
        select(Job).where(Job.normalized_apply_url == norm_apply_url)
    )

    # 3. Canonical hash or fuzzy company+title+location match
    canonical_hash = compute_canonical_hash(
        normalized.company, normalized.title, normalized.location
    )
    if existing_job is None:
        existing_job = await db.scalar(select(Job).where(Job.canonical_hash == canonical_hash))

    if existing_job is None:
        # Check recent active jobs from same/similar company prefix
        recent_jobs = (
            await db.scalars(
                select(Job).where(Job.is_active.is_(True)).order_by(Job.discovered_at.desc()).limit(250)
            )
        ).all()
        for candidate_existing in recent_jobs:
            if is_fuzzy_duplicate(normalized, candidate_existing):
                existing_job = candidate_existing
                break

    if existing_job is not None:
        source_rec = JobSourceRecord(
            job_id=existing_job.id,
            source_id=source_id,
            monitor_id=monitor_id,
            source_name=normalized.source,
            external_id=normalized.external_id,
            source_url=normalized.apply_url,
            raw_payload=normalized.raw_payload,
            is_active=True,
            discovered_at=normalized.discovered_at,
        )
        db.add(source_rec)
        _enrich_canonical_job(existing_job, normalized)
        await db.flush()
        return existing_job, False

    new_job = Job(
        canonical_hash=canonical_hash,
        title=normalized.title,
        company=normalized.company,
        location=normalized.location,
        department=normalized.department,
        employment_type=normalized.employment_type,
        workplace_type=normalized.workplace_type,
        experience_level=normalized.experience_level,
        description=normalized.description,
        required_skills=normalized.required_skills,
        salary_min=normalized.salary_min,
        salary_max=normalized.salary_max,
        currency=normalized.currency,
        experience_min=normalized.experience_min,
        experience_max=normalized.experience_max,
        primary_source=normalized.source,
        apply_url=normalized.apply_url,
        normalized_apply_url=norm_apply_url,
        published_at=normalized.published_at,
        discovered_at=normalized.discovered_at,
        is_active=True,
    )
    db.add(new_job)
    await db.flush()

    source_rec = JobSourceRecord(
        job_id=new_job.id,
        source_id=source_id,
        monitor_id=monitor_id,
        source_name=normalized.source,
        external_id=normalized.external_id,
        source_url=normalized.apply_url,
        raw_payload=normalized.raw_payload,
        is_active=True,
        discovered_at=normalized.discovered_at,
    )
    db.add(source_rec)
    await db.flush()
    return new_job, True
