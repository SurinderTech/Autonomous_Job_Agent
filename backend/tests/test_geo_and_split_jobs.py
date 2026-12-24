import pytest
import respx
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.engine.geo import (
    classify_workplace,
    estimate_distance_km,
    get_nearby_search_cities,
    infer_country_code,
    matches_location_within_radius,
    reverse_geocode_coords,
)
from app.models.entities import Job
from app.sources.adzuna import AdzunaSource
from app.sources.serpapi_jobs import GoogleJobsSerpApiSource


def test_geo_distance_country_and_workplace_classification():
    assert classify_workplace("remote", "Bengaluru, India", "AI Engineer") == "remote"
    assert classify_workplace(None, "Mohali, Punjab", "AI Developer") == "onsite"
    assert classify_workplace(None, "Chandigarh (Hybrid)", "Python Developer") == "hybrid"

    assert infer_country_code("Mohali, Punjab") == "in"
    assert infer_country_code("London, UK") == "gb"
    assert infer_country_code("San Francisco, CA") == "us"

    nearby_hubs = get_nearby_search_cities("Mohali, Punjab", radius_km=30)
    assert "Mohali, Punjab" in nearby_hubs
    assert "Chandigarh" in nearby_hubs

    dist_chd = estimate_distance_km("Mohali, Punjab", "Chandigarh, India")
    assert dist_chd is not None and dist_chd < 15.0

    dist_blr = estimate_distance_km("Mohali, Punjab", "Bengaluru, Karnataka")
    assert dist_blr is not None and dist_blr > 1500.0

    ok_chd, _ = matches_location_within_radius("Mohali, Punjab", "Chandigarh", "onsite", 30)
    assert ok_chd is True

    ok_blr, _ = matches_location_within_radius(
        "Mohali, Punjab", "Bengaluru, Karnataka", "onsite", 30
    )
    assert ok_blr is False

    snapped, _, _ = reverse_geocode_coords(30.7046, 76.7179)
    assert "Mohali" in snapped or "Chandigarh" in snapped


@pytest.mark.asyncio
async def test_google_jobs_and_adzuna_local_onsite_adapters(monkeypatch: pytest.MonkeyPatch):
    from app.core.config import get_settings

    monkeypatch.setenv("SERPAPI_API_KEY", "test-serp-key")
    monkeypatch.setenv("ADZUNA_APP_ID", "test-adzuna-id")
    monkeypatch.setenv("ADZUNA_APP_KEY", "test-adzuna-key")
    get_settings.cache_clear()

    try:
        serp_src = GoogleJobsSerpApiSource()
        adz_src = AdzunaSource()

        with respx.mock(assert_all_called=True) as mock:
            mock.get("https://serpapi.com/search.json").respond(
                200,
                json={
                    "jobs_results": [
                        {
                            "job_id": "gjob-mohali-1",
                            "title": "AI Engineer",
                            "company_name": "Tricity AI Labs",
                            "location": "Mohali, Punjab",
                            "description": "Build Python FastAPI LLM agents.",
                            "extensions": ["Full-time", "Onsite"],
                            "detected_extensions": {"schedule_type": "Full-time"},
                            "apply_options": [
                                {"title": "Apply on LinkedIn", "link": "https://www.linkedin.com/jobs/view/12345"}
                            ],
                        }
                    ]
                },
            )
            mock.get("https://api.adzuna.com/v1/api/jobs/in/search/1").respond(
                200,
                json={
                    "results": [
                        {
                            "id": "adz-chd-1",
                            "title": "Full Stack Developer",
                            "company": {"display_name": "Chandigarh Web Studio"},
                            "location": {"display_name": "Chandigarh"},
                            "description": "Next.js, React and Python FastAPI systems.",
                            "redirect_url": "https://www.adzuna.in/land/ad/123",
                        }
                    ]
                },
            )

            serp_jobs = await serp_src.fetch_jobs("AI Engineer", location="Mohali, Punjab")
            assert len(serp_jobs) == 1
            assert serp_jobs[0].location == "Mohali, Punjab"
            assert serp_jobs[0].workplace_type == "onsite"
            assert "https://www.linkedin.com/jobs/view/12345" == serp_jobs[0].apply_url

            adz_jobs = await adz_src.fetch_jobs("Full Stack Developer|Mohali, Punjab")
            assert len(adz_jobs) == 1
            assert adz_jobs[0].location == "Chandigarh"
            assert adz_jobs[0].source == "adzuna"
    finally:
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_preferences_split_jobs_and_intelligent_filtering(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
):
    from app.core.config import get_settings

    monkeypatch.setattr("app.engine.matcher._has_configured_llm_key", lambda: False)
    monkeypatch.setenv("BREVO_API_KEY", "")
    get_settings.cache_clear()

    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "split_user@autoapplyagent.tech",
            "password": "StrongPassword123",
            "full_name": "Surinder Kumar",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Add candidate skills for deterministic & intelligent scoring
    for skill in ["Python", "FastAPI", "Next.js", "PostgreSQL", "AI"]:
        r = await client.post(
            "/api/v1/preferences/skills",
            headers=headers,
            json={"name": skill, "proficiency": "advanced"},
        )
        assert r.status_code == 201

    # Save smart filters (target roles + Mohali 30km radius + auto-apply threshold)
    pref_res = await client.put(
        "/api/v1/preferences",
        headers=headers,
        json={
            "target_roles": ["AI Engineer", "Full Stack Developer", "Python Developer"],
            "excluded_roles": ["Recruiter"],
            "preferred_locations": ["Mohali, Punjab"],
            "workplace_types": ["remote", "hybrid", "onsite"],
            "employment_types": ["full-time", "internship"],
            "max_experience_years": 2,
            "max_distance_km": 30,
            "auto_apply_min_score": 60,
            "auto_apply_enabled": True,
            "has_salary_only": False,
        },
    )
    assert pref_res.status_code == 200

    # Seed matching Remote + Mohali/Chandigarh Nearby + Distant Bengaluru + Irrelevant domain/senior noise
    db_session.add_all(
        [
            Job(
                canonical_hash="ch-remote-ai",
                title="AI Engineer - Remote",
                company="OpenAI Partner",
                location="Remote",
                workplace_type="remote",
                employment_type="full-time",
                required_skills=["Python", "FastAPI", "AI"],
                salary_min=120000,
                salary_max=180000,
                currency="USD",
                description="Build Python FastAPI AI agentic workflows.",
                primary_source="remotive",
                apply_url="https://example.com/jobs/remote-ai",
                normalized_apply_url="https://example.com/jobs/remote-ai",
            ),
            Job(
                canonical_hash="ch-mohali-ai",
                title="AI Developer",
                company="ThinkNEXT Technologies",
                location="Mohali, Punjab",
                workplace_type="onsite",
                employment_type="full-time",
                required_skills=["Python", "AI", "FastAPI"],
                salary_min=800000,
                salary_max=1200000,
                currency="INR",
                description="Python and FastAPI AI systems in Mohali.",
                primary_source="google_jobs",
                apply_url="https://example.com/jobs/mohali-ai",
                normalized_apply_url="https://example.com/jobs/mohali-ai",
            ),
            Job(
                canonical_hash="ch-chd-py",
                title="Python Developer",
                company="Chandigarh Tech Labs",
                location="Chandigarh",
                workplace_type="onsite",
                employment_type="full-time",
                required_skills=["Python", "PostgreSQL"],
                salary_min=600000,
                salary_max=1000000,
                currency="INR",
                description="FastAPI and PostgreSQL services in Chandigarh.",
                primary_source="adzuna",
                apply_url="https://example.com/jobs/chd-py",
                normalized_apply_url="https://example.com/jobs/chd-py",
            ),
            Job(
                canonical_hash="ch-blr-far",
                title="Backend Engineer",
                company="Faraway Corp",
                location="Bengaluru, Karnataka",
                workplace_type="onsite",
                employment_type="full-time",
                required_skills=["Python"],
                description="Onsite Bengaluru role.",
                primary_source="google_jobs",
                apply_url="https://example.com/jobs/blr-far",
                normalized_apply_url="https://example.com/jobs/blr-far",
            ),
            Job(
                canonical_hash="ch-excluded-staff",
                title="Staff AI Architect",
                company="Enterprise Co",
                location="Remote",
                workplace_type="remote",
                employment_type="full-time",
                required_skills=["Python"],
                description="Staff role requiring 10+ years.",
                primary_source="remotive",
                apply_url="https://example.com/jobs/staff-excluded",
                normalized_apply_url="https://example.com/jobs/staff-excluded",
            ),
            Job(
                canonical_hash="ch-irrelevant-nurse",
                title="Registered Nurse - Remote Telehealth",
                company="HealthCo",
                location="Remote",
                workplace_type="remote",
                employment_type="full-time",
                required_skills=[],
                description="Clinical nursing position.",
                primary_source="arbeitnow",
                apply_url="https://example.com/jobs/nurse-noise",
                normalized_apply_url="https://example.com/jobs/nurse-noise",
            ),
            Job(
                canonical_hash="ch-irrelevant-php",
                title="WordPress PHP Developer",
                company="Local Agency",
                location="Mohali, Punjab",
                workplace_type="onsite",
                employment_type="full-time",
                required_skills=["PHP", "WordPress"],
                description="Build WordPress themes in Mohali.",
                primary_source="google_jobs",
                apply_url="https://example.com/jobs/mohali-php",
                normalized_apply_url="https://example.com/jobs/mohali-php",
            ),
        ]
    )
    await db_session.commit()

    # Recompute match scores
    recompute = await client.post("/api/v1/matches/recompute", headers=headers)
    assert recompute.status_code == 200
    assert recompute.json()["evaluated"] == 7

    # Query split endpoint anchored at Mohali, Punjab within 30 km with intelligent_only=true
    split_res = await client.get(
        "/api/v1/jobs/split?location=Mohali,%20Punjab&radius_km=30&intelligent_only=true",
        headers=headers,
    )
    assert split_res.status_code == 200
    data = split_res.json()

    assert data["city_anchor"] == "Mohali, Punjab"
    assert data["radius_km"] == 30
    assert data["filtered_irrelevant_count"] >= 3

    remote_titles = [j["title"] for j in data["remote_jobs"]]
    nearby_titles = [j["title"] for j in data["nearby_jobs"]]

    assert "AI Engineer - Remote" in remote_titles
    assert "Staff AI Architect" not in remote_titles
    assert "Registered Nurse - Remote Telehealth" not in remote_titles

    assert "AI Developer" in nearby_titles
    assert "Python Developer" in nearby_titles
    assert "WordPress PHP Developer" not in nearby_titles  # wrong stack filtered out even in Mohali
    assert "Backend Engineer" not in nearby_titles  # Bengaluru > 30km from Mohali
    assert len(data["map_points"]) >= 2

    # Detect location from Mohali GPS
    detect_res = await client.post(
        "/api/v1/preferences/detect-location",
        headers=headers,
        json={"lat": 30.7046, "lon": 76.7179},
    )
    assert detect_res.status_code == 200
    assert "Mohali" in detect_res.json()["location"]

    # Dashboard returns saved preferences block
    dash = await client.get("/api/v1/dashboard", headers=headers)
    assert dash.status_code == 200
    dash_json = dash.json()
    assert dash_json["preferences"]["preferred_locations"] == ["Mohali, Punjab"]
    assert dash_json["preferences"]["max_distance_km"] == 30
