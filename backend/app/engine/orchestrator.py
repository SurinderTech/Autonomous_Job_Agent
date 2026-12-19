from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decrypt_secret
from app.engine.auto_apply import execute_playwright_auto_apply, inspect_application_form
from app.engine.direct_agent import (
    draft_application_email,
    run_autonomous_discovery,
    scrape_job_posting_from_url,
)
from app.engine.matcher import evaluate_job_match
from app.engine.resume_tailor import tailor_resume_to_jd
from app.models.entities import (
    AgentActionLog,
    ApplicationTracking,
    CandidateProfile,
    CandidateSkill,
    Job,
    JobMatch,
    JobPreference,
    User,
    UserIntegration,
)
from app.notifications.email import send_job_application_email


async def _upsert_applied_tracking(
    db: AsyncSession, user_id: str, job_id: str, note: str
) -> None:
    now = datetime.now(timezone.utc)
    tracking = await db.scalar(
        select(ApplicationTracking).where(
            ApplicationTracking.user_id == user_id,
            ApplicationTracking.job_id == job_id,
        )
    )
    if tracking is None:
        db.add(
            ApplicationTracking(
                user_id=user_id,
                job_id=job_id,
                status="applied",
                notes=note,
                applied_at=now,
            )
        )
    else:
        tracking.status = "applied"
        tracking.notes = note or tracking.notes
        tracking.applied_at = tracking.applied_at or now
    await db.flush()


async def run_orchestrated_auto_applier(
    db: AsyncSession,
    user: User,
    *,
    keywords: list[str] | None = None,
    location: str | None = None,
    min_match_score: float = 70.0,
    max_applications: int = 3,
    run_discovery: bool = False,
    enable_email_apply: bool = True,
    enable_form_apply: bool = True,
    dry_run: bool = True,
    submit_forms: bool = False,
) -> dict[str, Any]:
    """
    Coordinate end-to-end live job discovery, HR email outreach, resume tailoring,
    and career-page Playwright form filling/submission for top unapplied matches.
    """
    discovery_summary: str | None = None
    if run_discovery:
        disc = await run_autonomous_discovery(
            db, user, keywords=keywords or [], location=location
        )
        discovery_summary = str(disc.get("summary") or "")

    profile = await db.scalar(
        select(CandidateProfile).where(CandidateProfile.user_id == user.id)
    )
    if profile is None:
        profile = CandidateProfile(user_id=user.id)
        db.add(profile)
        await db.flush()
    skills = list(
        (await db.scalars(select(CandidateSkill).where(CandidateSkill.user_id == user.id))).all()
    )
    prefs = await db.scalar(select(JobPreference).where(JobPreference.user_id == user.id))

    user_browserless_secret: str | None = None
    browser_row = await db.scalar(
        select(UserIntegration).where(
            UserIntegration.user_id == user.id,
            UserIntegration.provider == "browserless",
            UserIntegration.is_enabled.is_(True),
        )
    )
    if browser_row is not None:
        try:
            user_browserless_secret = decrypt_secret(browser_row.encrypted_key)
        except Exception:
            user_browserless_secret = None

    applied_job_ids = set(
        (
            await db.scalars(
                select(ApplicationTracking.job_id).where(
                    ApplicationTracking.user_id == user.id,
                    ApplicationTracking.status.in_(["applied", "interviewing", "rejected"]),
                )
            )
        ).all()
    )

    matched_rows = (
        await db.execute(
            select(JobMatch, Job)
            .join(Job, JobMatch.job_id == Job.id)
            .where(
                JobMatch.user_id == user.id,
                Job.is_active.is_(True),
                JobMatch.overall_score >= min_match_score,
            )
            .order_by(JobMatch.overall_score.desc())
            .limit(max_applications * 3)
        )
    ).all()

    candidates: list[tuple[Job, float]] = [
        (job, float(match.overall_score))
        for match, job in matched_rows
        if job.id not in applied_job_ids
    ][:max_applications]

    # Fallback: score recent active jobs on-the-fly if user has zero pre-scored matches above threshold
    if not candidates:
        recent_active = (
            await db.scalars(
                select(Job)
                .where(Job.is_active.is_(True))
                .order_by(Job.discovered_at.desc())
                .limit(15)
            )
        ).all()
        scored_fallback: list[tuple[Job, float]] = []
        for job in recent_active:
            if job.id in applied_job_ids:
                continue
            eval_res = await evaluate_job_match(job, profile, skills, prefs, allow_llm=False)
            if eval_res.overall_score >= min_match_score:
                scored_fallback.append((job, float(eval_res.overall_score)))
        scored_fallback.sort(key=lambda pair: pair[1], reverse=True)
        candidates = scored_fallback[:max_applications]

    emails_sent = 0
    forms_filled = 0
    forms_submitted = 0
    item_reports: list[dict[str, Any]] = []

    for job, score in candidates:
        steps: list[dict[str, Any]] = [
            {"stage": "match", "status": "done", "detail": f"{round(score)}% match score"}
        ]
        scraped_desc = job.description or ""
        recruiter_emails: list[str] = []
        apply_target = job.apply_url

        try:
            scraped = await scrape_job_posting_from_url(job.apply_url)
            recruiter_emails = list(scraped.get("recruiter_emails") or [])
            if scraped.get("description"):
                scraped_desc = str(scraped["description"])
            if scraped.get("apply_url"):
                apply_target = str(scraped["apply_url"])
            steps.append(
                {
                    "stage": "inspect",
                    "status": "done",
                    "detail": (
                        f"Found HR email: {recruiter_emails[0]}"
                        if recruiter_emails
                        else f"Detected career link ({apply_target[:60]})"
                    ),
                }
            )
        except Exception as exc:
            steps.append({"stage": "inspect", "status": "warning", "detail": str(exc)[:180]})

        tailored_b64: str | None = profile.resume_file_b64
        tailored_name: str | None = profile.resume_filename
        if (profile.resume_text or "").strip() or skills:
            try:
                tailored = await tailor_resume_to_jd(
                    user,
                    profile,
                    skills,
                    job_title=job.title,
                    company=job.company,
                    job_description=scraped_desc,
                )
                tailored_b64 = tailored.get("tailored_file_b64") or tailored_b64
                tailored_name = tailored.get("tailored_filename") or tailored_name
                steps.append(
                    {
                        "stage": "tailor_resume",
                        "status": "done",
                        "detail": tailored_name or "Tailored resume generated",
                    }
                )
            except Exception as exc:
                steps.append({"stage": "tailor_resume", "status": "warning", "detail": str(exc)[:160]})

        email_status = "skipped"
        recipient_email = recruiter_emails[0] if recruiter_emails else None
        email_subject: str | None = None

        if enable_email_apply and recipient_email:
            draft = await draft_application_email(
                user,
                profile,
                skills,
                job_title=job.title,
                company=job.company,
                job_description=scraped_desc,
            )
            email_subject = draft["subject"]
            if dry_run:
                email_status = "preview_ready"
                steps.append(
                    {
                        "stage": "hr_email",
                        "status": "preview",
                        "detail": f"Would send '{email_subject}' to {recipient_email}",
                    }
                )
            else:
                res = await send_job_application_email(
                    recipient_email=recipient_email,
                    subject=email_subject,
                    body_text=draft["body"],
                    candidate_name=user.full_name or user.email,
                    candidate_email=user.email,
                    resume_filename=tailored_name,
                    resume_file_b64=tailored_b64,
                )
                if res.success:
                    email_status = "sent"
                    emails_sent += 1
                    await _upsert_applied_tracking(
                        db,
                        user.id,
                        job.id,
                        f"Orchestrated HR Email sent to {recipient_email}",
                    )
                    steps.append(
                        {
                            "stage": "hr_email",
                            "status": "done",
                            "detail": f"Sent to {recipient_email}",
                        }
                    )
                else:
                    email_status = "failed"
                    steps.append(
                        {
                            "stage": "hr_email",
                            "status": "failed",
                            "detail": res.error or "Email send failed",
                        }
                    )
        elif enable_email_apply:
            steps.append(
                {
                    "stage": "hr_email",
                    "status": "skipped",
                    "detail": "No public HR email found on posting",
                }
            )

        form_status = "skipped"
        form_platform: str | None = None
        form_message: str | None = None
        if enable_form_apply:
            if dry_run:
                plan = await inspect_application_form(apply_target, user, profile, skills)
                form_platform = str(plan.get("platform") or "generic")
                form_status = "planned"
                forms_filled += 1
                form_message = f"Prepared {len(plan.get('fields') or [])} fields on {form_platform}"
                steps.append({"stage": "career_form", "status": "preview", "detail": form_message})
            else:
                auto_res = await execute_playwright_auto_apply(
                    apply_target,
                    user,
                    profile,
                    skills,
                    submit=submit_forms,
                    user_browserless_secret=user_browserless_secret,
                    custom_resume_b64=tailored_b64,
                    custom_resume_filename=tailored_name,
                )
                form_platform = str(auto_res.get("platform") or "generic")
                form_status = str(auto_res.get("status") or "planned")
                form_message = str(auto_res.get("message") or "")
                if auto_res.get("executed"):
                    forms_filled += 1
                if form_status == "submitted":
                    forms_submitted += 1
                    await _upsert_applied_tracking(
                        db,
                        user.id,
                        job.id,
                        f"Orchestrated Playwright Auto-Apply ({form_platform})",
                    )
                steps.append(
                    {
                        "stage": "career_form",
                        "status": "done" if auto_res.get("executed") else "planned",
                        "detail": form_message[:200],
                    }
                )

        item_reports.append(
            {
                "job_id": job.id,
                "title": job.title,
                "company": job.company,
                "match_score": round(score, 1),
                "apply_url": apply_target,
                "recipient_email": recipient_email,
                "email_subject": email_subject,
                "email_status": email_status,
                "form_platform": form_platform,
                "form_status": form_status,
                "form_message": form_message,
                "tailored_filename": tailored_name,
                "steps": steps,
            }
        )

    mode = "dry_run" if dry_run else ("live_submit" if submit_forms else "live_email_and_autofill")
    summary = (
        f"Orchestrator evaluated {len(item_reports)} job(s) in {mode} mode: "
        f"{emails_sent} HR email(s) sent, {forms_filled} form(s) auto-filled, "
        f"{forms_submitted} submitted."
    )
    log = AgentActionLog(
        user_id=user.id,
        action_type="orchestrated_apply",
        status="completed",
        summary=summary,
        steps=item_reports,
        payload={
            "mode": mode,
            "min_match_score": min_match_score,
            "emails_sent": emails_sent,
            "forms_filled": forms_filled,
            "forms_submitted": forms_submitted,
        },
    )
    db.add(log)
    await db.commit()
    await db.refresh(log)

    return {
        "run_id": log.id,
        "mode": mode,
        "status": "completed",
        "summary": summary,
        "discovery_summary": discovery_summary,
        "jobs_evaluated": len(item_reports),
        "emails_sent": emails_sent,
        "forms_filled": forms_filled,
        "forms_submitted": forms_submitted,
        "items": item_reports,
        "ran_at": log.created_at,
    }
