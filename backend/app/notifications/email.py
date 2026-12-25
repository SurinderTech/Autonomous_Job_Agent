import html

import httpx

from app.core.config import get_settings
from app.models.entities import Job, JobMatch
from app.notifications.whatsapp import DeliveryResult


def format_email_html(job: Job, match: JobMatch) -> str:
    reasons_html = "".join(
        f"<li>{html.escape(reason)}</li>" for reason in (match.explanation or [])
    )
    skills_html = html.escape(", ".join(match.matched_skills or [])) or "N/A"
    missing_html = html.escape(", ".join(match.missing_skills or [])) or "None detected"
    desc_excerpt = html.escape((job.description or "")[:1200]).replace("\n", "<br>")
    return (
        f"<h2>{html.escape(job.title)} — {html.escape(job.company)}</h2>"
        f"<p><strong>Match Score:</strong> {round(match.overall_score)}/100 ({html.escape(match.recommendation)})<br>"
        f"<strong>Location:</strong> {html.escape(job.location or 'Unspecified')} "
        f"({html.escape(job.workplace_type or 'unspecified')})<br>"
        f"<strong>Source:</strong> {html.escape(job.primary_source)}</p>"
        f"<h3>Why it matches</h3><ul>{reasons_html}</ul>"
        f"<p><strong>Matched skills:</strong> {skills_html}<br>"
        f"<strong>Missing/unverified skills:</strong> {missing_html}</p>"
        f"<p><a href=\"{html.escape(job.apply_url)}\">Apply on original listing</a></p>"
        f"<hr><div>{desc_excerpt}</div>"
    )


async def _send_brevo_email(
    recipient_email: str,
    subject: str,
    html_content: str,
    preview: str,
    *,
    attachments: list[dict[str, str]] | None = None,
    reply_to: dict[str, str] | None = None,
    bcc_emails: list[str] | None = None,
    client: httpx.AsyncClient | None = None,
) -> DeliveryResult:
    settings = get_settings()
    if not recipient_email:
        return DeliveryResult(False, error="Missing recipient email", preview=preview)
    if not settings.BREVO_API_KEY:
        return DeliveryResult(False, error="BREVO_API_KEY not configured", preview=preview)

    url = "https://api.brevo.com/v3/smtp/email"
    headers = {
        "api-key": settings.BREVO_API_KEY,
        "Content-Type": "application/json",
    }
    payload: dict[str, object] = {
        "sender": {"name": settings.BREVO_SENDER_NAME, "email": settings.BREVO_SENDER_EMAIL},
        "to": [{"email": recipient_email}],
        "subject": subject,
        "htmlContent": html_content,
    }
    if attachments:
        payload["attachment"] = attachments
    if reply_to:
        payload["replyTo"] = reply_to
    if bcc_emails:
        clean_bcc = [
            {"email": addr.strip()}
            for addr in bcc_emails
            if addr.strip() and addr.strip().lower() != recipient_email.strip().lower()
        ]
        if clean_bcc:
            payload["bcc"] = clean_bcc
    try:
        if client is not None:
            resp = await client.post(url, headers=headers, json=payload, timeout=15.0)
        else:
            async with httpx.AsyncClient() as own_client:
                resp = await own_client.post(url, headers=headers, json=payload, timeout=15.0)
        if resp.status_code >= 400:
            return DeliveryResult(
                False,
                error=f"HTTP {resp.status_code}: {resp.text[:300]}",
                preview=preview,
            )
        data = resp.json()
        msg_id = data.get("messageId") if isinstance(data, dict) else None
        return DeliveryResult(True, provider_message_id=msg_id, preview=preview)
    except Exception as exc:
        return DeliveryResult(False, error=str(exc), preview=preview)


async def send_email_alert(
    recipient_email: str,
    job: Job,
    match: JobMatch,
    *,
    client: httpx.AsyncClient | None = None,
) -> DeliveryResult:
    subject = f"[Autonomous_Job_Agent {round(match.overall_score)}%] {job.title} at {job.company}"
    html_content = format_email_html(job, match)
    preview = f"{subject} -> {recipient_email}"
    return await _send_brevo_email(
        recipient_email, subject, html_content, preview, client=client
    )


async def send_verification_email(
    recipient_email: str,
    full_name: str,
    code: str,
    verify_url: str,
    *,
    client: httpx.AsyncClient | None = None,
) -> DeliveryResult:
    greeting = f"Hi {html.escape(full_name)}," if full_name else "Hi there,"
    subject = f"[{code}] Verify your Autonomous_Job_Agent email"
    html_content = (
        "<div style='font-family:Inter,Arial,sans-serif;max-width:540px;margin:0 auto;padding:24px;color:#0f172a'>"
        "<h2 style='margin:0 0 12px;color:#5b21b6'>Verify your email address</h2>"
        f"<p style='font-size:14px;line-height:1.6'>{greeting}<br>"
        "Use the 6-digit verification code below to confirm your email for <strong>Autonomous_Job_Agent</strong> (valid for 30 minutes):</p>"
        f"<div style='margin:20px 0;padding:16px;border-radius:12px;background:#f5f3ff;border:1px solid #ddd6fe;text-align:center;font-size:28px;font-weight:700;letter-spacing:6px;color:#4c1d95'>{html.escape(code)}</div>"
        f"<p style='font-size:14px'><a href=\"{html.escape(verify_url)}\" style='display:inline-block;padding:10px 18px;border-radius:8px;background:#7c3aed;color:#ffffff;text-decoration:none;font-weight:600'>Verify Email Automatically</a></p>"
        "<p style='font-size:12px;color:#64748b;margin-top:20px'>If you did not create an account, you can safely ignore this message.</p>"
        "</div>"
    )
    preview = f"Verification email -> {recipient_email}"
    return await _send_brevo_email(
        recipient_email, subject, html_content, preview, client=client
    )


async def send_password_reset_email(
    recipient_email: str,
    full_name: str,
    code: str,
    reset_url: str,
    *,
    client: httpx.AsyncClient | None = None,
) -> DeliveryResult:
    greeting = f"Hi {html.escape(full_name)}," if full_name else "Hi there,"
    subject = f"[{code}] Reset your Autonomous_Job_Agent password"
    html_content = (
        "<div style='font-family:Inter,Arial,sans-serif;max-width:540px;margin:0 auto;padding:24px;color:#0f172a'>"
        "<h2 style='margin:0 0 12px;color:#5b21b6'>Password reset request</h2>"
        f"<p style='font-size:14px;line-height:1.6'>{greeting}<br>"
        "Enter this 6-digit reset code to choose a new password for <strong>Autonomous_Job_Agent</strong> (expires in 15 minutes):</p>"
        f"<div style='margin:20px 0;padding:16px;border-radius:12px;background:#f5f3ff;border:1px solid #ddd6fe;text-align:center;font-size:28px;font-weight:700;letter-spacing:6px;color:#4c1d95'>{html.escape(code)}</div>"
        f"<p style='font-size:14px'><a href=\"{html.escape(reset_url)}\" style='display:inline-block;padding:10px 18px;border-radius:8px;background:#7c3aed;color:#ffffff;text-decoration:none;font-weight:600'>Reset Password</a></p>"
        "<p style='font-size:12px;color:#64748b;margin-top:20px'>If you did not request a password reset, no changes were made.</p>"
        "</div>"
    )
    preview = f"Password reset email -> {recipient_email}"
    return await _send_brevo_email(
        recipient_email, subject, html_content, preview, client=client
    )


async def send_job_application_email(
    recipient_email: str,
    subject: str,
    body_text: str,
    *,
    candidate_name: str = "",
    candidate_email: str | None = None,
    resume_filename: str | None = None,
    resume_file_b64: str | None = None,
    bcc_candidate_copy: bool = True,
    client: httpx.AsyncClient | None = None,
) -> DeliveryResult:
    """Send a personalized job application email with the candidate's resume attached via Brevo, plus optional Gmail BCC receipt."""
    normalized = (body_text or "").replace("\r\n", "\n").replace("\r", "\n")
    paragraphs = "".join(
        "<p style='margin:0 0 12px;line-height:1.6'>"
        f"{html.escape(p.strip()).replace(chr(10), '<br>')}"
        "</p>"
        for p in normalized.split("\n\n")
        if p.strip()
    )
    if not paragraphs:
        paragraphs = f"<p style='line-height:1.6'>{html.escape(normalized).replace(chr(10), '<br>')}</p>"
    html_content = (
        "<div style='font-family:Inter,Arial,sans-serif;max-width:640px;margin:0 auto;color:#0f172a;font-size:14px'>"
        f"{paragraphs}"
        "</div>"
    )
    attachments = None
    if resume_file_b64 and resume_filename:
        attachments = [{"name": resume_filename, "content": resume_file_b64}]
    reply_to = (
        {"email": candidate_email, "name": candidate_name or candidate_email}
        if candidate_email
        else None
    )
    bcc_list = [candidate_email] if (bcc_candidate_copy and candidate_email) else None
    preview = f"Application '{subject}' -> {recipient_email}"
    return await _send_brevo_email(
        recipient_email,
        subject,
        html_content,
        preview,
        attachments=attachments,
        reply_to=reply_to,
        bcc_emails=bcc_list,
        client=client,
    )


async def send_playwright_submission_receipt(
    recipient_email: str,
    *,
    job_title: str,
    company: str,
    apply_url: str,
    platform: str,
    resume_filename: str | None = None,
    steps: list[dict[str, object]] | None = None,
    client: httpx.AsyncClient | None = None,
) -> DeliveryResult:
    """Email the user an official confirmation receipt whenever Playwright submits a career form."""
    subject = f"[Application Submitted] {job_title} at {company} ({platform})"
    done_count = sum(1 for s in (steps or []) if s.get("status") == "done")
    total_steps = len(steps or [])
    resume_note = html.escape(resume_filename) if resume_filename else "Profile / text fields only"
    html_content = (
        "<div style='font-family:Inter,Arial,sans-serif;max-width:600px;margin:0 auto;padding:24px;color:#0f172a'>"
        "<h2 style='margin:0 0 12px;color:#059669'>Application Submitted via Playwright</h2>"
        f"<p style='font-size:14px;line-height:1.6'>Your autonomous agent submitted an application for "
        f"<strong>{html.escape(job_title)}</strong> at <strong>{html.escape(company)}</strong>.</p>"
        "<div style='margin:16px 0;padding:14px;border-radius:10px;background:#f8fafc;border:1px solid #e2e8f0;font-size:13px;line-height:1.7'>"
        f"<strong>ATS Platform:</strong> {html.escape(platform)}<br>"
        f"<strong>Resume Uploaded:</strong> {resume_note}<br>"
        f"<strong>Automation Steps Completed:</strong> {done_count} / {total_steps}<br>"
        f"<strong>Target URL:</strong> <a href=\"{html.escape(apply_url)}\">{html.escape(apply_url)}</a>"
        "</div>"
        "<p style='font-size:12px;color:#64748b'>You can review full step telemetry and post-submit screenshots inside Agent Studio &rarr; Run History and Applications.</p>"
        "</div>"
    )
    preview = f"Playwright submission receipt -> {recipient_email} ({job_title} @ {company})"
    return await _send_brevo_email(
        recipient_email,
        subject,
        html_content,
        preview,
        client=client,
    )


async def send_auto_apply_report_email(
    recipient_email: str,
    *,
    candidate_name: str,
    summary: str,
    items: list[dict[str, object]],
    emails_sent: int,
    forms_submitted: int,
    whatsapp_status: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> DeliveryResult:
    """
    Send a comprehensive Auto-Apply execution report to the user's Gmail/email inbox:
    lists every submitted application, HR email addressed, Playwright form status, match %, and proof links.
    """
    total_submitted = emails_sent + forms_submitted
    subject = (
        f"[Auto-Apply Report] {total_submitted} Submitted · "
        f"{emails_sent} HR Mail(s) · {forms_submitted} Form(s)"
    )

    rows_html = ""
    for item in items:
        title = html.escape(str(item.get("title") or "Target Role"))
        company = html.escape(str(item.get("company") or "Company"))
        score = html.escape(str(item.get("match_score") or "—"))
        apply_url = html.escape(str(item.get("apply_url") or "#"))
        hr_email = html.escape(str(item.get("recipient_email") or "None listed"))
        e_status = html.escape(str(item.get("email_status") or "skipped"))
        f_status = html.escape(str(item.get("form_status") or "skipped"))
        platform = html.escape(str(item.get("form_platform") or "—"))
        resume_file = html.escape(str(item.get("tailored_filename") or "Master Resume"))

        rows_html += (
            "<tr>"
            f"<td style='padding:10px;border-bottom:1px solid #e2e8f0'><strong>{title}</strong><br>"
            f"<span style='color:#475569;font-size:12px'>{company} · {score}% match</span></td>"
            f"<td style='padding:10px;border-bottom:1px solid #e2e8f0;font-size:12px'>"
            f"<strong>HR Mail:</strong> {e_status} ({hr_email})<br>"
            f"<strong>Form ({platform}):</strong> {f_status}</td>"
            f"<td style='padding:10px;border-bottom:1px solid #e2e8f0;font-size:12px'>{resume_file}</td>"
            f"<td style='padding:10px;border-bottom:1px solid #e2e8f0;font-size:12px'>"
            f"<a href=\"{apply_url}\" style='color:#4f46e5;font-weight:600;text-decoration:none'>View Posting &rarr;</a></td>"
            "</tr>"
        )

    wa_note = (
        f"<p style='font-size:12px;color:#059669;margin:8px 0'><strong>WhatsApp Status:</strong> {html.escape(whatsapp_status)}</p>"
        if whatsapp_status
        else ""
    )
    greeting = f"Hi {html.escape(candidate_name)}," if candidate_name else "Hi,"
    html_content = (
        "<div style='font-family:Inter,Arial,sans-serif;max-width:700px;margin:0 auto;padding:24px;color:#0f172a'>"
        "<div style='border-radius:14px;background:linear-gradient(135deg,#312e81,#5b21b6);padding:20px;color:#ffffff'>"
        "<div style='font-size:11px;text-transform:uppercase;letter-spacing:1.2px;color:#c7d2fe'>Autonomous_Job_Agent Report</div>"
        f"<h2 style='margin:6px 0 4px;font-size:20px'>Application &amp; HR Outreach Summary</h2>"
        f"<p style='margin:0;font-size:13px;color:#e0e7ff'>{html.escape(summary)}</p>"
        "</div>"
        f"<p style='font-size:14px;margin-top:18px'>{greeting}</p>"
        "<div style='display:flex;gap:12px;margin:12px 0 18px'>"
        f"<div style='flex:1;padding:12px;border-radius:10px;background:#f0fdf4;border:1px solid #bbf7d0'>"
        f"<div style='font-size:11px;color:#166534'>HR Emails Sent</div>"
        f"<div style='font-size:22px;font-weight:700;color:#15803d'>{emails_sent}</div></div>"
        f"<div style='flex:1;padding:12px;border-radius:10px;background:#eff6ff;border:1px solid #bfdbfe'>"
        f"<div style='font-size:11px;color:#1e40af'>Career Forms Submitted</div>"
        f"<div style='font-size:22px;font-weight:700;color:#1d4ed8'>{forms_submitted}</div></div>"
        f"<div style='flex:1;padding:12px;border-radius:10px;background:#f8fafc;border:1px solid #e2e8f0'>"
        f"<div style='font-size:11px;color:#475569'>Jobs Processed</div>"
        f"<div style='font-size:22px;font-weight:700;color:#0f172a'>{len(items)}</div></div>"
        "</div>"
        f"{wa_note}"
        "<table style='width:100%;border-collapse:collapse;font-size:13px;border:1px solid #e2e8f0;border-radius:10px;overflow:hidden'>"
        "<thead><tr style='background:#f8fafc;text-align:left;color:#475569;font-size:11px;text-transform:uppercase'>"
        "<th style='padding:10px;border-bottom:1px solid #e2e8f0'>Role &amp; Company</th>"
        "<th style='padding:10px;border-bottom:1px solid #e2e8f0'>Delivery Report</th>"
        "<th style='padding:10px;border-bottom:1px solid #e2e8f0'>Resume Used</th>"
        "<th style='padding:10px;border-bottom:1px solid #e2e8f0'>Link</th>"
        "</tr></thead>"
        f"<tbody>{rows_html}</tbody>"
        "</table>"
        "<p style='font-size:12px;color:#64748b;margin-top:16px'>Tip: You can review delivery receipts, email IDs, and Playwright screenshots anytime in your AutoApplyAgent Dashboard &rarr; Applications.</p>"
        "</div>"
    )
    preview = f"Auto-Apply Report ({total_submitted} submitted) -> {recipient_email}"
    return await _send_brevo_email(
        recipient_email,
        subject,
        html_content,
        preview,
        client=client,
    )
