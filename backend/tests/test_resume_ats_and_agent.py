import base64
import io
import json

from docx import Document
from httpx import AsyncClient
import pytest
import respx


def _make_docx_bytes(lines: list[str]) -> bytes:
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


@pytest.mark.asyncio
async def test_docx_resume_upload_ats_and_email_apply(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    from app.core.config import get_settings

    monkeypatch.setenv("BREVO_API_KEY", "xkeysib-test-key")
    monkeypatch.setenv("BREVO_SENDER_EMAIL", "alerts@autonomous-job-agent.ai")
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("FIRECRAWL_API_KEY", "")
    get_settings.cache_clear()

    try:
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "agent-pro@example.com",
                "password": "StrongPassword123",
                "full_name": "Surinder Kumar",
            },
        )
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        docx_bytes = _make_docx_bytes(
            [
                "Surinder Kumar — Senior Python & AI Engineer",
                "Email: agent-pro@example.com | Phone: +91 9876543210",
                "https://github.com/SurinderTech | https://linkedin.com/in/surinder",
                "Summary: 3 years of experience building FastAPI, PostgreSQL, Docker, and Next.js platforms.",
                "Experience:",
                "- Built autonomous job discovery pipelines reducing screening latency by 45% for 10k users.",
                "- Deployed FastAPI microservices on PostgreSQL and Redis.",
                "Skills: Python, FastAPI, PostgreSQL, Docker, React, Next.js, TypeScript",
                "Education: B.Tech Computer Science",
            ]
        )

        up = await client.post(
            "/api/v1/profile/resume",
            headers=headers,
            files={
                "file": (
                    "Surinder_Resume.docx",
                    docx_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
            data={"auto_fill": "true"},
        )
        assert up.status_code == 200
        prof = up.json()
        assert prof["has_resume_file"] is True
        assert prof["resume_filename"] == "Surinder_Resume.docx"
        assert "FastAPI" in prof["resume_text"]
        assert prof["ats_report"] is not None
        assert prof["ats_report"]["overall_score"] >= 70
        assert any(s["name"].lower() == "python" for s in prof["skills"])

        dl = await client.get("/api/v1/profile/resume/download", headers=headers)
        assert dl.status_code == 200
        assert dl.content == docx_bytes

        ats_jd = await client.post(
            "/api/v1/profile/ats/analyze",
            headers=headers,
            json={
                "target_job_title": "Backend Engineer",
                "target_job_description": "Seeking Python, FastAPI, PostgreSQL, Kubernetes, and Docker experience.",
            },
        )
        assert ats_jd.status_code == 200
        ats_data = ats_jd.json()
        assert ats_data["jd_match_score"] >= 60
        assert "Kubernetes" in ats_data["missing_keywords"]

        with respx.mock(assert_all_called=True) as mock:
            mock.get("https://jobs.example.com/backend-role").respond(
                200,
                text=(
                    "<html><head><title>Backend Engineer - Acme Cloud</title></head>"
                    "<body><h1>Backend Engineer</h1><p>Hiring FastAPI and PostgreSQL engineers. "
                    "Contact talent@acmecloud.io to apply.</p>"
                    "<form><input name='first_name' placeholder='First Name' />"
                    "<input name='email' type='email' /><input name='resume' type='file' /></form>"
                    "</body></html>"
                ),
            )
            brevo_mock = mock.post("https://api.brevo.com/v3/smtp/email").respond(
                201, json={"messageId": "<app-msg-1>"}
            )

            insp = await client.post(
                "/api/v1/agent/inspect-url",
                headers=headers,
                json={"url": "https://jobs.example.com/backend-role"},
            )
            assert insp.status_code == 200
            insp_data = insp.json()
            assert "talent@acmecloud.io" in insp_data["job"]["recruiter_emails"]
            assert "Dear Hiring Team" in insp_data["email_draft"]["body"]
            assert len(insp_data["form_plan"]["steps"]) >= 3

            sent = await client.post(
                "/api/v1/agent/apply-email",
                headers=headers,
                json={
                    "url": "https://jobs.example.com/backend-role",
                    "job_title": insp_data["job"]["title"],
                    "company": insp_data["job"]["company"],
                    "recipient_email": "talent@acmecloud.io",
                    "subject": insp_data["email_draft"]["subject"],
                    "body": insp_data["email_draft"]["body"],
                    "attach_resume": True,
                },
            )
            assert sent.status_code == 200
            assert sent.json()["attached_resume"] is True

            sent_payload = json.loads(brevo_mock.calls[0].request.content.decode("utf-8"))
            assert sent_payload["attachment"][0]["name"] == "Surinder_Resume.docx"
            assert base64.b64decode(sent_payload["attachment"][0]["content"]) == docx_bytes
    finally:
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_integrations_vault_encrypts_and_masks_keys(client: AsyncClient):
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": "vault@example.com", "password": "StrongPassword123"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    put_res = await client.put(
        "/api/v1/integrations/greenhouse",
        headers=headers,
        json={"api_key": "gh_secret_token_12345678", "is_enabled": True},
    )
    assert put_res.status_code == 200
    body = put_res.json()
    assert body["source"] == "user"
    assert body["is_configured"] is True
    assert "12345678" not in body["key_hint"]
    assert body["key_hint"].startswith("gh_s")

    list_res = await client.get("/api/v1/integrations", headers=headers)
    assert list_res.status_code == 200
    gh = next(i for i in list_res.json() if i["provider"] == "greenhouse")
    assert gh["source"] == "user"

    del_res = await client.delete("/api/v1/integrations/greenhouse", headers=headers)
    assert del_res.status_code == 204


@pytest.mark.asyncio
async def test_linkedin_post_scrape_tailors_resume_and_attaches_docx(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    from app.core.config import get_settings

    monkeypatch.setenv("BREVO_API_KEY", "xkeysib-test-key")
    monkeypatch.setenv("BREVO_SENDER_EMAIL", "alerts@autonomous-job-agent.ai")
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("FIRECRAWL_API_KEY", "")
    get_settings.cache_clear()

    try:
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "tailor@example.com",
                "password": "StrongPassword123",
                "full_name": "Surinder Kumar",
            },
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        await client.put(
            "/api/v1/profile",
            headers=headers,
            json={
                "full_name": "Surinder Kumar",
                "headline": "Full Stack Engineer",
                "summary": "Built React, Node.js, MongoDB, and Python web platforms.",
                "github_url": "https://github.com/SurinderTech",
                "linkedin_url": "https://linkedin.com/in/surinder",
                "portfolio_url": "https://surinder.dev",
            },
        )
        docx_bytes = _make_docx_bytes(
            [
                "Surinder Kumar — Full Stack Engineer",
                "Email: tailor@example.com | Phone: +91 9999999999",
                "Skills: React, Node.js, MongoDB, HTML, CSS, Git, GitHub, Python",
                "- Built responsive React + Node.js dashboards backed by MongoDB for 5k users.",
            ]
        )
        await client.post(
            "/api/v1/profile/resume",
            headers=headers,
            files={
                "file": (
                    "Master_CV.docx",
                    docx_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
            data={"auto_fill": "true"},
        )

        with respx.mock(assert_all_called=True) as mock:
            mock.get("https://www.linkedin.com/posts/hiring-fullstack-share-123/").respond(
                200,
                text=(
                    "<html><head>"
                    "<meta property='og:title' content='#hiring #fullstack | TechStack India' />"
                    "<meta property='og:description' content='Techstack India is hiring a Full Stack Developer (Fresher). "
                    "You will work with React, Node.js, MongoDB, HTML, and CSS. Send CV to hr@techstackindia.com' />"
                    "</head><body>Sign in Join now</body></html>"
                ),
            )
            brevo_mock = mock.post("https://api.brevo.com/v3/smtp/email").respond(
                201, json={"messageId": "<tailored-msg-1>"}
            )

            insp = await client.post(
                "/api/v1/agent/inspect-url",
                headers=headers,
                json={
                    "url": "https://www.linkedin.com/posts/hiring-fullstack-share-123/",
                    "auto_tailor": True,
                },
            )
            assert insp.status_code == 200
            data = insp.json()
            assert data["job"]["company"] == "TechStack India"
            assert "Full Stack Developer" in data["job"]["title"]
            assert "hr@techstackindia.com" in data["job"]["recruiter_emails"]
            assert "https://github.com/SurinderTech" in data["email_draft"]["body"]
            assert data["tailored_resume"] is not None
            assert data["tailored_resume"]["tailored_filename"].endswith(".docx")

            tailored_b64 = data["tailored_resume"]["tailored_file_b64"]
            tailored_name = data["tailored_resume"]["tailored_filename"]

            sent = await client.post(
                "/api/v1/agent/apply-email",
                headers=headers,
                json={
                    "url": data["job"]["url"],
                    "job_title": data["job"]["title"],
                    "company": data["job"]["company"],
                    "recipient_email": "hr@techstackindia.com",
                    "subject": data["email_draft"]["subject"],
                    "body": data["email_draft"]["body"],
                    "attach_resume": True,
                    "custom_attachment_b64": tailored_b64,
                    "custom_attachment_filename": tailored_name,
                },
            )
            assert sent.status_code == 200
            assert sent.json()["resume_filename"] == tailored_name
            sent_payload = json.loads(brevo_mock.calls[0].request.content.decode("utf-8"))
            assert sent_payload["attachment"][0]["name"] == tailored_name
            assert sent_payload["attachment"][0]["content"] == tailored_b64
    finally:
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_playwright_ws_resolution_and_vercel_guard(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    from app.engine.auto_apply import resolve_playwright_ws_endpoint

    assert (
        resolve_playwright_ws_endpoint("my_token_123")
        == "wss://production-sfo.browserless.io?token=my_token_123"
    )
    assert (
        resolve_playwright_ws_endpoint("wss://custom-browser.example.com?token=abc")
        == "wss://custom-browser.example.com?token=abc"
    )

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("BROWSERLESS_API_KEY", "")
    monkeypatch.setenv("PLAYWRIGHT_WS_ENDPOINT", "")
    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        reg = await client.post(
            "/api/v1/auth/register",
            json={"email": "pw-guard@example.com", "password": "StrongPassword123"},
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        with respx.mock(assert_all_called=False) as mock:
            mock.get("https://boards.greenhouse.io/acme/jobs/1").respond(
                200, text="<form><input name='email' type='email' /></form>"
            )
            res = await client.post(
                "/api/v1/agent/auto-apply",
                headers=headers,
                json={"url": "https://boards.greenhouse.io/acme/jobs/1", "submit": False},
            )
            assert res.status_code == 200
            assert res.json()["status"] == "cloud_browser_token_required"
    finally:
        get_settings.cache_clear()

