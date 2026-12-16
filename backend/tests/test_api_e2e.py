import pytest
from httpx import AsyncClient
import respx


@pytest.mark.asyncio
async def test_full_api_workflow(client: AsyncClient, monkeypatch: pytest.MonkeyPatch):
    from app.core.config import get_settings

    monkeypatch.setattr("app.engine.matcher._has_configured_llm_key", lambda: False)
    monkeypatch.setenv("BREVO_API_KEY", "")
    get_settings.cache_clear()
    # Health
    health = await client.get("/api/v1/health")
    assert health.status_code == 200
    health_data = health.json()
    assert health_data["status"] == "ok"
    assert health_data["database"] == "ok"
    assert health_data["database_backend"] == "sqlite"

    # CORS preflight works on local dev ports (e.g. :3001) and rejects untrusted origins
    preflight_ok = await client.options(
        "/api/v1/auth/register",
        headers={
            "Origin": "http://localhost:3001",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert preflight_ok.status_code == 200

    preflight_bad = await client.options(
        "/api/v1/auth/register",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert preflight_bad.status_code == 400

    # Register & login
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "praful@autonomous-job-agent.ai",
            "password": "StrongPassword123",
            "full_name": "Praful Kumar",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Update profile & skills
    prof = await client.put(
        "/api/v1/profile",
        headers=headers,
        json={
            "headline": "Full-Stack Developer & Security Trainee",
            "summary": "Python, FastAPI, React, PostgreSQL",
            "experience_years": 0.5,
            "experience_level": "entry-level",
        },
    )
    assert prof.status_code == 200

    for skill in ["Python", "FastAPI", "PostgreSQL"]:
        res = await client.post(
            "/api/v1/preferences/skills",
            headers=headers,
            json={"name": skill, "proficiency": "advanced"},
        )
        assert res.status_code == 201

    # Update preferences
    pref = await client.put(
        "/api/v1/preferences",
        headers=headers,
        json={
            "target_roles": ["Python Developer", "Backend Intern"],
            "excluded_roles": ["Sales"],
            "preferred_locations": ["Mohali", "Remote"],
            "workplace_types": ["remote", "hybrid"],
            "employment_types": ["internship", "full-time"],
        },
    )
    assert pref.status_code == 200

    # List default sources and attach a Greenhouse monitor
    sources_res = await client.get("/api/v1/sources", headers=headers)
    assert sources_res.status_code == 200
    gh_source = next(s for s in sources_res.json() if s["adapter_type"] == "greenhouse")

    mon_res = await client.post(
        f"/api/v1/sources/{gh_source['id']}/monitors",
        headers=headers,
        json={"company_name": "Example Technologies", "identifier": "example-tech"},
    )
    assert mon_res.status_code == 201

    # Trigger crawl with mocked Greenhouse endpoint
    with respx.mock(assert_all_called=True) as mock:
        mock.get("https://boards-api.greenhouse.io/v1/boards/example-tech/jobs?content=true").respond(
            200,
            json={
                "jobs": [
                    {
                        "id": 9001,
                        "title": "Python Developer Intern",
                        "location": {"name": "Mohali, India"},
                        "content": "<p>Need Python, FastAPI, PostgreSQL skills.</p>",
                        "absolute_url": "https://boards.greenhouse.io/example-tech/jobs/9001",
                    }
                ]
            },
        )
        crawl_res = await client.post(f"/api/v1/sources/{gh_source['id']}/crawl", headers=headers)
        assert crawl_res.status_code == 200
        assert crawl_res.json()["jobs_created"] == 1

    # Verify job appears with match score, save & track status
    jobs_res = await client.get("/api/v1/jobs", headers=headers)
    assert jobs_res.status_code == 200
    jobs = jobs_res.json()
    assert len(jobs) == 1
    job_id = jobs[0]["id"]
    assert jobs[0]["match_score"] >= 75

    save_res = await client.post(f"/api/v1/jobs/{job_id}/save", headers=headers, json={"notes": "Great fit"})
    assert save_res.status_code == 200

    status_res = await client.put(
        f"/api/v1/jobs/{job_id}/status",
        headers=headers,
        json={"status": "applied", "notes": "Applied via Greenhouse"},
    )
    assert status_res.status_code == 200

    # Dashboard overview
    dash_res = await client.get("/api/v1/dashboard", headers=headers)
    assert dash_res.status_code == 200
    kpis = dash_res.json()["kpis"]
    assert kpis["total_jobs"] == 1
    assert kpis["saved_jobs"] == 1
    assert kpis["applied_jobs"] == 1

    # Non-admin blocked from /admin/overview
    admin_res = await client.get("/api/v1/admin/overview", headers=headers)
    assert admin_res.status_code == 403
