from dataclasses import dataclass

import httpx

from app.core.config import get_settings
from app.models.entities import Job, JobMatch


@dataclass
class DeliveryResult:
    success: bool
    provider_message_id: str | None = None
    error: str | None = None
    preview: str = ""


def format_whatsapp_alert_text(job: Job, match: JobMatch) -> str:
    reasons = "\n".join(f"- {item}" for item in (match.explanation or [])[:4])
    location = job.location or "Location unspecified"
    return (
        f"Autonomous_Job_Agent - New job alert\n"
        f"{job.title}\n"
        f"{job.company} · {location}\n"
        f"{round(match.overall_score)}% profile match\n\n"
        f"Why it matches:\n{reasons}\n\n"
        f"Apply: {job.apply_url}"
    )


async def send_whatsapp_alert(
    recipient_phone: str,
    job: Job,
    match: JobMatch,
    *,
    client: httpx.AsyncClient | None = None,
) -> DeliveryResult:
    settings = get_settings()
    preview = format_whatsapp_alert_text(job, match)

    if not recipient_phone:
        return DeliveryResult(False, error="Missing recipient WhatsApp number", preview=preview)

    if settings.WHATSAPP_PROVIDER == "brevo":
        if not settings.BREVO_API_KEY:
            return DeliveryResult(False, error="BREVO_API_KEY not configured", preview=preview)
        url = "https://api.brevo.com/v3/whatsapp/sendMessage"
        headers = {"api-key": settings.BREVO_API_KEY, "Content-Type": "application/json"}
        payload = {
            "recipient": recipient_phone,
            "senderNumber": settings.WHATSAPP_PHONE_NUMBER_ID,
            "templateId": settings.WHATSAPP_TEMPLATE_NAME,
            "params": {
                "title": job.title,
                "company": job.company,
                "score": f"{round(match.overall_score)}%",
                "apply_url": job.apply_url,
            },
        }
        return await _post_provider(url, headers, payload, preview, client=client)

    # Default: Meta WhatsApp Cloud API
    if not settings.WHATSAPP_ACCESS_TOKEN or not settings.WHATSAPP_PHONE_NUMBER_ID:
        return DeliveryResult(
            False,
            error="WhatsApp Cloud API credentials not configured",
            preview=preview,
        )

    url = f"https://graph.facebook.com/v21.0/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": recipient_phone,
        "type": "template",
        "template": {
            "name": settings.WHATSAPP_TEMPLATE_NAME,
            "language": {"code": "en"},
            "components": [
                {
                    "type": "body",
                    "parameters": [
                        {"type": "text", "text": job.title[:100]},
                        {"type": "text", "text": f"{job.company} · {job.location or 'Unspecified'}"[:100]},
                        {"type": "text", "text": f"{round(match.overall_score)}%"},
                        {"type": "text", "text": job.apply_url[:200]},
                    ],
                }
            ],
        },
    }
    return await _post_provider(url, headers, payload, preview, client=client)


def format_whatsapp_report_text(
    items: list[dict],
    *,
    emails_sent: int,
    forms_submitted: int,
    summary: str = "",
) -> str:
    lines = [
        "AutoApplyAgent - Application Submitted & HR Outreach Report",
        f"HR Mails Sent: {emails_sent} | Forms Submitted: {forms_submitted}",
    ]
    for item in items[:5]:
        title = str(item.get("title") or "Role")
        company = str(item.get("company") or "Company")
        hr_mail = item.get("recipient_email")
        e_status = str(item.get("email_status") or "")
        f_status = str(item.get("form_status") or "")
        score = item.get("match_score")
        status_bits = []
        if e_status == "sent" and hr_mail:
            status_bits.append(f"HR Mail sent to {hr_mail}")
        if f_status == "submitted":
            status_bits.append("Career form submitted")
        if not status_bits:
            status_bits.append(f"Email: {e_status or 'n/a'}, Form: {f_status or 'n/a'}")
        lines.append(
            f"- {title} @ {company} ({score or '—'}%): {', '.join(status_bits)} · {item.get('apply_url') or ''}"
        )
    if summary:
        lines.append(f"\nSummary: {summary}")
    return "\n".join(lines)


async def send_whatsapp_application_report(
    recipient_phone: str,
    *,
    items: list[dict],
    emails_sent: int,
    forms_submitted: int,
    summary: str = "",
    client: httpx.AsyncClient | None = None,
) -> DeliveryResult:
    """Send an application-submitted & HR-mail-sent summary report to WhatsApp."""
    settings = get_settings()
    preview = format_whatsapp_report_text(
        items, emails_sent=emails_sent, forms_submitted=forms_submitted, summary=summary
    )

    if not recipient_phone:
        return DeliveryResult(False, error="Missing recipient WhatsApp number", preview=preview)

    first = items[0] if items else {}
    total_done = emails_sent + forms_submitted
    lead_title = (
        f"Applied ({total_done}): {first.get('title', 'Application')}"
        if len(items) == 1
        else f"Auto-Apply Report: {emails_sent} HR Mails, {forms_submitted} Forms Submitted"
    )
    company_hr = (
        f"{first.get('company', 'Company')}"
        + (f" · HR: {first.get('recipient_email')}" if first.get("recipient_email") else "")
    )
    score_resume = (
        f"{first.get('match_score', '—')}% match · Resume: {first.get('tailored_filename') or 'Attached'}"
    )
    target_link = str(first.get("apply_url") or "https://autoapplyagent.tech/applications")

    if settings.WHATSAPP_PROVIDER == "brevo":
        if not settings.BREVO_API_KEY:
            return DeliveryResult(False, error="BREVO_API_KEY not configured", preview=preview)
        url = "https://api.brevo.com/v3/whatsapp/sendMessage"
        headers = {"api-key": settings.BREVO_API_KEY, "Content-Type": "application/json"}
        payload = {
            "recipient": recipient_phone,
            "senderNumber": settings.WHATSAPP_PHONE_NUMBER_ID,
            "templateId": settings.WHATSAPP_TEMPLATE_NAME,
            "params": {
                "title": lead_title[:100],
                "company": company_hr[:100],
                "score": score_resume[:100],
                "apply_url": target_link[:200],
            },
        }
        return await _post_provider(url, headers, payload, preview, client=client)

    if not settings.WHATSAPP_ACCESS_TOKEN or not settings.WHATSAPP_PHONE_NUMBER_ID:
        return DeliveryResult(
            False,
            error="WhatsApp Cloud API credentials not configured",
            preview=preview,
        )

    url = f"https://graph.facebook.com/v21.0/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": recipient_phone,
        "type": "template",
        "template": {
            "name": settings.WHATSAPP_TEMPLATE_NAME,
            "language": {"code": "en"},
            "components": [
                {
                    "type": "body",
                    "parameters": [
                        {"type": "text", "text": lead_title[:100]},
                        {"type": "text", "text": company_hr[:100]},
                        {"type": "text", "text": score_resume[:100]},
                        {"type": "text", "text": target_link[:200]},
                    ],
                }
            ],
        },
    }
    return await _post_provider(url, headers, payload, preview, client=client)


async def _post_provider(
    url: str,
    headers: dict[str, str],
    payload: dict,
    preview: str,
    *,
    client: httpx.AsyncClient | None = None,
) -> DeliveryResult:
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
        msg_id = None
        if isinstance(data, dict):
            messages = data.get("messages")
            if isinstance(messages, list) and messages:
                msg_id = messages[0].get("id")
            msg_id = msg_id or data.get("messageId")
        return DeliveryResult(True, provider_message_id=msg_id, preview=preview)
    except Exception as exc:
        return DeliveryResult(False, error=str(exc), preview=preview)
