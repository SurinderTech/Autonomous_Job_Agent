import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.engine.deduplicator import upsert_canonical_job
from app.engine.matcher import evaluate_job_match
from app.models.entities import (
    CandidateProfile,
    CandidateSkill,
    Job,
    JobPreference,
    JobSourceRecord,
    User,
)
from app.sources.base import NormalizedJob


@pytest.mark.asyncio
async def test_multi_source_deduplication(db_session: AsyncSession):
    job_a = NormalizedJob(
        external_id="gh-101",
        title="Python Developer Intern",
        company="Example Technologies",
        location="Mohali, India",
        employment_type="internship",
        workplace_type="hybrid",
        description="Python, FastAPI, PostgreSQL",
        required_skills=["Python", "FastAPI"],
        source="greenhouse",
        apply_url="https://example.com/jobs/123?utm_source=greenhouse",
    )
    job_b_same_url = NormalizedJob(
        external_id="adz-999",
        title="Python Developer Intern",
        company="Example Technologies",
        location="Mohali, India",
        employment_type="internship",
        workplace_type="hybrid",
        description="Python, FastAPI, PostgreSQL, Docker",
        required_skills=["PostgreSQL"],
        source="adzuna",
        apply_url="https://example.com/jobs/123/?ref=adzuna",
    )
    job_c_fuzzy = NormalizedJob(
        external_id="jbl-555",
        title="Python Developer Intern!",
        company="Example Technologies Pvt",
        location="Mohali",
        employment_type="internship",
        workplace_type="hybrid",
        description="Same internship via aggregator",
        required_skills=[],
        source="jooble",
        apply_url="https://jooble.org/redirect/unique-555",
    )

    canonical_1, created_1 = await upsert_canonical_job(db_session, job_a)
    canonical_2, created_2 = await upsert_canonical_job(db_session, job_b_same_url)
    canonical_3, created_3 = await upsert_canonical_job(db_session, job_c_fuzzy)
    await db_session.commit()

    assert created_1 is True
    assert created_2 is False
    assert created_3 is False
    assert canonical_1.id == canonical_2.id == canonical_3.id
    assert "PostgreSQL" in canonical_1.required_skills

    total_jobs = await db_session.scalar(select(func.count(Job.id)))
    total_records = await db_session.scalar(select(func.count(JobSourceRecord.id)))
    assert total_jobs == 1
    assert total_records == 3


@pytest.mark.asyncio
async def test_deterministic_filter_and_weighted_match_scoring(db_session: AsyncSession):
    user = User(email="praful@example.com", hashed_password="x", full_name="Praful Kumar")
    db_session.add(user)
    await db_session.flush()

    profile = CandidateProfile(
        user_id=user.id,
        headline="Full-Stack Developer & Security Trainee",
        summary="Python, FastAPI, React, PostgreSQL, AI agent development",
        experience_years=0.5,
        experience_level="entry-level",
        education=[{"degree": "B.Tech CSE", "year": 2026}],
    )
    prefs = JobPreference(
        user_id=user.id,
        target_roles=["Python Developer", "Backend Engineer", "Intern"],
        excluded_roles=["Sales", "Recruiter"],
        preferred_locations=["Mohali", "Chandigarh", "Bengaluru"],
        workplace_types=["remote", "hybrid"],
        employment_types=["internship", "full-time"],
        max_experience_years=2.0,
    )
    skills = [
        CandidateSkill(user_id=user.id, name="Python"),
        CandidateSkill(user_id=user.id, name="FastAPI"),
        CandidateSkill(user_id=user.id, name="PostgreSQL"),
        CandidateSkill(user_id=user.id, name="React"),
    ]
    db_session.add_all([profile, prefs, *skills])
    await db_session.commit()

    strong_job = Job(
        canonical_hash="h1",
        title="Python Developer Intern",
        company="Example Technologies",
        location="Mohali, India",
        employment_type="internship",
        workplace_type="hybrid",
        description="Build backend REST APIs with Python, FastAPI, and PostgreSQL.",
        required_skills=["Python", "FastAPI", "PostgreSQL"],
        experience_min=0.0,
        experience_max=1.0,
        primary_source="greenhouse",
        apply_url="https://example.com/jobs/1",
        normalized_apply_url="https://example.com/jobs/1",
    )
    senior_job = Job(
        canonical_hash="h2",
        title="Staff Python Architect",
        company="BigCorp",
        location="Mohali, India",
        employment_type="full-time",
        workplace_type="hybrid",
        description="Lead platform architecture.",
        required_skills=["Python"],
        experience_min=8.0,
        primary_source="greenhouse",
        apply_url="https://example.com/jobs/2",
        normalized_apply_url="https://example.com/jobs/2",
    )

    strong_eval = await evaluate_job_match(strong_job, profile, skills, prefs, allow_llm=False)
    senior_eval = await evaluate_job_match(senior_job, profile, skills, prefs, allow_llm=False)

    assert strong_eval.passed_deterministic_filter is True
    assert strong_eval.overall_score >= 80.0
    assert "Python" in strong_eval.matched_skills
    assert strong_eval.recommendation in {"strong_match", "good_match"}

    assert senior_eval.passed_deterministic_filter is False
    assert senior_eval.overall_score == 0.0
    assert "experience" in (senior_eval.filter_rejection_reason or "").lower()


@pytest.mark.asyncio
async def test_llm_nullable_criterion_ratios_fallback(monkeypatch):
    from app.engine import matcher

    async def _fake_llm(_candidate_summary: str, _job: Job):
        return matcher.LLMJobMatchAnalysis.model_validate(
            {
                "criterion_ratios": {
                    "technical_skills": 0.9,
                    "role_relevance": 0.85,
                    "experience_eligibility": 0.95,
                    "location_preference": 1.0,
                    "education": None,
                    "salary": None,
                },
                "matched_skills": ["Python", "FastAPI"],
                "missing_skills": [],
                "explanation": ["Strong Python and FastAPI fit."],
                "recommendation": "strong_match",
            }
        )

    monkeypatch.setattr(matcher, "_has_configured_llm_key", lambda: True)
    monkeypatch.setattr(matcher, "_call_llm_analysis", _fake_llm)

    job = Job(
        canonical_hash="h-llm",
        title="Python FastAPI Developer",
        company="TestCo",
        location="Remote",
        workplace_type="remote",
        description="Python and FastAPI backend role.",
        required_skills=["Python", "FastAPI"],
        primary_source="greenhouse",
        apply_url="https://example.com/jobs/llm",
        normalized_apply_url="https://example.com/jobs/llm",
    )
    res = await evaluate_job_match(
        job,
        CandidateProfile(user_id="u1", headline="Python Dev", summary="", experience_years=1.0),
        [CandidateSkill(user_id="u1", name="Python"), CandidateSkill(user_id="u1", name="FastAPI")],
        JobPreference(
            user_id="u1",
            target_roles=["Python Developer"],
            excluded_roles=[],
            preferred_locations=[],
            workplace_types=["remote"],
            employment_types=["full-time"],
        ),
        allow_llm=True,
    )
    assert res.llm_model_used is not None
    assert res.score_breakdown.education > 0.0
    assert res.score_breakdown.salary > 0.0
