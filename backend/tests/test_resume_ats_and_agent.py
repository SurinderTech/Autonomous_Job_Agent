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


@pytest.mark.asyncio
async def test_email_sanitizer_blocks_placeholders_hallucinated_urls_and_renders_br(
    monkeypatch: pytest.MonkeyPatch,
):
    from types import SimpleNamespace

    from app.engine.direct_agent import draft_application_email
    from app.engine.resume_parser import extract_profile_insights, extract_text_from_resume
    from app.notifications.email import send_job_application_email

    # 1. PDF hyperlink extraction (/Annots /A /URI)
    from pypdf import PdfWriter
    from pypdf.generic import ArrayObject, DictionaryObject, NameObject, TextStringObject

    buf = io.BytesIO()
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    annot = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Annot"),
            NameObject("/Subtype"): NameObject("/Link"),
            NameObject("/Rect"): ArrayObject(),
            NameObject("/A"): DictionaryObject(
                {
                    NameObject("/S"): NameObject("/URI"),
                    NameObject("/URI"): TextStringObject("https://github.com/SurinderTech"),
                }
            ),
        }
    )
    page[NameObject("/Annots")] = ArrayObject([annot])
    writer.write(buf)

    extracted_txt, _ = extract_text_from_resume("resume.pdf", "application/pdf", buf.getvalue())
    insights = extract_profile_insights(extracted_txt)
    assert insights["github_url"] == "https://github.com/SurinderTech"

    # 2. LLM output containing hallucinated GitHub URL + [Your LinkedIn URL] placeholders
    from app.core.config import get_settings

    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test-key")
    monkeypatch.setenv("BREVO_API_KEY", "xkeysib-test-key")
    monkeypatch.setenv("BREVO_SENDER_EMAIL", "alerts@autonomous-job-agent.ai")
    get_settings.cache_clear()

    fake_llm_resp = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=json.dumps(
                        {
                            "subject": "Application for Full Stack Developer — Surinder Kumar",
                            "body": (
                                "Dear Hiring Team at Synlumex AI,\n\n"
                                "My GitHub profile (https://github.com/wrongguesseduser) showcases Operator AI "
                                "and GrowthOS built with Python and FastAPI.\n\n"
                                "I have attached my tailored resume for your review.\n\n"
                                "Best regards, Surinder Kumar Punjab, India +91 9797486509 "
                                "LinkedIn: [Your LinkedIn URL] GitHub: [Your GitHub URL]"
                            ),
                        }
                    )
                )
            )
        ]
    )

    async def _fake_acompletion(**kwargs):
        return fake_llm_resp

    monkeypatch.setattr("litellm.acompletion", _fake_acompletion)
    try:
        user = SimpleNamespace(email="surinderkumar3182@gmail.com", full_name="Surinder Kumar")
        profile = SimpleNamespace(
            phone="+91 9797486509",
            location="Punjab, India",
            headline="Full Stack & AI Engineer",
            summary="Built Operator AI and GrowthOS.",
            experience_years=1,
            github_url="https://github.com/SurinderTech",
            linkedin_url=None,
            portfolio_url=None,
            resume_text="Surinder Kumar\nBuilt Operator AI with FastAPI and GrowthOS with Next.js.",
        )
        draft = await draft_application_email(
            user,
            profile,
            [],
            job_title="Full Stack Developer",
            company="Synlumex AI",
            job_description="FastAPI, Python, Next.js",
        )
        body = draft["body"]
        assert "wrongguesseduser" not in body
        assert "[Your" not in body
        assert "LinkedIn:" not in body
        assert "Best regards,\nSurinder Kumar\nPunjab, India\n+91 9797486509\nsurinderkumar3182@gmail.com\nGitHub: https://github.com/SurinderTech" in body

        # 3. Verify dense 4-sentence LLM paragraphs get automatically split into scannable 2-3 line chunks
        dense_resp = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=json.dumps(
                            {
                                "subject": "Full Stack Developer — Surinder Kumar",
                                "body": (
                                    "Dear Hiring Team at Synlumex AI,\n"
                                    "I built Operator AI for autonomous multi-agent business workflows using Python and FastAPI. "
                                    "At ThinkNEXT Technologies, I shipped a Resume Intelligence Platform powered by PostgreSQL and LLMs. "
                                    "I also launched GrowthOS with Next.js and React.js for daily AI-guided execution. "
                                    "I have attached my resume for your review and would love to connect."
                                ),
                            }
                        )
                    )
                )
            ]
        )

        async def _fake_dense(**kwargs):
            return dense_resp

        monkeypatch.setattr("litellm.acompletion", _fake_dense)
        dense_draft = await draft_application_email(
            user,
            profile,
            [],
            job_title="Full Stack Developer",
            company="Synlumex AI",
            job_description="Python, FastAPI, Next.js",
        )
        # Greeting + 2-sentence chunks + signature => at least 4 paragraph blocks separated by \n\n
        assert len(dense_draft["body"].split("\n\n")) >= 4
        assert dense_draft["body"].startswith("Dear Hiring Team at Synlumex AI,\n\n")

        with respx.mock(assert_all_called=True) as mock:
            brevo_mock = mock.post("https://api.brevo.com/v3/smtp/email").respond(
                201, json={"messageId": "<clean-email-1>"}
            )
            await send_job_application_email(
                "hr@synlumex.com",
                draft["subject"],
                body,
                candidate_name="Surinder Kumar",
                candidate_email="surinderkumar3182@gmail.com",
            )
            sent_payload = json.loads(brevo_mock.calls[0].request.content.decode("utf-8"))
            assert "Best regards,<br>Surinder Kumar<br>Punjab, India<br>+91 9797486509" in sent_payload["htmlContent"]
    finally:
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_browserless_reports_no_form_found_when_zero_fields_filled(
    monkeypatch: pytest.MonkeyPatch,
):
    from app.engine.auto_apply import _execute_via_browserless_function
    from app.engine.direct_agent import _extract_candidate_emails

    # Verify obfuscated & mailto email extraction
    emails = _extract_candidate_emails(
        '<a href="mailto:careers@acme-ai.io">Email us</a>',
        "Or send to talent [at] acme-ai [dot] io",
    )
    assert "careers@acme-ai.io" in emails
    assert "talent@acme-ai.io" in emails

    plan = {
        "url": "https://www.simplyhired.co.in/job/abc",
        "platform": "generic",
        "fields": [{"key": "first_name", "label": "First Name", "type": "text", "selector": "input", "value": "Surinder"}],
        "steps": [],
    }
    with respx.mock(assert_all_called=True) as mock:
        mock.post("https://production-sfo.browserless.io/function?token=tok_123").respond(
            200,
            json={
                "finalStatus": "no_form_found",
                "finalUrl": "https://www.simplyhired.co.in/job/abc",
                "filledCount": 0,
                "steps": [
                    {"step": 1, "action": "navigate", "detail": "https://www.simplyhired.co.in/job/abc", "status": "done"},
                    {"step": 2, "action": "fill_field", "key": "first_name", "status": "skipped_not_found"},
                ],
                "screenshotB64": "AQID",
            },
        )
        res = await _execute_via_browserless_function(
            "https://production-sfo.browserless.io/function?token=tok_123",
            plan,
            submit=True,
            resume_b64=None,
            resume_filename="resume.pdf",
            candidate_full_name="Surinder Kumar",
        )
        assert res["status"] == "no_form_found"
        assert res["executed"] is False
        assert "No fillable application form fields were found" in res["message"]


