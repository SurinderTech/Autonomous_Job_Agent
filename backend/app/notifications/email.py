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


async def send_email_alert(
    recipient_email: str,
    job: Job,
    match: JobMatch,
    *,
    client: httpx.AsyncClient | None = None,
) -> DeliveryResult:
    settings = get_settings()
    subject = f"[Autonomous_Job_Agent {round(match.overall_score)}%] {job.title} at {job.company}"
    html_content = format_email_html(job, match)
    preview = f"{subject} -> {recipient_email}"

    if not recipient_email:
        return DeliveryResult(False, error="Missing recipient email", preview=preview)
    if not settings.BREVO_API_KEY:
        return DeliveryResult(False, error="BREVO_API_KEY not configured", preview=preview)

    url = "https://api.brevo.com/v3/smtp/email"
    headers = {
        "api-key": settings.BREVO_API_KEY,
        "Content-Type": "application/json",
    }
    payload = {
        "sender": {"name": settings.BREVO_SENDER_NAME, "email": settings.BREVO_SENDER_EMAIL},
        "to": [{"email": recipient_email}],
        "subject": subject,
        "htmlContent": html_content,
    }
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
