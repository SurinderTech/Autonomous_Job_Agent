from datetime import datetime, timezone
import re
from typing import Any

from rapidfuzz import fuzz
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import decrypt_secret
from app.engine.ats_analyzer import analyze_resume_ats
from app.engine.auto_apply import execute_playwright_auto_apply, get_playwright_diagnostics
from app.engine.direct_agent import (
    draft_application_email,
    run_autonomous_discovery,
    scrape_job_posting_from_url,
)
from app.engine.orchestrator import (
    _upsert_applied_tracking,
    extract_resume_roles,
    run_orchestrated_auto_applier,
)
from app.engine.pipeline import run_source_crawl
from app.engine.resume_tailor import tailor_resume_to_jd
from app.models.entities import (
    AgentActionLog,
    ApplicationTracking,
    CandidateProfile,
    CandidateSkill,
    Job,
    JobMatch,
    JobPreference,
    JobSource,
    SourceMonitor,
    User,
    UserIntegration,
)
from app.notifications.email import (
    send_job_application_email,
    send_playwright_submission_receipt,
)
from app.sources.registry import ADAPTER_REGISTRY, get_source_adapter
from app.sources.seed import seed_default_sources

URL_REGEX = re.compile(r"https?://[^\s<>\"']+")
EMAIL_REGEX = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")


async def _load_user_chat_state(db: AsyncSession, user: User) -> tuple[CandidateProfile, list[CandidateSkill], JobPreference | None, str | None]:
    profile = await db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user.id))
    if profile is None:
        profile = CandidateProfile(user_id=user.id)
        db.add(profile)
        await db.commit()
        await db.refresh(profile)
    skills = list((await db.scalars(select(CandidateSkill).where(CandidateSkill.user_id == user.id))).all())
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
    return profile, skills, prefs, user_browserless_secret


def _extract_threshold(text: str, default: float = 70.0) -> float:
    m = re.search(r"(\d{2,3})\s*%", text)
    if m:
        return min(100.0, max(50.0, float(m.group(1))))
    return default


def _extract_keywords_from_prompt(text: str, fallback: list[str]) -> list[str]:
    m = re.search(r"(?:for|search|find|jobs\s+in|roles\s+for)\s+([A-Za-z0-9\+\.#,\s]{3,60})", text, re.I)
    if m:
        raw = m.group(1)
        cleaned = re.split(r"\b(?:and|above|over|with|on|from|auto)\b", raw, flags=re.I)[0]
        parts = [p.strip(" ,.") for p in re.split(r"[,/&]+", cleaned) if len(p.strip(" ,.")) >= 2]
        if parts:
            return parts[:5]
    return fallback[:4] if fallback else ["Python", "Software Engineer"]


def _clean_job_query_text(text: str) -> str:
    cleaned = re.sub(r"\b\d{1,3}\s*%\s*(?:match)?\b", " ", text, flags=re.I)
    cleaned = re.sub(
        r"\b(apply\s+for\s+this|apply\s+to\s+this|apply\s+this|apply\s+now|apply\s+for|apply\s+to|apply|submit|please|can\s+you|mail|email\s+hr)\b",
        " ",
        cleaned,
        flags=re.I,
    )
    return re.sub(r"\s+", " ", cleaned).strip(" ,.-:")


async def _find_matching_active_job(db: AsyncSession, text: str) -> Job | None:
    query = _clean_job_query_text(text)
    if len(query) < 4:
        return None
    q_low = query.lower()
    q_tokens = [tok for tok in re.findall(r"[a-z0-9\+\.#]+", q_low) if len(tok) >= 2]
    jobs = (
        await db.scalars(
            select(Job).where(Job.is_active.is_(True)).order_by(Job.discovered_at.desc()).limit(300)
        )
    ).all()
    best_job: Job | None = None
    best_score = 0.0
    for job in jobs:
        haystack = f"{job.title} {job.company} {job.primary_source}".lower()
        title_low = job.title.lower()
        token_hits = sum(1 for tok in q_tokens if tok in haystack)
        ratio = fuzz.token_set_ratio(q_low, f"{job.title} {job.company}".lower())
        if title_low in q_low:
            ratio = max(ratio, 98.0)
        if token_hits >= 2 or ratio >= 78.0:
            score = ratio + token_hits * 4.0
            if score > best_score:
                best_score = score
                best_job = job
    return best_job if best_score >= 68.0 else None


def _extract_profile_links_from_message(text: str) -> dict[str, str]:
    """Extract GitHub, LinkedIn, and Portfolio links when the user shares profile URLs in chat."""
    candidates = re.findall(
        r"(?:https?://)?(?:www\.)?(?:github\.com|linkedin\.com)/[^\s<>\"')]+|https?://[^\s<>\"')]+",
        text,
        flags=re.I,
    )
    extracted: dict[str, str] = {}
    for raw in candidates:
        u = raw.strip().rstrip(".,;)>]\"'")
        if not u.startswith(("http://", "https://")):
            u = f"https://{u}"
        low = u.lower()
        if "github.com/" in low and "github_url" not in extracted:
            extracted["github_url"] = u
        elif "linkedin.com/in/" in low and "linkedin_url" not in extracted:
            extracted["linkedin_url"] = u
        elif (
            "linkedin.com" not in low
            and "github.com" not in low
            and not any(
                board in low
                for board in (
                    "greenhouse.io",
                    "lever.co",
                    "ashbyhq.com",
                    "workable.com",
                    "smartrecruiters.com",
                    "recruitee.com",
                    "lnkd.in",
                )
            )
            and "portfolio_url" not in extracted
        ):
            extracted["portfolio_url"] = u
    return extracted


def _is_profile_link_update_intent(text: str, low: str, found_links: dict[str, str]) -> bool:
    if not found_links:
        return False
    job_action_words = ("inspect", "scrape", "job post", "hiring post", "jobs/", "/posts/", "apply for this", "email hr")
    if any(w in low for w in job_action_words):
        return False
    has_profile_hint = any(
        w in low
        for w in ("my github", "my linkedin", "my portfolio", "save my", "update my", "add my", "remember my", "github", "linkedin", "portfolio")
    )
    only_profile_domains = all(k in ("github_url", "linkedin_url") for k in found_links)
    return has_profile_hint or only_profile_domains


async def execute_universal_agent_chat(
    db: AsyncSession,
    user: User,
    *,
    message: str,
    auto_apply_mode: bool = False,
) -> dict[str, Any]:
    """
    Universal Agent Command Router: executes real discovery, ATS checks, source syncing,
    URL inspection, HR email outreach, Playwright checks, and >=70% resume-role Auto-Apply.
    """
    text = (message or "").strip()
    low = text.lower()
    profile, skills, prefs, browser_secret = await _load_user_chat_state(db, user)
    resume_roles = extract_resume_roles(profile, prefs)
    pw_diag = get_playwright_diagnostics(browser_secret)

    actions_taken: list[dict[str, Any]] = []
    cards: list[dict[str, Any]] = []
    suggested_links: list[dict[str, str]] = []
    reply_lines: list[str] = []

    profile_links_in_msg = _extract_profile_links_from_message(text)
    if _is_profile_link_update_intent(text, low, profile_links_in_msg):
        updated_labels: list[str] = []
        if "github_url" in profile_links_in_msg:
            profile.github_url = profile_links_in_msg["github_url"]
            updated_labels.append(f"GitHub: `{profile.github_url}`")
        if "linkedin_url" in profile_links_in_msg:
            profile.linkedin_url = profile_links_in_msg["linkedin_url"]
            updated_labels.append(f"LinkedIn: `{profile.linkedin_url}`")
        if "portfolio_url" in profile_links_in_msg:
            profile.portfolio_url = profile_links_in_msg["portfolio_url"]
            updated_labels.append(f"Portfolio: `{profile.portfolio_url}`")
        await db.commit()
        await db.refresh(profile)
        db.add(
            AgentActionLog(
                user_id=user.id,
                action_type="update_links",
                status="done",
                summary="Updated candidate GitHub/LinkedIn/Portfolio links via chat.",
                steps=profile_links_in_msg,
            )
        )
        await db.commit()
        actions_taken.append({"tool": "save_profile_links", "status": "done", "detail": ", ".join(profile_links_in_msg.keys())})
        all_saved = [
            f"- GitHub: `{profile.github_url}`" if profile.github_url else "- GitHub: not set",
            f"- LinkedIn: `{profile.linkedin_url}`" if profile.linkedin_url else "- LinkedIn: not set",
            f"- Portfolio: `{profile.portfolio_url}`" if profile.portfolio_url else "- Portfolio: not set",
        ]
        return {
            "reply": (
                "Saved your profile links — the agent will automatically use them in every HR email, "
                "tailored `.docx` resume, and Playwright form application:\n"
                + "\n".join(all_saved)
            ),
            "intent": "save_profile_links",
            "actions_taken": actions_taken,
            "cards": [],
            "suggested_links": [
                {"label": "Agent Studio", "href": "/agent"},
                {"label": "Resume & ATS", "href": "/profile"},
            ],
            "playwright_status": pw_diag,
        }

    urls = URL_REGEX.findall(text)
    explicit_emails = EMAIL_REGEX.findall(text)

    # 1. URL Inspection / Direct Email / Direct Playwright Auto-Apply
    if urls:
        target_url = urls[0].rstrip(".,;)")
        try:
            scraped = await scrape_job_posting_from_url(target_url)
            actions_taken.append({"tool": "scrape_job_url", "status": "done", "detail": f"{scraped['title']} @ {scraped['company']}"})
            draft = await draft_application_email(
                user, profile, skills,
                job_title=scraped["title"], company=scraped["company"],
                job_description=scraped["description"],
            )
            recipient = explicit_emails[0] if explicit_emails else (scraped["recruiter_emails"][0] if scraped["recruiter_emails"] else None)
            has_master_file = bool(profile.resume_file_b64 and profile.resume_filename)
            tailored = None
            if not has_master_file and ((profile.resume_text or "").strip() or skills):
                tailored = await tailor_resume_to_jd(
                    user, profile, skills,
                    job_title=scraped["title"], company=scraped["company"],
                    job_description=scraped["description"],
                )
                actions_taken.append({"tool": "tailor_resume", "status": "done", "detail": tailored["tailored_filename"]})

            chosen_name = profile.resume_filename if has_master_file else (tailored["tailored_filename"] if tailored else profile.resume_filename)
            chosen_b64 = profile.resume_file_b64 if has_master_file else (tailored["tailored_file_b64"] if tailored else profile.resume_file_b64)
            if has_master_file:
                actions_taken.append({"tool": "master_resume", "status": "done", "detail": chosen_name})

            wants_send = any(w in low for w in ("send", "email", "mail")) and recipient
            wants_auto = auto_apply_mode or any(w in low for w in ("apply", "fill", "playwright", "submit"))
            reply_lines.append(f"Inspected **{scraped['title']}** at **{scraped['company']}**.")

            if wants_send and recipient:
                email_res = await send_job_application_email(
                    recipient_email=recipient,
                    subject=draft["subject"],
                    body_text=draft["body"],
                    candidate_name=user.full_name or user.email,
                    candidate_email=user.email,
                    resume_filename=chosen_name,
                    resume_file_b64=chosen_b64,
                )
                actions_taken.append({
                    "tool": "send_hr_email",
                    "status": "done" if email_res.success else "failed",
                    "detail": f"To {recipient}" if email_res.success else (email_res.error or "Failed"),
                })
                reply_lines.append(
                    f"HR email sent to `{recipient}`." if email_res.success else f"Email send failed: {email_res.error}"
                )

            if wants_auto:
                pw_res = await execute_playwright_auto_apply(
                    scraped.get("apply_url") or target_url,
                    user,
                    profile,
                    skills,
                    submit=("submit" in low),
                    user_browserless_secret=browser_secret,
                    custom_resume_b64=chosen_b64,
                    custom_resume_filename=chosen_name,
                )
                actions_taken.append({
                    "tool": "playwright_auto_apply",
                    "status": "done" if pw_res.get("executed") else "failed",
                    "detail": pw_res.get("message", pw_res.get("status", "")),
                })
                if pw_res.get("status") == "submitted":
                    receipt = await send_playwright_submission_receipt(
                        user.email,
                        job_title=scraped["title"],
                        company=scraped["company"],
                        apply_url=scraped.get("apply_url") or target_url,
                        platform=str(pw_res.get("platform") or "generic"),
                        resume_filename=chosen_name,
                        steps=pw_res.get("steps"),
                    )
                    if receipt.success:
                        actions_taken.append({
                            "tool": "submission_receipt_email",
                            "status": "done",
                            "detail": f"Confirmation sent to {user.email}",
                        })
                reply_lines.append(f"Playwright status: **{pw_res['status']}** — {pw_res['message']}")

            if not wants_send and not wants_auto:
                reply_lines.append(
                    f"Drafted HR email (`{draft['subject']}`) "
                    + (f"for `{recipient}` " if recipient else "")
                    + "and prepared form auto-fill."
                )
            cards.append({
                "type": "job_url",
                "title": scraped["title"],
                "company": scraped["company"],
                "url": target_url,
                "recruiter_email": recipient,
                "email_subject": draft["subject"],
            })
            suggested_links.append({"label": "Open in Agent Studio", "href": f"/agent?tab=url&url={target_url}"})
        except Exception as exc:
            actions_taken.append({"tool": "scrape_job_url", "status": "failed", "detail": str(exc)})
            reply_lines.append(f"Could not inspect `{target_url}`: {exc}")

    # 2. Specific Named Job Application (e.g. "Software Engineer, Intern, Summer 2027 ... apply for this")
    is_bulk_apply = any(
        phrase in low
        for phrase in (
            "auto apply mode",
            "auto-apply mode",
            "above 70",
            "over 70",
            "matching jobs",
            "all jobs",
            "run pipeline",
        )
    )
    wants_single_apply = any(
        w in low for w in ("apply", "submit", "email hr", "send application")
    ) and not is_bulk_apply
    matched_job = await _find_matching_active_job(db, text) if wants_single_apply else None

    if matched_job is not None:
        dry_run = any(w in low for w in ("preview", "dry run", "dry-run", "simulate"))
        submit_form = not dry_run
        scraped_desc = matched_job.description or ""
        recruiter_emails: list[str] = list(explicit_emails)
        apply_target = matched_job.apply_url

        try:
            scraped = await scrape_job_posting_from_url(matched_job.apply_url)
            if not recruiter_emails:
                recruiter_emails = list(scraped.get("recruiter_emails") or [])
            if scraped.get("description"):
                scraped_desc = str(scraped["description"])
            if scraped.get("apply_url"):
                apply_target = str(scraped["apply_url"])
            actions_taken.append({"tool": "scrape_job", "status": "done", "detail": f"{matched_job.title} @ {matched_job.company}"})
        except Exception as exc:
            actions_taken.append({"tool": "scrape_job", "status": "warning", "detail": str(exc)[:140]})

        has_master_file = bool(profile.resume_file_b64 and profile.resume_filename)
        tailored = None
        if not has_master_file and ((profile.resume_text or "").strip() or skills):
            try:
                tailored = await tailor_resume_to_jd(
                    user,
                    profile,
                    skills,
                    job_title=matched_job.title,
                    company=matched_job.company,
                    job_description=scraped_desc,
                )
                actions_taken.append({"tool": "tailor_resume", "status": "done", "detail": tailored["tailored_filename"]})
            except Exception as exc:
                actions_taken.append({"tool": "tailor_resume", "status": "warning", "detail": str(exc)[:120]})

        resume_name = profile.resume_filename if has_master_file else (tailored["tailored_filename"] if tailored else profile.resume_filename)
        resume_b64 = profile.resume_file_b64 if has_master_file else (tailored["tailored_file_b64"] if tailored else profile.resume_file_b64)
        if has_master_file:
            actions_taken.append({"tool": "master_resume", "status": "done", "detail": resume_name})
        reply_lines.append(f"Targeted **{matched_job.title}** at **{matched_job.company}** ({matched_job.primary_source}).")

        email_status = "skipped"
        recipient = recruiter_emails[0] if recruiter_emails else None
        if recipient and not dry_run:
            draft = await draft_application_email(
                user,
                profile,
                skills,
                job_title=matched_job.title,
                company=matched_job.company,
                job_description=scraped_desc,
            )
            email_res = await send_job_application_email(
                recipient_email=recipient,
                subject=draft["subject"],
                body_text=draft["body"],
                candidate_name=user.full_name or user.email,
                candidate_email=user.email,
                resume_filename=resume_name,
                resume_file_b64=resume_b64,
            )
            email_status = "sent" if email_res.success else "failed"
            actions_taken.append({
                "tool": "send_hr_email",
                "status": "done" if email_res.success else "failed",
                "detail": f"To {recipient}" if email_res.success else (email_res.error or "Failed"),
            })
            if email_res.success:
                await _upsert_applied_tracking(
                    db, user.id, matched_job.id, f"Chat HR Email sent to {recipient}"
                )
                reply_lines.append(f"HR email sent to `{recipient}` (BCC receipt sent to `{user.email}`).")

        pw_res = await execute_playwright_auto_apply(
            apply_target,
            user,
            profile,
            skills,
            submit=submit_form,
            user_browserless_secret=browser_secret,
            custom_resume_b64=resume_b64,
            custom_resume_filename=resume_name,
        )
        form_status = str(pw_res.get("status") or "planned")
        actions_taken.append({
            "tool": "playwright_auto_apply",
            "status": "done" if pw_res.get("executed") else "failed",
            "detail": pw_res.get("message", form_status),
        })
        receipt_sent = False
        receipt_msg_id: str | None = None
        if form_status == "submitted":
            await _upsert_applied_tracking(
                db, user.id, matched_job.id, f"Chat Playwright Auto-Apply ({pw_res.get('platform', 'generic')})"
            )
            receipt = await send_playwright_submission_receipt(
                user.email,
                job_title=matched_job.title,
                company=matched_job.company,
                apply_url=apply_target,
                platform=str(pw_res.get("platform") or "generic"),
                resume_filename=resume_name,
                steps=pw_res.get("steps"),
            )
            receipt_sent = receipt.success
            receipt_msg_id = receipt.provider_message_id
            if receipt_sent:
                actions_taken.append({
                    "tool": "submission_receipt_email",
                    "status": "done",
                    "detail": f"Confirmation sent to {user.email}",
                })

        db.add(
            AgentActionLog(
                user_id=user.id,
                action_type="auto_apply",
                target_url=apply_target,
                job_title=matched_job.title,
                company=matched_job.company,
                recipient_email=recipient or (user.email if receipt_sent else None),
                status=form_status,
                summary=f"Chat targeted apply for {matched_job.title} @ {matched_job.company}: {pw_res.get('message', '')}",
                steps=pw_res.get("steps") or [],
                payload={
                    "job_id": matched_job.id,
                    "executed": pw_res.get("executed", False),
                    "receipt_sent": receipt_sent,
                    "provider_message_id": receipt_msg_id,
                },
                screenshot_b64=pw_res.get("screenshot_b64"),
            )
        )
        reply_lines.append(
            f"Playwright form status: **{form_status}** — {pw_res.get('message', '')}"
            + (f" Confirmation emailed to `{user.email}`." if receipt_sent else "")
        )
        cards.append({
            "type": "application",
            "job_id": matched_job.id,
            "title": matched_job.title,
            "company": matched_job.company,
            "email_status": email_status,
            "form_status": form_status,
            "url": apply_target,
        })
        suggested_links.append({"label": "View Applied Proof", "href": "/applications"})
        suggested_links.append({"label": "Open in Agent Studio", "href": f"/agent?tab=url&url={apply_target}"})

    # 3. Playwright / Diagnostic Check
    elif any(w in low for w in ("playwright", "browser", "diagnose", "why auto apply", "not working")):
        settings = get_settings()
        actions_taken.append({"tool": "playwright_diagnostics", "status": "done" if pw_diag["ready"] else "warning", "detail": pw_diag["mode"]})
        reply_lines.append(f"**Playwright Diagnostic:** {pw_diag['message']}")
        reply_lines.append(
            f"**Brevo Email:** {'Configured' if bool(settings.BREVO_API_KEY) else 'Not configured'} · "
            f"**Resume:** {profile.resume_filename or ('Text only' if profile.resume_text else 'Missing')}"
        )
        if not pw_diag["ready"]:
            suggested_links.append({"label": "Add Browserless Key", "href": "/settings"})
        suggested_links.append({"label": "Open Auto-Applier", "href": "/agent?tab=orchestrate"})

    # 4. Auto-Apply Mode (>=70% match & resume-listed roles only!)
    elif auto_apply_mode or any(phrase in low for phrase in ("auto apply", "auto-apply", "start applying", "apply for jobs", "apply to jobs", "apply above", "apply now", "apply for this", "run pipeline")):
        threshold = max(70.0, _extract_threshold(text, 70.0))
        dry_run = any(w in low for w in ("preview", "dry run", "dry-run", "simulate"))
        run_disc = any(w in low for w in ("find", "discover", "live", "crawl", "fetch"))
        submit_forms = any(w in low for w in ("submit", "send everything"))
        kws = _extract_keywords_from_prompt(text, resume_roles)

        if not resume_roles:
            actions_taken.append({"tool": "resume_role_check", "status": "warning", "detail": "No resume roles found"})
            reply_lines.append(
                "Upload your resume (or add your target role/headline in Profile) first — Auto-Apply Mode only applies to jobs >=70% matching roles listed on your resume."
            )
            suggested_links.append({"label": "Upload Resume", "href": "/profile"})
        else:
            orch = await run_orchestrated_auto_applier(
                db,
                user,
                keywords=kws,
                min_match_score=threshold,
                max_applications=3,
                run_discovery=run_disc,
                enable_email_apply=True,
                enable_form_apply=True,
                dry_run=dry_run,
                submit_forms=submit_forms,
                restrict_to_resume_roles=True,
            )
            actions_taken.append({
                "tool": "orchestrated_auto_apply",
                "status": "done",
                "detail": f"{orch['jobs_evaluated']} evaluated · {orch['emails_sent']} emailed · {orch['forms_filled']} forms filled",
            })
            reply_lines.append(orch["summary"])
            reply_lines.append(f"Filtered to resume roles: **{', '.join(orch['resume_roles_detected'][:5])}** (minimum {int(threshold)}% match).")
            for item in orch["items"]:
                cards.append({
                    "type": "application",
                    "title": item["title"],
                    "company": item["company"],
                    "score": item["match_score"],
                    "email_status": item["email_status"],
                    "form_status": item["form_status"],
                    "url": item["apply_url"],
                })
            suggested_links.append({"label": "View Full Pipeline", "href": "/agent?tab=orchestrate"})

    # 4. Add Company Source or Sync Sources
    elif "sync" in low or "add company" in low:
        await seed_default_sources(db)
        matched_adapter = next((a for a in ADAPTER_REGISTRY if a in low), None)
        if "add company" in low and matched_adapter:
            tokens = re.findall(r"[A-Za-z0-9._-]+", text)
            slug = tokens[-1]
            src = await db.scalar(select(JobSource).where(JobSource.adapter_type == matched_adapter))
            if src is not None:
                adapter = get_source_adapter(matched_adapter)
                jobs = await adapter.fetch_jobs(slug)
                existing = await db.scalar(select(SourceMonitor).where(SourceMonitor.source_id == src.id, SourceMonitor.identifier == slug))
                if existing is None:
                    db.add(SourceMonitor(source_id=src.id, company_name=slug.title(), identifier=slug, is_enabled=True))
                    await db.commit()
                run = await run_source_crawl(db, src)
                actions_taken.append({"tool": "add_and_sync_company", "status": "done", "detail": f"{slug} ({matched_adapter}): {len(jobs)} live roles"})
                reply_lines.append(f"Added `{slug}` on **{src.name}** — synced {run.jobs_fetched} roles ({run.jobs_created} new).")
        else:
            sources = (await db.scalars(select(JobSource).where(JobSource.is_enabled.is_(True)))).all()
            target_sources = [s for s in sources if not matched_adapter or s.adapter_type == matched_adapter]
            total_fetched = 0
            total_created = 0
            for s in target_sources[:5]:
                has_mon = (await db.scalar(select(func.count(SourceMonitor.id)).where(SourceMonitor.source_id == s.id, SourceMonitor.is_enabled.is_(True))) or 0) > 0
                if not has_mon and s.adapter_type not in {"arbeitnow", "remotive", "remoteok"}:
                    continue
                r = await run_source_crawl(db, s)
                total_fetched += r.jobs_fetched
                total_created += r.jobs_created
            actions_taken.append({"tool": "sync_sources", "status": "done", "detail": f"Fetched {total_fetched}, created {total_created}"})
            reply_lines.append(f"Synced live job sources: fetched **{total_fetched}** postings and stored **{total_created}** new roles.")
        suggested_links.append({"label": "Open Source Registry", "href": "/sources"})

    # 5. Live Job Discovery
    elif any(w in low for w in ("find", "search", "discover", "jobs", "roles", "openings")):
        kws = _extract_keywords_from_prompt(text, resume_roles)
        loc = "Remote" if "remote" in low else None
        disc = await run_autonomous_discovery(db, user, keywords=kws, location=loc)
        actions_taken.append({"tool": "discover_jobs", "status": "done", "detail": disc["summary"]})
        reply_lines.append(disc["summary"])
        for m in disc.get("top_matches", [])[:4]:
            cards.append({
                "type": "job",
                "job_id": m["job_id"],
                "title": m["title"],
                "company": m["company"],
                "score": m["overall_score"],
                "url": m["apply_url"],
            })
        suggested_links.append({"label": "Browse Matched Jobs", "href": "/jobs"})

    # 6. ATS Resume Scan
    elif any(w in low for w in ("resume", "ats", "scan", "cv")):
        if not (profile.resume_text or "").strip():
            actions_taken.append({"tool": "ats_scan", "status": "warning", "detail": "No resume uploaded"})
            reply_lines.append("You haven't uploaded a resume yet. Upload your PDF/DOCX resume in Profile or Agent Studio so I can scan it and match jobs.")
            suggested_links.append({"label": "Upload Resume", "href": "/profile"})
        else:
            report = await analyze_resume_ats(profile.resume_text, profile, skills, use_llm=False)
            profile.ats_report = report
            await db.commit()
            actions_taken.append({"tool": "ats_scan", "status": "done", "detail": f"Score {report['overall_score']}/100 ({report['verdict']})"})
            reply_lines.append(
                f"Scanned your resume ({profile.resume_filename or 'Master Resume'}): **{report['overall_score']}/100 — {report['verdict']}**.\n"
                f"Detected skills: {', '.join(report['detected_skills'][:10]) or 'None'}.\n"
                + (f"Top tip: {report['recommendations'][0]}" if report.get("recommendations") else "")
            )
            suggested_links.append({"label": "View Full ATS Report", "href": "/profile"})

    # 7. Overview / General Command Help
    else:
        active_jobs = int((await db.scalar(select(func.count(Job.id)).where(Job.is_active.is_(True)))) or 0)
        high_matches = int(
            (
                await db.scalar(
                    select(func.count(JobMatch.id)).where(
                        JobMatch.user_id == user.id,
                        JobMatch.overall_score >= 70.0,
                    )
                )
            )
            or 0
        )
        actions_taken.append({"tool": "workspace_summary", "status": "done", "detail": f"{active_jobs} active jobs · {high_matches} matches >=70%"})
        reply_lines.append(
            f"Ready! You currently have **{active_jobs}** active jobs and **{high_matches}** matches >=70%. "
            f"Resume roles: {', '.join(resume_roles[:4]) or 'not set yet'}. "
            f"Playwright status: **{pw_diag['mode']}** ({pw_diag['message']})"
        )
        reply_lines.append(
            "Try asking me:\n"
            "- **\"Start auto apply mode for jobs above 70%\"**\n"
            "- **\"Find Python FastAPI remote jobs\"**\n"
            "- **\"Scan my resume ATS score\"**\n"
            "- **\"Inspect https://boards.greenhouse.io/... and email HR\"**\n"
            "- **\"Sync all free job sources\"**"
        )

    reply_text = "\n\n".join(reply_lines)
    chat_log = AgentActionLog(
        user_id=user.id,
        action_type="universal_chat",
        status="completed",
        summary=f"Prompt: {text[:120]} -> {actions_taken[0]['tool'] if actions_taken else 'reply'}",
        steps=actions_taken,
        payload={"message": text[:500], "auto_apply_mode": auto_apply_mode, "cards": cards},
    )
    db.add(chat_log)
    await db.commit()

    return {
        "reply": reply_text,
        "actions_taken": actions_taken,
        "cards": cards,
        "suggested_links": suggested_links,
        "playwright": pw_diag,
        "resume_roles": resume_roles[:6],
        "timestamp": datetime.now(timezone.utc),
    }
