from datetime import datetime, timezone
import re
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
from app.notifications.dispatcher import dispatch_auto_apply_report
from app.notifications.email import (
    send_job_application_email,
    send_playwright_submission_receipt,
)

ROLE_GENERIC_WORDS = {
    "a",
    "an",
    "and",
    "associate",
    "developer",
    "engineer",
    "for",
    "i",
    "ii",
    "iii",
    "in",
    "intern",
    "jr",
    "junior",
    "lead",
    "manager",
    "mid",
    "of",
    "on",
    "or",
    "principal",
    "programmer",
    "remote",
    "senior",
    "specialist",
    "sr",
    "staff",
    "the",
    "to",
    "trainee",
    "with",
}

KNOWN_ROLE_PHRASES = (
    "full stack",
    "fullstack",
    "full-stack",
    "backend",
    "back-end",
    "frontend",
    "front-end",
    "software engineer",
    "software developer",
    "web developer",
    "python developer",
    "python engineer",
    "fastapi",
    "ai engineer",
    "ml engineer",
    "machine learning",
    "deep learning",
    "data scientist",
    "data engineer",
    "data analyst",
    "business analyst",
    "devops",
    "site reliability",
    "sre",
    "cloud engineer",
    "platform engineer",
    "security engineer",
    "cybersecurity",
    "mobile developer",
    "android",
    "ios",
    "react",
    "next.js",
    "node.js",
    "java developer",
    "golang",
    "qa engineer",
    "test engineer",
    "automation engineer",
    "product manager",
    "project manager",
    "ui/ux",
    "ux designer",
)


def extract_resume_roles(
    profile: CandidateProfile | None,
    prefs: JobPreference | None = None,
) -> list[str]:
    """Extract normalized target roles listed in the user's resume, headline, and experience history."""
    roles: list[str] = []
    seen: set[str] = set()

    def _add(val: str | None) -> None:
        cleaned = re.sub(r"\s+", " ", (val or "").strip())
        if len(cleaned) >= 2 and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            roles.append(cleaned)

    if profile is not None:
        if profile.headline:
            for part in re.split(r"[|/,&•\-]+", profile.headline):
                _add(part)
        if isinstance(profile.experience_history, list):
            for entry in profile.experience_history:
                if isinstance(entry, dict):
                    _add(str(entry.get("role") or entry.get("title") or ""))
        if profile.resume_text:
            top_text = "\n".join(profile.resume_text.splitlines()[:45]).lower()
            for phrase in KNOWN_ROLE_PHRASES:
                if phrase in top_text:
                    _add(phrase)

    if prefs is not None and isinstance(prefs.target_roles, list):
        for role in prefs.target_roles:
            _add(str(role))

    return roles


def job_matches_resume_roles(job: Job, resume_roles: list[str]) -> tuple[bool, str]:
    """Verify whether a job title aligns with at least one role listed on the candidate's resume."""
    if not resume_roles:
        return (
            False,
            "No roles detected on your resume or headline yet. Upload your resume or set your headline first.",
        )

    title_lower = (job.title or "").lower()
    normalized_title = title_lower.replace("-", " ")
    title_words = set(re.findall(r"[a-z0-9\+\.#]+", normalized_title))

    for role in resume_roles:
        r_low = role.lower().replace("-", " ").strip()
        if not r_low:
            continue
        if r_low in normalized_title:
            return True, f"Matches resume role '{role}'"
        role_tokens = [
            tok
            for tok in re.findall(r"[a-z0-9\+\.#]+", r_low)
            if tok not in ROLE_GENERIC_WORDS and len(tok) >= 2
        ]
        if role_tokens and any(tok in title_words for tok in role_tokens):
            matched_tok = next(tok for tok in role_tokens if tok in title_words)
            return True, f"Matches resume role focus '{matched_tok}' from '{role}'"
        if r_low in {"software engineer", "software developer"} and any(
            kw in normalized_title for kw in ("software engineer", "software developer", "swe")
        ):
            return True, f"Matches resume role '{role}'"

    return (
        False,
        f"Title '{job.title}' does not align with resume roles ({', '.join(resume_roles[:4])})",
    )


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
    restrict_to_resume_roles: bool = True,
) -> dict[str, Any]:
    """
    Coordinate end-to-end live job discovery, resume-role filtering (>70%), HR email
    outreach, resume tailoring, and career-page Playwright form filling/submission.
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
    resume_roles = extract_resume_roles(profile, prefs)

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
            .limit(max_applications * 6)
        )
    ).all()

    candidates: list[tuple[Job, float, str]] = []
    skipped_role_mismatch: list[dict[str, str]] = []

    for match, job in matched_rows:
        if job.id in applied_job_ids:
            continue
        if restrict_to_resume_roles:
            role_ok, role_reason = job_matches_resume_roles(job, resume_roles)
            if not role_ok:
                skipped_role_mismatch.append(
                    {"title": job.title, "company": job.company, "reason": role_reason}
                )
                continue
        else:
            role_reason = "Role restriction disabled"
        candidates.append((job, float(match.overall_score), role_reason))
        if len(candidates) >= max_applications:
            break

    # Fallback: score recent active jobs on-the-fly if pre-scored matches yielded zero candidates
    if not candidates:
        recent_active = (
            await db.scalars(
                select(Job)
                .where(Job.is_active.is_(True))
                .order_by(Job.discovered_at.desc())
                .limit(25)
            )
        ).all()
        scored_fallback: list[tuple[Job, float, str]] = []
        for job in recent_active:
            if job.id in applied_job_ids:
                continue
            role_reason = "Role restriction disabled"
            if restrict_to_resume_roles:
                role_ok, role_reason = job_matches_resume_roles(job, resume_roles)
                if not role_ok:
                    skipped_role_mismatch.append(
                        {"title": job.title, "company": job.company, "reason": role_reason}
                    )
                    continue
            eval_res = await evaluate_job_match(job, profile, skills, prefs, allow_llm=False)
            if eval_res.overall_score >= min_match_score:
                scored_fallback.append((job, float(eval_res.overall_score), role_reason))
        scored_fallback.sort(key=lambda pair: pair[1], reverse=True)
        candidates = scored_fallback[:max_applications]

    emails_sent = 0
    forms_filled = 0
    forms_submitted = 0
    item_reports: list[dict[str, Any]] = []

    for job, score, role_reason in candidates:
        steps: list[dict[str, Any]] = [
            {
                "stage": "match",
                "status": "done",
                "detail": f"{round(score)}% match · {role_reason}",
            }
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

        has_master_file = bool(profile.resume_file_b64 and profile.resume_filename)
        tailored_b64: str | None = profile.resume_file_b64
        tailored_name: str | None = profile.resume_filename
        if has_master_file:
            steps.append(
                {
                    "stage": "master_resume",
                    "status": "done",
                    "detail": f"Using uploaded resume: {tailored_name}",
                }
            )
        elif (profile.resume_text or "").strip() or skills:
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
                    receipt = await send_playwright_submission_receipt(
                        user.email,
                        job_title=job.title,
                        company=job.company,
                        apply_url=apply_target,
                        platform=form_platform,
                        resume_filename=tailored_name,
                        steps=auto_res.get("steps"),
                    )
                    db.add(
                        AgentActionLog(
                            user_id=user.id,
                            action_type="auto_apply",
                            target_url=apply_target,
                            job_title=job.title,
                            company=job.company,
                            recipient_email=user.email if receipt.success else None,
                            status="submitted",
                            summary=f"Orchestrated Playwright form submitted for {job.title} @ {job.company}",
                            steps=auto_res.get("steps") or [],
                            payload={
                                "job_id": job.id,
                                "executed": True,
                                "receipt_sent": receipt.success,
                                "provider_message_id": receipt.provider_message_id,
                            },
                            screenshot_b64=auto_res.get("screenshot_b64"),
                        )
                    )
                steps.append(
                    {
                        "stage": "career_form",
                        "status": "done"
                        if auto_res.get("executed")
                        else ("failed" if form_status in {"playwright_error", "cloud_browser_token_required"} else "planned"),
                        "detail": form_message[:200],
                    }
                )

        item_reports.append(
            {
                "job_id": job.id,
                "title": job.title,
                "company": job.company,
                "match_score": round(score, 1),
                "role_match_reason": role_reason,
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
        f"Orchestrator evaluated {len(item_reports)} job(s) >= {int(min_match_score)}% "
        f"({'resume roles only' if restrict_to_resume_roles else 'all roles'}) in {mode} mode: "
        f"{emails_sent} HR email(s) sent, {forms_filled} form(s) auto-filled, "
        f"{forms_submitted} submitted, {len(skipped_role_mismatch)} off-role skipped."
    )

    report_notifications: dict[str, object] = {
        "email_sent": False,
        "whatsapp_sent": False,
    }
    if not dry_run and item_reports:
        report_notifications = await dispatch_auto_apply_report(
            db,
            user,
            items=item_reports,
            summary=summary,
            emails_sent=emails_sent,
            forms_submitted=forms_submitted,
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
            "restrict_to_resume_roles": restrict_to_resume_roles,
            "resume_roles_detected": resume_roles[:8],
            "emails_sent": emails_sent,
            "forms_filled": forms_filled,
            "forms_submitted": forms_submitted,
            "skipped_role_mismatch_count": len(skipped_role_mismatch),
            "report_notifications": report_notifications,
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
        "resume_roles_detected": resume_roles[:8],
        "skipped_role_mismatch": skipped_role_mismatch[:10],
        "jobs_evaluated": len(item_reports),
        "emails_sent": emails_sent,
        "forms_filled": forms_filled,
        "forms_submitted": forms_submitted,
        "report_notifications": report_notifications,
        "items": item_reports,
        "ran_at": log.created_at,
    }
