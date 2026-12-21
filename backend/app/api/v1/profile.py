import base64
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.engine.ats_analyzer import analyze_resume_ats
from app.engine.direct_agent import scrape_job_posting_from_url
from app.engine.resume_parser import (
    extract_profile_insights_with_llm,
    extract_text_from_resume,
)
from app.engine.url_security import UnsafeURLError
from app.models.entities import CandidateProfile, CandidateSkill, User
from app.schemas.api import ATSAnalyzeRequest, ProfileResponse, ProfileUpdate, SkillResponse

router = APIRouter(prefix="/profile", tags=["profile"])

MAX_RESUME_BYTES = 5 * 1024 * 1024


async def _get_or_create_profile(db: AsyncSession, user_id: str) -> CandidateProfile:
    profile = await db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user_id))
    if profile is None:
        profile = CandidateProfile(user_id=user_id)
        db.add(profile)
        await db.commit()
        await db.refresh(profile)
    return profile


async def _build_profile_response(
    db: AsyncSession, profile: CandidateProfile, user: User | None = None
) -> ProfileResponse:
    if user is None:
        user = await db.get(User, profile.user_id)
    skills = (
        await db.scalars(select(CandidateSkill).where(CandidateSkill.user_id == profile.user_id))
    ).all()
    return ProfileResponse(
        id=profile.id,
        user_id=profile.user_id,
        email=user.email if user else "",
        full_name=user.full_name if user else "",
        headline=profile.headline,
        summary=profile.summary,
        experience_years=profile.experience_years,
        experience_level=profile.experience_level,
        phone=profile.phone,
        location=profile.location,
        education=profile.education,
        experience_history=profile.experience_history,
        portfolio_url=profile.portfolio_url,
        github_url=profile.github_url,
        linkedin_url=profile.linkedin_url,
        resume_filename=profile.resume_filename,
        resume_content_type=profile.resume_content_type,
        has_resume_file=bool(profile.resume_file_b64),
        resume_text=profile.resume_text,
        ats_report=profile.ats_report,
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


def _normalize_profile_url(raw: str | None) -> str | None:
    val = (raw or "").strip()
    if not val:
        return None
    if val.startswith(("http://", "https://")):
        return val
    if "." in val and not val.startswith("/"):
        return f"https://{val}"
    return val


@router.put("", response_model=ProfileResponse)
async def update_profile(
    payload: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProfileResponse:
    profile = await _get_or_create_profile(db, current_user.id)
    data = payload.model_dump()
    full_name = data.pop("full_name", None)
    if full_name is not None:
        current_user.full_name = full_name.strip()
    for link_field in ("portfolio_url", "github_url", "linkedin_url"):
        if link_field in data:
            data[link_field] = _normalize_profile_url(data[link_field])
    for field, value in data.items():
        setattr(profile, field, value)
    await db.commit()
    await db.refresh(profile)
    return await _build_profile_response(db, profile, current_user)


@router.post("/resume", response_model=ProfileResponse)
async def upload_resume(
    resume_text: str | None = Form(default=None),
    auto_fill: bool = Form(default=True),
    file: UploadFile | None = File(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProfileResponse:
    profile = await _get_or_create_profile(db, current_user.id)
    if file is not None:
        raw_bytes = await file.read()
        if len(raw_bytes) > MAX_RESUME_BYTES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Resume file exceeds 5 MB limit.",
            )
        extracted_text, detected_type = extract_text_from_resume(
            file.filename, file.content_type, raw_bytes
        )
        profile.resume_filename = file.filename
        profile.resume_content_type = detected_type
        profile.resume_file_b64 = base64.b64encode(raw_bytes).decode("ascii")
        if extracted_text.strip():
            profile.resume_text = extracted_text[:30000]

    if resume_text is not None:
        profile.resume_text = resume_text[:30000]

    if auto_fill and (profile.resume_text or "").strip():
        insights = await extract_profile_insights_with_llm(profile.resume_text)
        if not profile.headline and insights.get("headline"):
            profile.headline = insights["headline"]
        if not profile.summary and insights.get("summary"):
            profile.summary = insights["summary"]
        if not profile.phone and insights.get("phone"):
            profile.phone = insights["phone"]
        if not profile.linkedin_url and insights.get("linkedin_url"):
            profile.linkedin_url = insights["linkedin_url"]
        if not profile.github_url and insights.get("github_url"):
            profile.github_url = insights["github_url"]
        if not profile.portfolio_url and insights.get("portfolio_url"):
            profile.portfolio_url = insights["portfolio_url"]
        if not profile.location and insights.get("location"):
            profile.location = insights["location"]
        if profile.experience_years == 0.0 and insights.get("experience_years"):
            profile.experience_years = float(insights["experience_years"])

        existing_skills = {
            s.name.lower()
            for s in (
                await db.scalars(
                    select(CandidateSkill).where(CandidateSkill.user_id == current_user.id)
                )
            ).all()
        }
        for skill_name in insights.get("skills", [])[:20]:
            if skill_name.lower() not in existing_skills:
                db.add(
                    CandidateSkill(
                        user_id=current_user.id,
                        name=skill_name[:120],
                        category="technical",
                        proficiency="intermediate",
                        years_used=max(0.5, profile.experience_years or 1.0),
                    )
                )
                existing_skills.add(skill_name.lower())

    await db.flush()
    skills = (
        await db.scalars(select(CandidateSkill).where(CandidateSkill.user_id == current_user.id))
    ).all()
    if (profile.resume_text or "").strip():
        profile.ats_report = await analyze_resume_ats(
            profile.resume_text, profile, list(skills)
        )

    await db.commit()
    await db.refresh(profile)
    return await _build_profile_response(db, profile)


@router.get("/resume/download")
async def download_resume(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    profile = await _get_or_create_profile(db, current_user.id)
    if not profile.resume_file_b64:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No uploaded resume file found.",
        )
    raw = base64.b64decode(profile.resume_file_b64)
    filename = profile.resume_filename or "resume.pdf"
    media_type = profile.resume_content_type or "application/octet-stream"
    return Response(
        content=raw,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/ats/analyze")
async def run_ats_analysis(
    payload: ATSAnalyzeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    profile = await _get_or_create_profile(db, current_user.id)
    text_to_analyze = (payload.resume_text or profile.resume_text or "").strip()
    if not text_to_analyze:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload a resume file or provide resume text first.",
        )

    target_title = payload.target_job_title
    target_desc = payload.target_job_description
    if payload.target_job_url and not target_desc:
        try:
            scraped = await scrape_job_posting_from_url(payload.target_job_url)
            target_title = target_title or scraped.get("title")
            target_desc = scraped.get("description")
        except UnsafeURLError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    skills = (
        await db.scalars(select(CandidateSkill).where(CandidateSkill.user_id == current_user.id))
    ).all()
    report = await analyze_resume_ats(
        text_to_analyze,
        profile,
        list(skills),
        target_job_title=target_title,
        target_job_description=target_desc,
        target_job_url=payload.target_job_url,
    )
    profile.ats_report = report
    await db.commit()
    return report


@router.post("/ats-preview")
async def preview_public_resume_scan(
    file: UploadFile | None = File(default=None),
    resume_text: str | None = Form(default=None),
    target_job_title: str | None = Form(default=None),
    target_job_description: str | None = Form(default=None),
) -> dict[str, Any]:
    """Stateless public ATS resume scanner for landing-page visitors (PDF/DOCX/TXT, no DB write)."""
    max_public_bytes = 3 * 1024 * 1024
    extracted_text = (resume_text or "").strip()
    filename = "resume-text.txt"

    if file is not None:
        raw = await file.read()
        if len(raw) > max_public_bytes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Resume file exceeds 3 MB preview limit.",
            )
        filename = file.filename or "resume.pdf"
        extracted_text = extract_text_from_resume(raw, filename)

    if not extracted_text or len(extracted_text.strip()) < 40:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not extract readable text. Upload a text-based PDF, DOCX, or TXT resume.",
        )

    report = await analyze_resume_ats(
        extracted_text,
        None,
        [],
        target_job_title=target_job_title.strip() if target_job_title else None,
        target_job_description=target_job_description.strip() if target_job_description else None,
        use_llm=False,
    )
    preview_lines = [ln.strip() for ln in extracted_text.splitlines() if ln.strip()][:8]
    return {
        "filename": filename,
        "extracted_chars": len(extracted_text),
        "preview_lines": preview_lines,
        "ats_report": report,
    }
