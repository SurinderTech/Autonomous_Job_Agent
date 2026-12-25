from datetime import datetime, timezone

import httpx
import pytest
import respx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.entities import Job, JobMatch, Notification, NotificationPreference, User
from app.notifications.dispatcher import (
    dispatch_auto_apply_report,
    dispatch_notifications_for_match,
    is_in_quiet_hours,
)


def test_quiet_hours_wraparound():
    assert is_in_quiet_hours(23, 22, 7) is True
    assert is_in_quiet_hours(2, 22, 7) is True
    assert is_in_quiet_hours(12, 22, 7) is False
    assert is_in_quiet_hours(14, 13, 16) is True


@pytest.mark.asyncio
async def test_notification_idempotency_and_email_fallback(db_session: AsyncSession, monkeypatch):
    monkeypatch.setenv("BREVO_API_KEY", "test-brevo-key")
    monkeypatch.setenv("WHATSAPP_ACCESS_TOKEN", "test-wa-token")
    monkeypatch.setenv("WHATSAPP_PHONE_NUMBER_ID", "123456")
    get_settings.cache_clear()

    user = User(email="alerts@example.com", hashed_password="x", full_name="Praful")
    db_session.add(user)
    await db_session.flush()

    pref = NotificationPreference(
        user_id=user.id,
        whatsapp_enabled=True,
        whatsapp_number="+919999999999",
        email_enabled=False,
        notification_email="alerts@example.com",
        min_match_score=75.0,
        max_alerts_per_day=10,
        email_fallback_on_whatsapp_failure=True,
    )
    job = Job(
        canonical_hash="notif-hash-1",
        title="Python Developer Intern",
        company="Example Tech",
        location="Mohali, India",
        primary_source="greenhouse",
        apply_url="https://example.com/jobs/100",
        normalized_apply_url="https://example.com/jobs/100",
    )
    db_session.add_all([pref, job])
    await db_session.flush()

    match = JobMatch(
        user_id=user.id,
        job_id=job.id,
        overall_score=94.0,
        semantic_similarity=0.88,
        passed_deterministic_filter=True,
        score_breakdown={"technical_skills": 30},
        matched_skills=["Python", "FastAPI"],
        missing_skills=[],
        explanation=["Python and FastAPI strong match"],
        recommendation="strong_match",
    )
    db_session.add(match)
    await db_session.commit()

    async with respx.mock(assert_all_called=True) as mock:
        # Simulate WhatsApp failing with HTTP 500 -> should trigger email fallback
        mock.post("https://graph.facebook.com/v21.0/123456/messages").respond(500, text="WA outage")
        mock.post("https://api.brevo.com/v3/smtp/email").respond(
            201, json={"messageId": "<brevo-msg-1>"}
        )

        async with httpx.AsyncClient() as http_client:
            now = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc)
            first_run = await dispatch_notifications_for_match(
                db_session, user, job, match, pref, now=now, http_client=http_client
            )
            await db_session.commit()

            # Second attempt for same user+job must be idempotent (0 new notifications)
            second_run = await dispatch_notifications_for_match(
                db_session, user, job, match, pref, now=now, http_client=http_client
            )

    assert len(first_run) == 2
    by_channel = {n.channel: n for n in first_run}
    assert by_channel["whatsapp"].status == "failed"
    assert by_channel["email"].status == "sent"
    assert by_channel["email"].provider_message_id == "<brevo-msg-1>"
    assert second_run == []

    total_notifs = await db_session.scalar(select(func.count(Notification.id)))
    assert total_notifs == 2
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_auto_apply_dispatches_gmail_and_whatsapp_report(
    db_session: AsyncSession, monkeypatch
):
    import json

    monkeypatch.setenv("BREVO_API_KEY", "test-brevo-key")
    monkeypatch.setenv("WHATSAPP_ACCESS_TOKEN", "test-wa-token")
    monkeypatch.setenv("WHATSAPP_PHONE_NUMBER_ID", "123456")
    get_settings.cache_clear()

    try:
        user = User(email="surinder@gmail.com", hashed_password="x", full_name="Surinder Kumar")
        db_session.add(user)
        await db_session.flush()

        pref = NotificationPreference(
            user_id=user.id,
            whatsapp_enabled=True,
            whatsapp_number="+919797486509",
            email_enabled=True,
            notification_email="surinder@gmail.com",
            min_match_score=70.0,
        )
        job = Job(
            canonical_hash="report-hash-1",
            title="AI Engineer",
            company="ThinkNEXT AI",
            location="Mohali, Punjab",
            primary_source="google_jobs",
            apply_url="https://example.com/jobs/ai-mohali",
            normalized_apply_url="https://example.com/jobs/ai-mohali",
        )
        db_session.add_all([pref, job])
        await db_session.commit()

        async with respx.mock(assert_all_called=True) as mock:
            wa_mock = mock.post("https://graph.facebook.com/v21.0/123456/messages").respond(
                200, json={"messages": [{"id": "wamid.report.1"}]}
            )
            brevo_mock = mock.post("https://api.brevo.com/v3/smtp/email").respond(
                201, json={"messageId": "<report-email-1>"}
            )

            async with httpx.AsyncClient() as http_client:
                report_res = await dispatch_auto_apply_report(
                    db_session,
                    user,
                    items=[
                        {
                            "job_id": job.id,
                            "title": "AI Engineer",
                            "company": "ThinkNEXT AI",
                            "match_score": 91.0,
                            "apply_url": "https://example.com/jobs/ai-mohali",
                            "recipient_email": "hr@thinknext.example",
                            "email_status": "sent",
                            "form_status": "submitted",
                            "form_platform": "greenhouse",
                            "tailored_filename": "Surinder_Kumar_Resume.pdf",
                        }
                    ],
                    summary="1 HR email sent, 1 career form submitted.",
                    emails_sent=1,
                    forms_submitted=1,
                    http_client=http_client,
                )
                await db_session.commit()

            assert report_res["email_sent"] is True
            assert report_res["whatsapp_sent"] is True
            assert report_res["email_target"] == "surinder@gmail.com"
            assert report_res["whatsapp_target"] == "+919797486509"

            email_payload = json.loads(brevo_mock.calls[0].request.content.decode("utf-8"))
            assert "Auto-Apply Report" in email_payload["subject"]
            assert "hr@thinknext.example" in email_payload["htmlContent"]
            assert "ThinkNEXT AI" in email_payload["htmlContent"]

            wa_payload = json.loads(wa_mock.calls[0].request.content.decode("utf-8"))
            assert wa_payload["to"] == "+919797486509"
            assert "ThinkNEXT AI" in wa_payload["template"]["components"][0]["parameters"][1]["text"]

            channels = set(
                (
                    await db_session.scalars(
                        select(Notification.channel).where(Notification.user_id == user.id)
                    )
                ).all()
            )
            assert "email_apply_report" in channels
            assert "whatsapp_apply_report" in channels
    finally:
        get_settings.cache_clear()
