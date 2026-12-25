from datetime import datetime, timezone
import hashlib
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.security import decrypt_secret
from app.db.session import get_db
from app.engine.ats_analyzer import analyze_resume_ats
from app.engine.agent_chat import execute_universal_agent_chat
from app.engine.auto_apply import (
    execute_playwright_auto_apply,
    get_playwright_diagnostics,
    inspect_application_form,
)
from app.engine.deduplicator import upsert_canonical_job
from app.engine.direct_agent import (
    draft_application_email,
    run_autonomous_discovery,
    scrape_job_posting_from_url,
)
from app.engine.orchestrator import run_orchestrated_auto_applier
from app.engine.resume_tailor import tailor_resume_to_jd
from app.engine.url_security import UnsafeURLError
from app.models.entities import (
    AgentActionLog,
    ApplicationTracking,
    CandidateProfile,
    CandidateSkill,
    User,
    UserIntegration,
)
from app.notifications.dispatcher import dispatch_auto_apply_report
from app.notifications.email import (
    send_job_application_email,
    send_playwright_submission_receipt,
)
from app.schemas.api import (
    AgentChatRequest,
    AgentStartRequest,
    ApplyByEmailRequest,
    AutoApplyRequest,
    InspectJobUrlRequest,
    OrchestrateApplyRequest,
    TailorResumeRequest,
)
from app.sources.base import NormalizedJob

router = APIRouter(prefix="/agent", tags=["agent"])


async def _load_user_context(db: AsyncSession, user: User):
    profile = await db.scalar(
        select(CandidateProfile).where(CandidateProfile.user_id == user.id)
    )
    if profile is None:
        profile = CandidateProfile(user_id=user.id)
        db.add(profile)
        await db.commit()
        await db.refresh(profile)
    skills = list(
        (
            await db.scalars(select(CandidateSkill).where(CandidateSkill.user_id == user.id))
        ).all()
    )
    return profile, skills


async def _record_applied_job(
    db: AsyncSession,
    user: User,
    *,
    title: str,
    company: str,
    apply_url: str,
    description: str = "",
    notes: str = "",
) -> str:
    ext_id = hashlib.sha256(apply_url.encode("utf-8")).hexdigest()[:24]
    norm = NormalizedJob(
        external_id=ext_id,
        title=title or "Target Role",
        company=company or "Direct Career Page",
        description=description,
        source="direct_agent",
        apply_url=apply_url,
    )
    job, _ = await upsert_canonical_job(db, norm, source_id=None)
    tracking = await db.scalar(
        select(ApplicationTracking).where(
            ApplicationTracking.user_id == user.id,
            ApplicationTracking.job_id == job.id,
        )
    )
    now = datetime.now(timezone.utc)
    if tracking is None:
        tracking = ApplicationTracking(
            user_id=user.id,
            job_id=job.id,
            status="applied",
            notes=notes,
            applied_at=now,
        )
        db.add(tracking)
    else:
        tracking.status = "applied"
        tracking.notes = notes or tracking.notes
        tracking.applied_at = tracking.applied_at or now
    await db.flush()
    return job.id


@router.post("/start")
async def start_autonomous_agent(
    payload: AgentStartRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    return await run_autonomous_discovery(
        db,
        current_user,
        keywords=payload.keywords,
        location=payload.location,
        workplace_mode=payload.workplace_mode,
        country=payload.country,
        state=payload.state,
        radius_km=payload.radius_km,
        auto_apply=payload.auto_apply,
        source_adapters=payload.source_adapters or None,
    )


@router.post("/orchestrate")
async def orchestrate_auto_apply(
    payload: OrchestrateApplyRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    return await run_orchestrated_auto_applier(
        db,
        current_user,
        keywords=payload.keywords,
        location=payload.location,
        min_match_score=payload.min_match_score,
        max_applications=payload.max_applications,
        run_discovery=payload.run_discovery,
        enable_email_apply=payload.enable_email_apply,
        enable_form_apply=payload.enable_form_apply,
        dry_run=payload.dry_run,
        submit_forms=payload.submit_forms,
        restrict_to_resume_roles=payload.restrict_to_resume_roles,
    )


@router.get("/playwright-status")
async def playwright_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user_browserless_secret = None
    browser_row = await db.scalar(
        select(UserIntegration).where(
            UserIntegration.user_id == current_user.id,
            UserIntegration.provider == "browserless",
            UserIntegration.is_enabled.is_(True),
        )
    )
    if browser_row is not None:
        try:
            user_browserless_secret = decrypt_secret(browser_row.encrypted_key)
        except Exception:
            user_browserless_secret = None
    return get_playwright_diagnostics(user_browserless_secret)


@router.post("/chat")
async def universal_agent_chat(
    payload: AgentChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    return await execute_universal_agent_chat(
        db,
        current_user,
        message=payload.message,
        auto_apply_mode=payload.auto_apply_mode,
    )


@router.post("/inspect-url")
async def inspect_job_url(
    payload: InspectJobUrlRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    profile, skills = await _load_user_context(db, current_user)
    try:
        scraped = await scrape_job_posting_from_url(payload.url)
    except UnsafeURLError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    description = (payload.custom_description or "").strip() or scraped["description"]
    ats_analysis = None
    if (profile.resume_text or "").strip():
        ats_analysis = await analyze_resume_ats(
            profile.resume_text,
            profile,
            skills,
            target_job_title=scraped["title"],
            target_job_description=description,
            target_job_url=scraped["url"],
        )

    email_draft = await draft_application_email(
        current_user,
        profile,
        skills,
        job_title=scraped["title"],
        company=scraped["company"],
        job_description=description,
        custom_notes=payload.custom_notes,
    )

    try:
        form_plan = await inspect_application_form(
            scraped.get("apply_url") or scraped["url"],
            current_user,
            profile,
            skills,
        )
    except UnsafeURLError:
        form_plan = {"url": scraped["url"], "platform": "generic", "fields": [], "steps": []}

    tailored_resume = None
    if payload.auto_tailor and ((profile.resume_text or "").strip() or skills):
        tailored_resume = await tailor_resume_to_jd(
            current_user,
            profile,
            skills,
            job_title=scraped["title"],
            company=scraped["company"],
            job_description=description,
        )

    return {
        "job": {**scraped, "description": description},
        "ats_analysis": ats_analysis,
        "email_draft": email_draft,
        "tailored_resume": tailored_resume,
        "form_plan": form_plan,
        "has_resume_file": bool(profile.resume_file_b64),
        "resume_filename": profile.resume_filename,
    }


@router.post("/tailor-resume")
async def tailor_resume_endpoint(
    payload: TailorResumeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    profile, skills = await _load_user_context(db, current_user)
    if not (profile.resume_text or "").strip() and not skills:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload a resume or add skills first so the agent can tailor your resume.",
        )

    title = payload.job_title
    company = payload.company
    description = payload.job_description.strip()
    if payload.url and not description:
        try:
            scraped = await scrape_job_posting_from_url(payload.url)
            title = scraped.get("title") or title
            company = scraped.get("company") or company
            description = scraped.get("description") or description
        except UnsafeURLError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return await tailor_resume_to_jd(
        current_user,
        profile,
        skills,
        job_title=title,
        company=company,
        job_description=description,
    )


@router.post("/apply-email")
async def apply_via_email(
    payload: ApplyByEmailRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    profile, _ = await _load_user_context(db, current_user)
    attachment_b64 = None
    attachment_name = None
    if payload.attach_resume:
        if payload.custom_attachment_b64 and payload.custom_attachment_filename:
            attachment_b64 = payload.custom_attachment_b64
            attachment_name = payload.custom_attachment_filename
        elif profile.resume_file_b64:
            attachment_b64 = profile.resume_file_b64
            attachment_name = profile.resume_filename or "resume.pdf"

    result = await send_job_application_email(
        recipient_email=str(payload.recipient_email),
        subject=payload.subject,
        body_text=payload.body,
        candidate_name=current_user.full_name or current_user.email,
        candidate_email=current_user.email,
        resume_filename=attachment_name,
        resume_file_b64=attachment_b64,
    )

    target_url = (payload.url or f"mailto:{payload.recipient_email}").strip()
    job_id = None
    if result.success and target_url.startswith(("http://", "https://")):
        job_id = await _record_applied_job(
            db,
            current_user,
            title=payload.job_title,
            company=payload.company,
            apply_url=target_url,
            notes=f"Applied via Email ({payload.recipient_email})",
        )

    action_log = AgentActionLog(
        user_id=current_user.id,
        action_type="email_apply",
        target_url=target_url,
        job_title=payload.job_title,
        company=payload.company,
        recipient_email=str(payload.recipient_email),
        status="sent" if result.success else "failed",
        summary=(
            f"Sent application email with {attachment_name or 'no file'} to {payload.recipient_email}"
            if result.success
            else f"Email delivery failed: {result.error}"
        ),
        steps=[
            {"step": 1, "action": "draft_email", "status": "done", "detail": payload.subject},
            {
                "step": 2,
                "action": "attach_resume",
                "status": "done" if attachment_b64 else "skipped",
                "detail": attachment_name or "No resume file attached",
            },
            {
                "step": 3,
                "action": "send_brevo",
                "status": "done" if result.success else "failed",
                "detail": result.provider_message_id or result.error or "",
            },
        ],
        payload={
            "job_id": job_id,
            "attached_resume": bool(attachment_b64),
            "attachment_name": attachment_name,
            "provider_message_id": result.provider_message_id,
            "bcc_copy": bool(current_user.email and str(payload.recipient_email).lower() != current_user.email.lower()),
        },
    )
    db.add(action_log)
    await db.commit()
    await db.refresh(action_log)

    if not result.success:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=result.error or "Failed to send application email.",
        )

    report_notifications = await dispatch_auto_apply_report(
        db,
        current_user,
        items=[
            {
                "job_id": job_id or "",
                "title": payload.job_title,
                "company": payload.company,
                "match_score": "Direct",
                "apply_url": target_url,
                "recipient_email": str(payload.recipient_email),
                "email_status": "sent",
                "form_status": "n/a",
                "form_platform": "email",
                "tailored_filename": attachment_name or "Master Resume",
            }
        ],
        summary=f"HR application email sent to {payload.recipient_email} for {payload.job_title} at {payload.company}.",
        emails_sent=1,
        forms_submitted=0,
    )
    await db.commit()

    return {
        "ok": True,
        "action_id": action_log.id,
        "job_id": job_id,
        "provider_message_id": result.provider_message_id,
        "attached_resume": bool(attachment_b64),
        "resume_filename": attachment_name,
        "bcc_sent_to": current_user.email,
        "report_notifications": report_notifications,
        "message": f"Application email sent to {payload.recipient_email} (Gmail & WhatsApp report dispatched).",
    }


@router.post("/auto-apply")
async def run_auto_apply(
    payload: AutoApplyRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    profile, skills = await _load_user_context(db, current_user)
    user_browserless_secret = None
    browser_row = await db.scalar(
        select(UserIntegration).where(
            UserIntegration.user_id == current_user.id,
            UserIntegration.provider == "browserless",
            UserIntegration.is_enabled.is_(True),
        )
    )
    if browser_row is not None:
        try:
            user_browserless_secret = decrypt_secret(browser_row.encrypted_key)
        except Exception:
            user_browserless_secret = None

    try:
        result = await execute_playwright_auto_apply(
            payload.url,
            current_user,
            profile,
            skills,
            custom_answers=payload.custom_answers,
            submit=payload.submit,
            user_browserless_secret=user_browserless_secret,
            custom_resume_b64=payload.custom_resume_b64,
            custom_resume_filename=payload.custom_resume_filename,
        )
    except UnsafeURLError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    job_id = None
    receipt_sent = False
    receipt_msg_id: str | None = None
    if result.get("status") == "submitted":
        role_title = "Auto-Applied Role"
        company_name = result.get("platform", "career_page").title()
        job_id = await _record_applied_job(
            db,
            current_user,
            title=role_title,
            company=company_name,
            apply_url=result["url"],
            notes="Submitted via Playwright Auto-Apply",
        )
        receipt = await send_playwright_submission_receipt(
            current_user.email,
            job_title=role_title,
            company=company_name,
            apply_url=result["url"],
            platform=str(result.get("platform") or "generic"),
            resume_filename=payload.custom_resume_filename or profile.resume_filename,
            steps=result.get("steps"),
        )
        receipt_sent = receipt.success
        receipt_msg_id = receipt.provider_message_id
        await dispatch_auto_apply_report(
            db,
            current_user,
            items=[
                {
                    "job_id": job_id or "",
                    "title": role_title,
                    "company": company_name,
                    "match_score": "Auto-Apply",
                    "apply_url": result["url"],
                    "recipient_email": None,
                    "email_status": "n/a",
                    "form_status": "submitted",
                    "form_platform": str(result.get("platform") or "career_page"),
                    "tailored_filename": payload.custom_resume_filename or profile.resume_filename or "Master Resume",
                }
            ],
            summary=f"Playwright application submitted on {result.get('platform') or 'career page'} ({result['url']}).",
            emails_sent=0,
            forms_submitted=1,
        )

    log = AgentActionLog(
        user_id=current_user.id,
        action_type="auto_apply",
        target_url=result["url"],
        company=result.get("platform"),
        recipient_email=current_user.email if receipt_sent else None,
        status=result["status"],
        summary=result.get("message", ""),
        steps=result.get("steps", []),
        payload={
            "job_id": job_id,
            "fields": result.get("fields", []),
            "executed": result.get("executed", False),
            "receipt_sent": receipt_sent,
            "provider_message_id": receipt_msg_id,
        },
        screenshot_b64=result.get("screenshot_b64"),
    )
    db.add(log)
    await db.commit()
    await db.refresh(log)

    return {
        **result,
        "action_id": log.id,
        "job_id": job_id,
        "receipt_email_sent": receipt_sent,
        "receipt_message_id": receipt_msg_id,
    }


@router.get("/history")
async def get_agent_history(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = (
        await db.scalars(
            select(AgentActionLog)
            .where(AgentActionLog.user_id == current_user.id)
            .order_by(AgentActionLog.created_at.desc())
            .limit(20)
        )
    ).all()
    return [
        {
            "id": r.id,
            "action_type": r.action_type,
            "target_url": r.target_url,
            "job_title": r.job_title,
            "company": r.company,
            "recipient_email": r.recipient_email,
            "status": r.status,
            "summary": r.summary,
            "steps": r.steps,
            "has_screenshot": bool(r.screenshot_b64),
            "created_at": r.created_at,
        }
        for r in rows
    ]
