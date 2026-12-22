from httpx import AsyncClient, Response
import pytest
import respx

from app.sources.ashby import AshbySource
from app.sources.greenhouse import GreenhouseSource
from app.sources.lever import LeverSource
from app.sources.personio import PersonioSource
from app.sources.recruitee import RecruiteeSource
from app.sources.remoteok import RemoteOKSource
from app.sources.remotive import RemotiveSource
from app.sources.smartrecruiters import SmartRecruitersSource
from app.sources.workable import WorkableSource


@pytest.mark.asyncio
async def test_primary_and_free_ats_adapters_normalize_rich_fields():
    with respx.mock(assert_all_called=True) as mock:
        mock.get("https://boards-api.greenhouse.io/v1/boards/stripe/jobs").mock(
            return_value=Response(
                200,
                json={
                    "jobs": [
                        {
                            "id": 1001,
                            "title": "Senior Backend Engineer, Python",
                            "company_name": "Stripe",
                            "location": {"name": "Remote - US"},
                            "departments": [{"name": "Payments Infrastructure"}],
                            "content": "<p>Build distributed systems with Python, FastAPI and PostgreSQL.</p>",
                            "absolute_url": "https://boards.greenhouse.io/stripe/jobs/1001",
                            "updated_at": "2026-12-01T10:00:00Z",
                        }
                    ]
                },
            )
        )
        gh = GreenhouseSource()
        gh_jobs = await gh.fetch_jobs("stripe", company_name="Stripe")
        assert gh.requires_api_key is False
        assert len(gh_jobs) == 1
        assert gh_jobs[0].department == "Payments Infrastructure"
        assert gh_jobs[0].experience_level == "senior"
        assert gh_jobs[0].workplace_type == "remote"

        mock.get("https://api.lever.co/v0/postings/palantir?mode=json").mock(
            return_value=Response(
                200,
                json=[
                    {
                        "id": "lev-99",
                        "text": "Staff Machine Learning Engineer",
                        "categories": {
                            "location": "New York, NY",
                            "department": "AI Platform",
                            "commitment": "Full-time",
                        },
                        "workplaceType": "hybrid",
                        "description": "<p>PyTorch and distributed training pipelines.</p>",
                        "hostedUrl": "https://jobs.lever.co/palantir/lev-99",
                        "applyUrl": "https://jobs.lever.co/palantir/lev-99/apply",
                        "createdAt": 1700000000000,
                    }
                ],
            )
        )
        lever = LeverSource()
        lever_jobs = await lever.fetch_jobs("palantir", company_name="Palantir")
        assert lever.requires_api_key is False
        assert lever_jobs[0].department == "AI Platform"
        assert lever_jobs[0].workplace_type == "hybrid"
        assert lever_jobs[0].experience_level == "lead"

        mock.get("https://api.ashbyhq.com/posting-api/job-board/linear?includeCompensation=true").mock(
            return_value=Response(
                200,
                json={
                    "jobs": [
                        {
                            "id": "ash-1",
                            "title": "Product Engineer",
                            "department": "Engineering",
                            "location": "Remote",
                            "isRemote": True,
                            "employmentType": "FullTime",
                            "descriptionHtml": "<p>React, TypeScript, GraphQL</p>",
                            "applyUrl": "https://jobs.ashbyhq.com/linear/ash-1/application",
                            "publishedAt": "2026-12-01T00:00:00Z",
                            "compensation": {
                                "summaryComponents": [
                                    {
                                        "compensationType": "Salary",
                                        "currencyCode": "USD",
                                        "minValue": 180000,
                                        "maxValue": 230000,
                                    }
                                ]
                            },
                        }
                    ]
                },
            )
        )
        ashby = AshbySource()
        ashby_jobs = await ashby.fetch_jobs("linear", company_name="Linear")
        assert ashby.requires_api_key is False
        assert ashby_jobs[0].department == "Engineering"
        assert ashby_jobs[0].salary_min == 180000
        assert ashby_jobs[0].salary_max == 230000
        assert ashby_jobs[0].currency == "USD"

        mock.get("https://api.smartrecruiters.com/v1/companies/BoschGroup/postings").mock(
            return_value=Response(
                200,
                json={
                    "content": [
                        {
                            "id": "74400001",
                            "name": "Junior Cloud Engineer",
                            "company": {"name": "Bosch"},
                            "location": {"city": "Bengaluru", "country": "India", "remote": False},
                            "department": {"label": "Cloud Engineering"},
                            "typeOfEmployment": {"label": "Full-time"},
                            "experienceLevel": {"label": "Entry level"},
                            "releasedDate": "2026-12-02T09:00:00Z",
                            "ref": "https://api.smartrecruiters.com/v1/companies/BoschGroup/postings/74400001",
                        }
                    ]
                },
            )
        )
        sr = SmartRecruitersSource()
        sr_jobs = await sr.fetch_jobs("BoschGroup", company_name="Bosch")
        assert sr_jobs[0].apply_url == "https://jobs.smartrecruiters.com/BoschGroup/74400001"
        assert sr_jobs[0].department == "Cloud Engineering"
        assert sr_jobs[0].experience_level in ("entry level", "entry", "junior")

        mock.post("https://apply.workable.com/api/v3/accounts/acme/jobs").mock(
            return_value=Response(
                200,
                json={
                    "results": [
                        {
                            "shortcode": "WK123",
                            "title": "DevOps Engineer",
                            "department": "Platform",
                            "remote": True,
                            "type": "full",
                            "location": {"city": "London", "country": "UK"},
                            "url": "https://apply.workable.com/acme/j/WK123/",
                            "published_at": "2026-12-01T12:00:00Z",
                        }
                    ]
                },
            )
        )
        wk = WorkableSource()
        wk_jobs = await wk.fetch_jobs("acme", company_name="Acme")
        assert wk_jobs[0].department == "Platform"
        assert wk_jobs[0].workplace_type == "remote"


@pytest.mark.asyncio
async def test_new_free_adapters_recruitee_personio_remotive_remoteok():
    with respx.mock(assert_all_called=True) as mock:
        mock.get("https://acme.recruitee.com/api/offers/").mock(
            return_value=Response(
                200,
                json={
                    "offers": [
                        {
                            "id": 445,
                            "slug": "fastapi-backend",
                            "title": "FastAPI Backend Engineer",
                            "company_name": "Acme EU",
                            "department": "Core API",
                            "city": "Amsterdam",
                            "country": "Netherlands",
                            "remote": True,
                            "min_salary": 75000,
                            "max_salary": 95000,
                            "currency": "EUR",
                            "description": "<p>Python FastAPI Docker Redis</p>",
                            "careers_apply_url": "https://acme.recruitee.com/o/fastapi-backend/c/new",
                            "published_at": "2026-12-03T10:00:00Z",
                        }
                    ]
                },
            )
        )
        rec = RecruiteeSource()
        rec_jobs = await rec.fetch_jobs("acme")
        assert rec.requires_api_key is False
        assert rec_jobs[0].company == "Acme EU"
        assert rec_jobs[0].salary_min == 75000
        assert "python" in [s.lower() for s in rec_jobs[0].required_skills]

        xml_payload = """<?xml version="1.0" encoding="UTF-8"?>
        <workzag-jobs>
          <position>
            <id>9001</id>
            <subcompany>Personio SE</subcompany>
            <office>Munich</office>
            <department>Engineering</department>
            <name>Senior Data Engineer</name>
            <employmentType>permanent</employmentType>
            <seniority>senior</seniority>
            <schedule>full-time</schedule>
            <createdAt>2026-12-01T08:00:00+00:00</createdAt>
            <applyUrl>https://personio.jobs.personio.de/job/9001</applyUrl>
            <jobDescriptions>
              <jobDescription>
                <name>About the role</name>
                <value>&lt;p&gt;Build SQL and Python data pipelines on AWS.&lt;/p&gt;</value>
              </jobDescription>
            </jobDescriptions>
          </position>
        </workzag-jobs>"""
        mock.get("https://personio.jobs.personio.de/xml").mock(
            return_value=Response(200, text=xml_payload)
        )
        per = PersonioSource()
        per_jobs = await per.fetch_jobs("personio")
        assert per.requires_api_key is False
        assert len(per_jobs) == 1
        assert per_jobs[0].experience_level == "senior"
        assert per_jobs[0].department == "Engineering"
        assert "aws" in [s.lower() for s in per_jobs[0].required_skills]

        mock.get("https://remotive.com/api/remote-jobs", params={"limit": "50"}).mock(
            return_value=Response(
                200,
                json={
                    "jobs": [
                        {
                            "id": 777,
                            "url": "https://remotive.com/remote-jobs/software-dev/backend-777",
                            "title": "Remote Backend Developer",
                            "company_name": "RemoteCo",
                            "category": "Software Development",
                            "tags": ["python", "fastapi"],
                            "job_type": "full_time",
                            "publication_date": "2026-12-04T11:00:00",
                            "candidate_required_location": "Worldwide",
                            "description": "<p>PostgreSQL and Redis experience.</p>",
                        }
                    ]
                },
            )
        )
        remotive = RemotiveSource()
        rem_jobs = await remotive.fetch_jobs("")
        assert rem_jobs[0].workplace_type == "remote"
        assert rem_jobs[0].department == "Software Development"
        assert "fastapi" in [s.lower() for s in rem_jobs[0].required_skills]

        mock.get("https://remoteok.com/api").mock(
            return_value=Response(
                200,
                json=[
                    {"legal": "RemoteOK API legal header"},
                    {
                        "id": "888",
                        "position": "Staff Platform Engineer",
                        "company": "CloudScale",
                        "location": "Anywhere",
                        "tags": ["kubernetes", "terraform"],
                        "salary_min": 190000,
                        "salary_max": 240000,
                        "description": "<p>Go and Kubernetes platform work.</p>",
                        "apply_url": "https://remoteok.com/remote-jobs/888",
                        "date": "2026-12-05T09:00:00+00:00",
                    },
                ],
            )
        )
        rok = RemoteOKSource()
        rok_jobs = await rok.fetch_jobs("")
        assert len(rok_jobs) == 1
        assert rok_jobs[0].external_id == "888"
        assert rok_jobs[0].salary_min == 190000
        assert rok_jobs[0].experience_level == "lead"


@pytest.mark.asyncio
async def test_company_registry_crud_incremental_sync_and_expiry_e2e(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    from app.core.config import get_settings

    monkeypatch.setattr("app.engine.matcher._has_configured_llm_key", lambda: False)
    get_settings.cache_clear()

    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "registry_tester@autonomous-job-agent.ai",
            "password": "StrongPassword123",
            "full_name": "Registry Tester",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Ensure Greenhouse source exists
    src_create = await client.post(
        "/api/v1/sources",
        headers=headers,
        json={
            "name": "Greenhouse ATS",
            "adapter_type": "greenhouse",
            "category": "ats",
            "poll_interval_seconds": 180,
        },
    )
    assert src_create.status_code in (201, 409)
    sources_list = (await client.get("/api/v1/sources", headers=headers)).json()
    gh_source = next(s for s in sources_list if s["adapter_type"] == "greenhouse")
    assert gh_source["requires_api_key"] is False
    assert gh_source["supports_company_boards"] is True

    board_jobs_phase1 = {
        "jobs": [
            {
                "id": 101,
                "title": "Backend Engineer",
                "company_name": "DemoCo",
                "location": {"name": "Remote"},
                "departments": [{"name": "Engineering"}],
                "content": "<p>Python FastAPI SQL</p>",
                "absolute_url": "https://boards.greenhouse.io/democo/jobs/101",
            },
            {
                "id": 102,
                "title": "Data Engineer",
                "company_name": "DemoCo",
                "location": {"name": "London"},
                "departments": [{"name": "Data"}],
                "content": "<p>PostgreSQL and Python</p>",
                "absolute_url": "https://boards.greenhouse.io/democo/jobs/102",
            },
        ]
    }
    board_jobs_phase2 = {"jobs": [board_jobs_phase1["jobs"][0]]}  # Job 102 removed!

    with respx.mock(assert_all_called=False) as mock:
        route = mock.get("https://boards-api.greenhouse.io/v1/boards/democo/jobs").mock(
            return_value=Response(200, json=board_jobs_phase1)
        )

        # 1. Live validation
        val_res = await client.post(
            "/api/v1/sources/monitors/validate",
            headers=headers,
            json={
                "adapter_type": "greenhouse",
                "identifier": "democo",
                "company_name": "DemoCo",
                "careers_url": "https://democo.example/careers",
            },
        )
        assert val_res.status_code == 200
        assert val_res.json()["valid"] is True
        assert val_res.json()["jobs_found"] == 2

        # 2. Add company monitor
        mon_res = await client.post(
            f"/api/v1/sources/{gh_source['id']}/monitors",
            headers=headers,
            json={
                "company_name": "DemoCo",
                "identifier": "democo",
                "careers_url": "https://democo.example/careers",
            },
        )
        assert mon_res.status_code == 201
        monitor_id = mon_res.json()["id"]
        assert mon_res.json()["careers_url"] == "https://democo.example/careers"

        # 3. Initial sync collects 2 jobs
        sync1 = await client.post(
            f"/api/v1/sources/monitors/{monitor_id}/sync", headers=headers
        )
        assert sync1.status_code == 200
        assert sync1.json()["jobs_fetched"] == 2
        assert sync1.json()["jobs_created"] == 2
        assert sync1.json()["jobs_expired"] == 0

        # 4. Incremental re-sync where job 102 disappeared -> 1 deduplicated, 1 expired!
        route.mock(return_value=Response(200, json=board_jobs_phase2))
        sync2 = await client.post(
            f"/api/v1/sources/monitors/{monitor_id}/sync", headers=headers
        )
        assert sync2.status_code == 200
        assert sync2.json()["jobs_fetched"] == 1
        assert sync2.json()["jobs_created"] == 0
        assert sync2.json()["jobs_deduplicated"] == 1
        assert sync2.json()["jobs_expired"] == 1

        # 5. Overview reflects active vs expired jobs and platform counts
        overview = await client.get("/api/v1/sources/overview", headers=headers)
        assert overview.status_code == 200
        ov = overview.json()
        assert ov["total_companies_tracked"] >= 1
        assert ov["active_jobs"] == 1
        assert ov["expired_jobs"] == 1

        # 6. Edit monitor (update name & pause)
        patch_res = await client.patch(
            f"/api/v1/sources/monitors/{monitor_id}",
            headers=headers,
            json={"company_name": "DemoCo Inc", "is_enabled": False},
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["company_name"] == "DemoCo Inc"
        assert patch_res.json()["is_enabled"] is False

        # 7. Delete monitor cleanly
        del_res = await client.delete(
            f"/api/v1/sources/monitors/{monitor_id}", headers=headers
        )
        assert del_res.status_code == 200
        assert del_res.json()["deleted"] is True


@pytest.mark.asyncio
async def test_scheduled_sync_auth_and_execution(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    from app.core.config import get_settings

    monkeypatch.setenv("CRON_SECRET", "")
    get_settings.cache_clear()
    unconfigured = await client.post("/api/v1/sources/scheduled-sync")
    assert unconfigured.status_code == 503

    monkeypatch.setenv("CRON_SECRET", "super-secret-cron-token-123456")
    get_settings.cache_clear()

    bad = await client.post(
        "/api/v1/sources/scheduled-sync",
        headers={"Authorization": "Bearer wrong-token"},
    )
    assert bad.status_code == 401

    with respx.mock(assert_all_called=False) as mock:
        mock.get("https://remotive.com/api/remote-jobs", params={"limit": "50"}).mock(
            return_value=Response(200, json={"jobs": []})
        )
        mock.get("https://remoteok.com/api").mock(return_value=Response(200, json=[]))
        mock.get("https://www.arbeitnow.com/api/job-board-api").mock(
            return_value=Response(200, json={"data": []})
        )
        ok = await client.post(
            "/api/v1/sources/scheduled-sync",
            headers={"Authorization": "Bearer super-secret-cron-token-123456"},
        )
        assert ok.status_code == 200
        assert ok.json()["sources_synced"] == 3


@pytest.mark.asyncio
async def test_public_ats_preview_and_orchestrated_auto_applier(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    from app.core.config import get_settings

    monkeypatch.setattr("app.engine.matcher._has_configured_llm_key", lambda: False)
    get_settings.cache_clear()

    # 1. Guest landing-page ATS scan (no auth required)
    sample_resume = (
        "Jane Doe\n"
        "Senior Python Engineer | jane@example.com | +1 555-234-5678\n"
        "https://linkedin.com/in/janedoe | https://github.com/janedoe\n\n"
        "SUMMARY\nExperienced backend developer specializing in FastAPI and PostgreSQL.\n\n"
        "EXPERIENCE\n"
        "- Built distributed APIs reducing p99 latency by 45% for 200k daily users.\n"
        "- Automated deployment pipelines across Docker and Kubernetes.\n\n"
        "EDUCATION\nB.S. Computer Science\n\n"
        "SKILLS\nPython, FastAPI, PostgreSQL, Docker, Redis, Playwright"
    )
    preview = await client.post(
        "/api/v1/profile/ats-preview",
        data={"resume_text": sample_resume, "target_job_title": "Python Backend Engineer"},
    )
    assert preview.status_code == 200
    body = preview.json()
    assert body["ats_report"]["overall_score"] >= 55
    assert "Python" in body["ats_report"]["detected_skills"]

    # 2. Authenticated Orchestrated Auto-Applier dry-run on live matched job
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "orch_tester@autonomous-job-agent.ai",
            "password": "StrongPassword123",
            "full_name": "Orch Tester",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Ensure profile has resume text & skills
    await client.put(
        "/api/v1/profile",
        headers=headers,
        json={"headline": "Python Engineer", "summary": "FastAPI, Python, PostgreSQL"},
    )

    with respx.mock(assert_all_called=False) as mock:
        mock.get("https://remotive.com/api/remote-jobs", params={"limit": "50"}).mock(
            return_value=Response(
                200,
                json={
                    "jobs": [
                        {
                            "id": 9912,
                            "url": "https://jobs.example.com/roles/python-api",
                            "title": "Python Backend Engineer",
                            "company_name": "ExampleCorp",
                            "category": "Software Development",
                            "tags": ["python", "fastapi"],
                            "job_type": "full_time",
                            "candidate_required_location": "Remote",
                            "description": "<p>Build FastAPI services with Python and PostgreSQL.</p>",
                        }
                    ]
                },
            )
        )
        mock.get("https://remoteok.com/api").mock(return_value=Response(200, json=[]))
        mock.get("https://www.arbeitnow.com/api/job-board-api").mock(
            return_value=Response(200, json={"data": []})
        )
        mock.get("https://jobs.example.com/roles/python-api").mock(
            return_value=Response(
                200,
                text=(
                    "<html><body><h1>Python Backend Engineer</h1>"
                    "<p>Send resumes to careers@examplecorp.io</p></body></html>"
                ),
            )
        )

        orch = await client.post(
            "/api/v1/agent/orchestrate",
            headers=headers,
            json={
                "keywords": ["Python", "FastAPI"],
                "min_match_score": 40,
                "max_applications": 2,
                "run_discovery": True,
                "enable_email_apply": True,
                "enable_form_apply": True,
                "dry_run": True,
            },
        )
        assert orch.status_code == 200
        res = orch.json()
        assert res["mode"] == "dry_run"
        assert res["jobs_evaluated"] == 1
        assert res["items"][0]["recipient_email"] == "careers@examplecorp.io"
        assert res["items"][0]["email_status"] == "preview_ready"
        assert res["items"][0]["form_status"] == "planned"


@pytest.mark.asyncio
async def test_universal_chat_auto_apply_role_filter_and_browserless_fallback(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    from app.core.config import get_settings

    monkeypatch.setattr("app.engine.matcher._has_configured_llm_key", lambda: False)
    monkeypatch.setenv("BROWSERLESS_API_KEY", "test_browserless_token_123")
    get_settings.cache_clear()

    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "chat_tester@autonomous-job-agent.ai",
            "password": "StrongPassword123",
            "full_name": "Chat Tester",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    await client.put(
        "/api/v1/profile",
        headers=headers,
        json={
            "headline": "Python Backend Engineer",
            "summary": "Python, FastAPI, PostgreSQL, Docker",
            "experience_years": 3,
            "experience_level": "mid-level",
        },
    )

    pw_stat = await client.get("/api/v1/agent/playwright-status", headers=headers)
    assert pw_stat.status_code == 200
    assert pw_stat.json()["ready"] is True
    assert pw_stat.json()["mode"] == "browserless_cloud"

    # Seed one matching resume-role job and one off-resume role job
    with respx.mock(assert_all_called=False) as mock:
        mock.get("https://remotive.com/api/remote-jobs", params={"limit": "50"}).mock(
            return_value=Response(
                200,
                json={
                    "jobs": [
                        {
                            "id": 3001,
                            "url": "https://jobs.example.com/backend-python",
                            "title": "Python Backend Engineer",
                            "company_name": "BackendCo",
                            "category": "Software Development",
                            "tags": ["python", "fastapi", "postgresql"],
                            "job_type": "full_time",
                            "candidate_required_location": "Remote",
                            "description": "<p>Python, FastAPI, PostgreSQL, Docker.</p>",
                        },
                        {
                            "id": 3002,
                            "url": "https://jobs.example.com/account-executive",
                            "title": "Enterprise Sales Account Executive",
                            "company_name": "SalesCo",
                            "category": "Sales",
                            "tags": ["sales"],
                            "job_type": "full_time",
                            "candidate_required_location": "Remote",
                            "description": "<p>Outbound B2B enterprise sales.</p>",
                        },
                    ]
                },
            )
        )
        mock.get("https://remoteok.com/api").mock(return_value=Response(200, json=[]))
        mock.get("https://www.arbeitnow.com/api/job-board-api").mock(
            return_value=Response(200, json={"data": []})
        )
        mock.get("https://jobs.example.com/backend-python").mock(
            return_value=Response(200, text="<html><body><h1>Python Backend Engineer</h1></body></html>")
        )
        mock.post("https://production-sfo.browserless.io/function").mock(
            return_value=Response(
                200,
                json={
                    "finalStatus": "filled_preview",
                    "steps": [{"step": 1, "action": "navigate", "status": "done"}],
                    "screenshotB64": "ZmFrZV9wbmc=",
                },
            )
        )

        # Run discovery via Universal Chat
        disc_chat = await client.post(
            "/api/v1/agent/chat",
            headers=headers,
            json={"message": "Find Python FastAPI remote jobs", "auto_apply_mode": False},
        )
        assert disc_chat.status_code == 200
        assert disc_chat.json()["actions_taken"][0]["tool"] == "discover_jobs"

        # Check Playwright fallback execution directly
        pw_run = await client.post(
            "/api/v1/agent/auto-apply",
            headers=headers,
            json={"url": "https://jobs.example.com/backend-python", "submit": False},
        )
        assert pw_run.status_code == 200
        assert pw_run.json()["executed"] is True
        assert pw_run.json()["status"] == "filled_preview"

        # Run Auto-Apply Mode (>70% + resume roles only) via Universal Chat (dry run)
        chat_auto = await client.post(
            "/api/v1/agent/chat",
            headers=headers,
            json={
                "message": "Preview auto apply mode for jobs above 70%",
                "auto_apply_mode": True,
            },
        )
        assert chat_auto.status_code == 200
        data = chat_auto.json()
        assert data["actions_taken"][0]["tool"] == "orchestrated_auto_apply"
        # Off-role Sales Executive must never appear in evaluated items
        titles = [c["title"] for c in data["cards"]]
        assert "Enterprise Sales Account Executive" not in titles


@pytest.mark.asyncio
async def test_email_apply_sends_gmail_bcc_and_applications_endpoint(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    import json
    from app.core.config import get_settings

    monkeypatch.setenv("BREVO_API_KEY", "xkeysib-test-key")
    monkeypatch.setenv("BREVO_SENDER_EMAIL", "alerts@autonomous-job-agent.ai")
    get_settings.cache_clear()

    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "bcc_tester@gmail.com",
            "password": "StrongPassword123",
            "full_name": "BCC Tester",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    captured_payloads: list[dict] = []

    def _capture_brevo(request):
        captured_payloads.append(json.loads(request.content.decode("utf-8")))
        return Response(201, json={"messageId": "<msg-brevo-999@brevo.test>"})

    with respx.mock(assert_all_called=True) as mock:
        mock.post("https://api.brevo.com/v3/smtp/email").mock(side_effect=_capture_brevo)

        send_res = await client.post(
            "/api/v1/agent/apply-email",
            headers=headers,
            json={
                "url": "https://careers.example.com/jobs/python-dev",
                "job_title": "Python Backend Developer",
                "company": "VerifyCorp",
                "recipient_email": "hr@verifycorp.com",
                "subject": "Application for Python Backend Developer",
                "body": "Dear Hiring Team,\n\nI would love to apply for the Python Backend Developer position.",
                "attach_resume": False,
            },
        )
        assert send_res.status_code == 200
        res_json = send_res.json()
        assert res_json["provider_message_id"] == "<msg-brevo-999@brevo.test>"
        assert res_json["bcc_sent_to"] == "bcc_tester@gmail.com"
        assert captured_payloads[0]["bcc"] == [{"email": "bcc_tester@gmail.com"}]

    apps = await client.get("/api/v1/jobs/applications?status_filter=applied_only", headers=headers)
    assert apps.status_code == 200
    items = apps.json()
    assert len(items) == 1
    assert items[0]["company"] == "VerifyCorp"
    assert items[0]["recipient_email"] == "hr@verifycorp.com"
    assert items[0]["provider_message_id"] == "<msg-brevo-999@brevo.test>"
    assert items[0]["bcc_copy"] is True


@pytest.mark.asyncio
async def test_playwright_submission_sends_gmail_receipt_and_tracks_proof(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    import json
    from app.core.config import get_settings

    monkeypatch.setenv("BREVO_API_KEY", "xkeysib-test-key")
    monkeypatch.setenv("BREVO_SENDER_EMAIL", "alerts@autonomous-job-agent.ai")
    monkeypatch.setenv("BROWSERLESS_API_KEY", "test_browserless_token_123")
    get_settings.cache_clear()

    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "pw_receipt_user@gmail.com",
            "password": "StrongPassword123",
            "full_name": "PW Receipt",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    brevo_payloads: list[dict] = []

    def _capture_brevo(request):
        brevo_payloads.append(json.loads(request.content.decode("utf-8")))
        return Response(201, json={"messageId": "<msg-pw-receipt-777@brevo.test>"})

    with respx.mock(assert_all_called=True) as mock:
        mock.get("https://boards.greenhouse.io/acme/jobs/42").mock(
            return_value=Response(200, text="<html><body><form><input name='email' type='email'/><button type='submit'>Apply</button></form></body></html>")
        )
        mock.post("https://production-sfo.browserless.io/function").mock(
            return_value=Response(
                200,
                json={
                    "finalStatus": "submitted",
                    "steps": [{"step": 1, "action": "submit", "status": "done"}],
                    "screenshotB64": "ZmFrZV9wbmc=",
                },
            )
        )
        mock.post("https://api.brevo.com/v3/smtp/email").mock(side_effect=_capture_brevo)

        res = await client.post(
            "/api/v1/agent/auto-apply",
            headers=headers,
            json={"url": "https://boards.greenhouse.io/acme/jobs/42", "submit": True},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "submitted"
        assert data["receipt_email_sent"] is True
        assert data["receipt_message_id"] == "<msg-pw-receipt-777@brevo.test>"
        assert brevo_payloads[0]["to"] == [{"email": "pw_receipt_user@gmail.com"}]
        assert "[Application Submitted]" in brevo_payloads[0]["subject"]

    apps = await client.get("/api/v1/jobs/applications?status_filter=applied_only", headers=headers)
    assert apps.status_code == 200
    items = apps.json()
    assert len(items) == 1
    assert items[0]["method"] == "auto_apply"
    assert items[0]["provider_message_id"] == "<msg-pw-receipt-777@brevo.test>"
    assert items[0]["bcc_copy"] is True


@pytest.mark.asyncio
async def test_universal_chat_named_job_apply_for_this(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    from app.core.config import get_settings

    monkeypatch.setattr("app.engine.matcher._has_configured_llm_key", lambda: False)
    monkeypatch.setenv("BREVO_API_KEY", "xkeysib-test-key")
    monkeypatch.setenv("BROWSERLESS_API_KEY", "test_browserless_token_123")
    get_settings.cache_clear()

    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "named_apply@gmail.com",
            "password": "StrongPassword123",
            "full_name": "Named Apply",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    await client.put(
        "/api/v1/profile",
        headers=headers,
        json={"headline": "AI Engineer", "summary": "Python, FastAPI, AI Systems"},
    )

    with respx.mock(assert_all_called=False) as mock:
        mock.get("https://remotive.com/api/remote-jobs", params={"limit": "50"}).mock(
            return_value=Response(200, json={"jobs": []})
        )
        mock.get("https://remoteok.com/api").mock(return_value=Response(200, json=[]))
        mock.get("https://www.arbeitnow.com/api/job-board-api").mock(
            return_value=Response(
                200,
                json={
                    "data": [
                        {
                            "slug": "swe-intern-summer-2027",
                            "title": "Software Engineer, Intern, Summer 2027",
                            "company_name": "FutureTech",
                            "location": "Remote",
                            "remote": True,
                            "tags": ["python"],
                            "description": "<p>Software Engineering Internship</p>",
                            "url": "https://www.arbeitnow.com/jobs/companies/futuretech/swe-intern-summer-2027",
                        }
                    ]
                },
            )
        )
        await client.post(
            "/api/v1/agent/start",
            headers=headers,
            json={"keywords": ["Software Engineer"], "source_adapters": ["arbeitnow"]},
        )

        mock.get("https://www.arbeitnow.com/jobs/companies/futuretech/swe-intern-summer-2027").mock(
            return_value=Response(
                200,
                text="<html><body><h1>Software Engineer, Intern, Summer 2027</h1><form><input name='email' type='email'/><button type='submit'>Apply</button></form></body></html>",
            )
        )
        mock.post("https://production-sfo.browserless.io/function").mock(
            return_value=Response(
                200,
                json={
                    "finalStatus": "submitted",
                    "steps": [{"step": 1, "action": "submit", "status": "done"}],
                    "screenshotB64": "ZmFrZV9wbmc=",
                },
            )
        )
        mock.post("https://api.brevo.com/v3/smtp/email").mock(
            return_value=Response(201, json={"messageId": "<msg-named-2027@brevo.test>"})
        )

        chat_res = await client.post(
            "/api/v1/agent/chat",
            headers=headers,
            json={
                "message": "Software Engineer, Intern, Summer 2027 82% match arbeitnow apply for this",
                "auto_apply_mode": False,
            },
        )
        assert chat_res.status_code == 200
        body = chat_res.json()
        tools = [a["tool"] for a in body["actions_taken"]]
        assert "playwright_auto_apply" in tools
        assert "submission_receipt_email" in tools
        assert body["cards"][0]["title"] == "Software Engineer, Intern, Summer 2027"
        assert body["cards"][0]["form_status"] == "submitted"


@pytest.mark.asyncio
async def test_profile_and_chat_save_github_linkedin_portfolio_used_in_apply(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    from app.core.config import get_settings

    monkeypatch.setattr("app.engine.matcher._has_configured_llm_key", lambda: False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()

    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "links_saver@gmail.com",
            "password": "StrongPassword123",
            "full_name": "Surinder Kumar",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # 1. Save links via Universal Agent Chat (including scheme-less github.com/...)
    chat_save = await client.post(
        "/api/v1/agent/chat",
        headers=headers,
        json={
            "message": (
                "Save my github github.com/SurinderTech linkedin "
                "https://linkedin.com/in/surindertech portfolio https://surinder.dev"
            ),
            "auto_apply_mode": False,
        },
    )
    assert chat_save.status_code == 200
    assert chat_save.json()["intent"] == "save_profile_links"

    prof = await client.get("/api/v1/profile", headers=headers)
    assert prof.status_code == 200
    pdata = prof.json()
    assert pdata["github_url"] == "https://github.com/SurinderTech"
    assert pdata["linkedin_url"] == "https://linkedin.com/in/surindertech"
    assert pdata["portfolio_url"] == "https://surinder.dev"

    # 2. Verify inspect-url populates email signature AND Playwright form plan with all 3 links
    with respx.mock(assert_all_called=False) as mock:
        mock.get("https://jobs.example.com/fullstack").mock(
            return_value=Response(
                200,
                text=(
                    "<html><body><h1>Full Stack Engineer</h1>"
                    "<form>"
                    "<input name='linkedin_url' type='url'/>"
                    "<input name='github_url' type='url'/>"
                    "<input name='portfolio_website' type='url'/>"
                    "</form></body></html>"
                ),
            )
        )
        insp = await client.post(
            "/api/v1/agent/inspect-url",
            headers=headers,
            json={"url": "https://jobs.example.com/fullstack", "auto_tailor": False},
        )
        assert insp.status_code == 200
        idata = insp.json()
        draft_body = idata["email_draft"]["body"]
        assert "https://github.com/SurinderTech" in draft_body
        assert "https://linkedin.com/in/surindertech" in draft_body
        assert "https://surinder.dev" in draft_body

        fields_by_key = {f["key"]: f["value"] for f in idata["form_plan"]["fields"]}
        assert fields_by_key["linkedin_url"] == "https://linkedin.com/in/surindertech"
        assert fields_by_key["github_url"] == "https://github.com/SurinderTech"
        assert fields_by_key["portfolio_website"] == "https://surinder.dev"


@pytest.mark.asyncio
async def test_uploaded_master_pdf_is_used_instead_of_generated_docx(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    import base64
    import io
    import json
    from pypdf import PdfWriter
    from app.core.config import get_settings

    monkeypatch.setattr("app.engine.matcher._has_configured_llm_key", lambda: False)
    monkeypatch.setenv("BREVO_API_KEY", "xkeysib-test-key")
    monkeypatch.setenv("BREVO_SENDER_EMAIL", "alerts@autonomous-job-agent.ai")
    monkeypatch.setenv("BROWSERLESS_API_KEY", "test_browserless_token_123")
    get_settings.cache_clear()

    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "master_pdf_user@gmail.com",
            "password": "StrongPassword123",
            "full_name": "Surinder Kumar",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    pdf_buf = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.write(pdf_buf)
    pdf_bytes = pdf_buf.getvalue()
    expected_b64 = base64.b64encode(pdf_bytes).decode("ascii")

    up = await client.post(
        "/api/v1/profile/resume",
        headers=headers,
        files={"file": ("Surinder_Kumar_Master.pdf", pdf_bytes, "application/pdf")},
        data={"auto_fill": "true"},
    )
    assert up.status_code == 200
    assert up.json()["resume_filename"] == "Surinder_Kumar_Master.pdf"

    brevo_payloads: list[dict] = []
    browserless_payloads: list[dict] = []

    def _capture_brevo(request):
        brevo_payloads.append(json.loads(request.content.decode("utf-8")))
        return Response(201, json={"messageId": "<master-pdf-msg@brevo.test>"})

    def _capture_browserless(request):
        browserless_payloads.append(json.loads(request.content.decode("utf-8")))
        return Response(
            200,
            json={
                "finalStatus": "submitted",
                "steps": [{"step": 1, "action": "upload_resume", "status": "done"}],
                "screenshotB64": "ZmFrZV9wbmc=",
            },
        )

    with respx.mock(assert_all_called=False) as mock:
        mock.get("https://careers.example.com/role/ai-dev").mock(
            return_value=Response(
                200,
                text=(
                    "<html><body><h1>AI Engineer</h1>"
                    "<p>Contact hr@examplecorp.com</p>"
                    "<form><input name='email' type='email'/><input type='file'/><button type='submit'>Apply</button></form>"
                    "</body></html>"
                ),
            )
        )
        mock.post("https://api.brevo.com/v3/smtp/email").mock(side_effect=_capture_brevo)
        mock.post("https://production-sfo.browserless.io/function").mock(
            side_effect=_capture_browserless
        )

        chat_res = await client.post(
            "/api/v1/agent/chat",
            headers=headers,
            json={
                "message": "Inspect https://careers.example.com/role/ai-dev and email hr@examplecorp.com and submit",
                "auto_apply_mode": False,
            },
        )
        assert chat_res.status_code == 200
        # HR email must carry exact uploaded PDF, not a generated .docx
        assert brevo_payloads[0]["attachment"][0]["name"] == "Surinder_Kumar_Master.pdf"
        assert brevo_payloads[0]["attachment"][0]["content"] == expected_b64
        # Playwright /function must upload exact uploaded PDF
        assert browserless_payloads[0]["context"]["resumeFilename"] == "Surinder_Kumar_Master.pdf"
        assert browserless_payloads[0]["context"]["resumeB64"] == expected_b64
