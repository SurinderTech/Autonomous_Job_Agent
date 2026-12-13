from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import Job, JobMatch, Notification, NotificationPreference, User
from app.notifications.email import send_email_alert
from app.notifications.whatsapp import DeliveryResult, send_whatsapp_alert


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
