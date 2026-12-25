from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import Job, JobMatch, Notification, NotificationPreference, User
from app.notifications.email import send_auto_apply_report_email, send_email_alert
from app.notifications.whatsapp import (
    DeliveryResult,
    send_whatsapp_alert,
    send_whatsapp_application_report,
)


def is_in_quiet_hours(now_hour: int, start_hour: int | None, end_hour: int | None) -> bool:
    if start_hour is None or end_hour is None or start_hour == end_hour:
        return False
    if start_hour < end_hour:
        return start_hour <= now_hour < end_hour
    return now_hour >= start_hour or now_hour < end_hour


async def _already_notified(
    db: AsyncSession, user_id: str, job_id: str, channel: str
) -> bool:
    existing = await db.scalar(
        select(Notification).where(
            Notification.user_id == user_id,
            Notification.job_id == job_id,
            Notification.channel == channel,
        )
    )
    return existing is not None


async def _sent_count_last_24h(db: AsyncSession, user_id: str) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    count = await db.scalar(
        select(func.count(Notification.id)).where(
            Notification.user_id == user_id,
            Notification.status == "sent",
            Notification.sent_at >= cutoff,
        )
    )
    return int(count or 0)


async def dispatch_notifications_for_match(
    db: AsyncSession,
    user: User,
    job: Job,
    match: JobMatch,
    pref: NotificationPreference | None,
    *,
    now: datetime | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> list[Notification]:
    """
    Dispatch WhatsApp and/or Email notifications for a qualifying job match.
    Enforces threshold, quiet hours, daily rate cap, idempotency, and email fallback.
    """
    current_time = now or datetime.now(timezone.utc)
    if pref is None or not match.passed_deterministic_filter:
        return []
    if match.overall_score < pref.min_match_score:
        return []
    if is_in_quiet_hours(current_time.hour, pref.quiet_hours_start, pref.quiet_hours_end):
        return []
    if await _sent_count_last_24h(db, user.id) >= pref.max_alerts_per_day:
        return []

    created_records: list[Notification] = []
    discovered = job.discovered_at
    if discovered.tzinfo is None:
        discovered = discovered.replace(tzinfo=timezone.utc)
    latency = max(0.0, (current_time - discovered).total_seconds())

    whatsapp_failed = False

    if pref.whatsapp_enabled and not await _already_notified(db, user.id, job.id, "whatsapp"):
        res: DeliveryResult = await send_whatsapp_alert(
            pref.whatsapp_number or "", job, match, client=http_client
        )
        notif = Notification(
            user_id=user.id,
            job_id=job.id,
            match_id=match.id,
            channel="whatsapp",
            status="sent" if res.success else "failed",
            provider_message_id=res.provider_message_id,
            error_message=res.error,
            payload_preview=res.preview,
            sent_at=current_time if res.success else None,
            latency_seconds=latency if res.success else None,
        )
        db.add(notif)
        created_records.append(notif)
        if not res.success:
            whatsapp_failed = True

    should_send_email = pref.email_enabled or (
        whatsapp_failed and pref.email_fallback_on_whatsapp_failure
    )
    if should_send_email and not await _already_notified(db, user.id, job.id, "email"):
        target_email = pref.notification_email or user.email
        res = await send_email_alert(target_email, job, match, client=http_client)
        notif = Notification(
            user_id=user.id,
            job_id=job.id,
            match_id=match.id,
            channel="email",
            status="sent" if res.success else "failed",
            provider_message_id=res.provider_message_id,
            error_message=res.error,
            payload_preview=res.preview,
            sent_at=current_time if res.success else None,
            latency_seconds=latency if res.success else None,
        )
        db.add(notif)
        created_records.append(notif)

    await db.flush()
    return created_records


async def dispatch_auto_apply_report(
    db: AsyncSession,
    user: User,
    *,
    items: list[dict],
    summary: str,
    emails_sent: int,
    forms_submitted: int,
    http_client: httpx.AsyncClient | None = None,
) -> dict[str, object]:
    """
    Send the user a combined Auto-Apply Report (application submitted + HR mail sent + resume/link details)
    to BOTH their configured WhatsApp number (if enabled) and Gmail/notification email.
    """
    if not items:
        return {"email_sent": False, "whatsapp_sent": False, "skipped": "no_items"}

    pref = await db.scalar(
        select(NotificationPreference).where(NotificationPreference.user_id == user.id)
    )
    current_time = datetime.now(timezone.utc)

    wa_res: DeliveryResult | None = None
    wa_status_label = "Disabled in Alerts settings"
    if pref is not None and pref.whatsapp_enabled and pref.whatsapp_number:
        wa_res = await send_whatsapp_application_report(
            pref.whatsapp_number,
            items=items,
            emails_sent=emails_sent,
            forms_submitted=forms_submitted,
            summary=summary,
            client=http_client,
        )
        wa_status_label = (
            f"Sent to {pref.whatsapp_number}"
            if wa_res.success
            else f"Failed ({wa_res.error or 'provider error'})"
        )

    target_email = (pref.notification_email if pref and pref.notification_email else None) or user.email
    should_send_email = True if pref is None else (pref.email_enabled or True)
    email_res: DeliveryResult | None = None
    if should_send_email and target_email:
        email_res = await send_auto_apply_report_email(
            target_email,
            candidate_name=user.full_name or user.email,
            summary=summary,
            items=items,
            emails_sent=emails_sent,
            forms_submitted=forms_submitted,
            whatsapp_status=wa_status_label if (pref and pref.whatsapp_enabled) else None,
            client=http_client,
        )

    # Record notification telemetry safely without colliding on unique discovery alerts
    anchor_job_id = str(items[0].get("job_id") or "")
    if anchor_job_id:
        for ch_name, res in (
            ("whatsapp_apply_report", wa_res),
            ("email_apply_report", email_res),
        ):
            if res is None:
                continue
            existing = await db.scalar(
                select(Notification).where(
                    Notification.user_id == user.id,
                    Notification.job_id == anchor_job_id,
                    Notification.channel == ch_name,
                )
            )
            if existing is None:
                db.add(
                    Notification(
                        user_id=user.id,
                        job_id=anchor_job_id,
                        channel=ch_name,
                        status="sent" if res.success else "failed",
                        provider_message_id=res.provider_message_id,
                        error_message=res.error,
                        payload_preview=res.preview,
                        sent_at=current_time if res.success else None,
                    )
                )
            else:
                existing.status = "sent" if res.success else "failed"
                existing.provider_message_id = res.provider_message_id
                existing.error_message = res.error
                existing.payload_preview = res.preview
                existing.sent_at = current_time if res.success else existing.sent_at
        await db.flush()

    return {
        "email_sent": bool(email_res and email_res.success),
        "email_target": target_email,
        "email_error": email_res.error if (email_res and not email_res.success) else None,
        "whatsapp_sent": bool(wa_res and wa_res.success),
        "whatsapp_target": pref.whatsapp_number if (pref and pref.whatsapp_enabled) else None,
        "whatsapp_error": wa_res.error if (wa_res and not wa_res.success) else None,
    }
