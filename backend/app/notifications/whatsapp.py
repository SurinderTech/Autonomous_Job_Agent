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
