from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.entities import Job, Notification, NotificationPreference, User
from app.schemas.api import (
    NotificationLogResponse,
    NotificationPrefResponse,
    NotificationPrefUpdate,
)

router = APIRouter(prefix="/notifications", tags=["notifications"])


async def _get_or_create_notif_pref(
    db: AsyncSession, user: User
) -> NotificationPreference:
    pref = await db.scalar(
        select(NotificationPreference).where(NotificationPreference.user_id == user.id)
    )
    if pref is None:
        pref = NotificationPreference(user_id=user.id, notification_email=user.email)
        db.add(pref)
        await db.commit()
        await db.refresh(pref)
    return pref


@router.get("", response_model=list[NotificationLogResponse])
async def list_notifications(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[NotificationLogResponse]:
    rows = (
        await db.execute(
            select(Notification, Job)
            .join(Job, Notification.job_id == Job.id)
            .where(Notification.user_id == current_user.id)
            .order_by(Notification.created_at.desc())
            .limit(100)
        )
    ).all()
    return [
        NotificationLogResponse(
            id=n.id,
            job_id=n.job_id,
            job_title=j.title,
            company=j.company,
            channel=n.channel,
            status=n.status,
            provider_message_id=n.provider_message_id,
            error_message=n.error_message,
            sent_at=n.sent_at,
            latency_seconds=n.latency_seconds,
            created_at=n.created_at,
        )
        for n, j in rows
    ]


@router.get("/preferences", response_model=NotificationPrefResponse)
async def get_notification_preferences(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> NotificationPrefResponse:
    pref = await _get_or_create_notif_pref(db, current_user)
    return NotificationPrefResponse(
        id=pref.id,
        user_id=pref.user_id,
        whatsapp_enabled=pref.whatsapp_enabled,
        whatsapp_number=pref.whatsapp_number,
        email_enabled=pref.email_enabled,
        notification_email=pref.notification_email,
        min_match_score=pref.min_match_score,
        max_alerts_per_day=pref.max_alerts_per_day,
        quiet_hours_start=pref.quiet_hours_start,
        quiet_hours_end=pref.quiet_hours_end,
        email_fallback_on_whatsapp_failure=pref.email_fallback_on_whatsapp_failure,
    )


@router.put("/preferences", response_model=NotificationPrefResponse)
async def update_notification_preferences(
    payload: NotificationPrefUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> NotificationPrefResponse:
    pref = await _get_or_create_notif_pref(db, current_user)
    for field, value in payload.model_dump().items():
        setattr(pref, field, value)
    await db.commit()
    await db.refresh(pref)
    return NotificationPrefResponse(
        id=pref.id,
        user_id=pref.user_id,
        whatsapp_enabled=pref.whatsapp_enabled,
        whatsapp_number=pref.whatsapp_number,
        email_enabled=pref.email_enabled,
        notification_email=pref.notification_email,
        min_match_score=pref.min_match_score,
        max_alerts_per_day=pref.max_alerts_per_day,
        quiet_hours_start=pref.quiet_hours_start,
        quiet_hours_end=pref.quiet_hours_end,
        email_fallback_on_whatsapp_failure=pref.email_fallback_on_whatsapp_failure,
    )
