import pytest
import respx
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.engine.geo import (
    LOCATION_CATALOG,
    classify_workplace,
    estimate_distance_km,
    get_nearby_search_cities,
    infer_country_code,
    infer_location_country_and_state,
    matches_location_within_radius,
    matches_onsite_location,
    reverse_geocode_coords,
)
from app.models.entities import Job
from app.sources.adzuna import AdzunaSource
from app.sources.serpapi_jobs import GoogleJobsSerpApiSource


def test_geo_distance_country_isolation_and_indian_states():
    assert classify_workplace("remote", "Bengaluru, India", "AI Engineer") == "remote"
    assert classify_workplace(None, "Mohali, Punjab", "AI Developer") == "onsite"
    assert classify_workplace(None, "Chandigarh (Hybrid)", "Python Developer") == "hybrid"

    assert len(LOCATION_CATALOG["IN"]["states"]) >= 34  # All 28 states + UTs
    assert "Punjab" in LOCATION_CATALOG["IN"]["states"]
    assert "Karnataka" in LOCATION_CATALOG["IN"]["states"]
    assert "Maharashtra" in LOCATION_CATALOG["IN"]["states"]
    assert "Ladakh" in LOCATION_CATALOG["IN"]["states"]

    assert infer_country_code("Mohali, Punjab") == "in"
    assert infer_country_code("London, UK") == "gb"
    assert infer_country_code("San Francisco, CA") == "us"
    assert infer_location_country_and_state("Berlin") == ("DE", "Berlin")
    assert infer_location_country_and_state("Austin, TX")[0] == "US"

    # Strict Country Isolation: Berlin MUST NEVER match India even in Whole Country (radius_km=0)
    ok_berlin_in, _ = matches_onsite_location(
        anchor_country="IN",
        anchor_state="Punjab",
        anchor_city="Mohali, Punjab",
        job_location="Berlin",
        workplace="hybrid",
        radius_km=0,
    )
    assert ok_berlin_in is False

    # Austin TX matches USA country/state/radius, rejected for India
    ok_austin_us, _ = matches_onsite_location(
        anchor_country="US",
        anchor_state="Texas",
        anchor_city="Austin, Texas",
        job_location="Austin, TX",
        workplace="onsite",
        radius_km=100,
    )
    assert ok_austin_us is True

    ok_austin_in, _ = matches_onsite_location(
        anchor_country="IN",
        anchor_state="Punjab",
        anchor_city="Mohali",
        job_location="Austin, TX",
        workplace="onsite",
        radius_km=0,
    )
    assert ok_austin_in is False

    nearby_hubs = get_nearby_search_cities("Mohali, Punjab", radius_km=100)
    assert "Mohali, Punjab" in nearby_hubs
    assert "Chandigarh" in nearby_hubs

    dist_chd = estimate_distance_km("Mohali, Punjab", "Chandigarh, India")
    assert dist_chd is not None and dist_chd < 15.0

    ok_chd, _ = matches_location_within_radius("Mohali, Punjab", "Chandigarh", "onsite", 100)
    assert ok_chd is True

    ok_blr, _ = matches_location_within_radius(
        "Mohali, Punjab", "Bengaluru, Karnataka", "onsite", 100
    )
    assert ok_blr is False

    snapped, cc, st, _, _ = reverse_geocode_coords(30.7046, 76.7179)
    assert "Mohali" in snapped or "Chandigarh" in snapped
    assert cc == "IN"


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
async def test_preferences_split_jobs_country_isolation_and_user_driven_filters(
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

    # Check catalog exposes Indian states
    cat_res = await client.get("/api/v1/preferences/locations-catalog", headers=headers)
    assert cat_res.status_code == 200
    assert "Punjab" in cat_res.json()["countries"]["IN"]["states"]

    for skill in ["Python", "FastAPI", "Next.js", "PostgreSQL", "AI"]:
        r = await client.post(
            "/api/v1/preferences/skills",
            headers=headers,
            json={"name": skill, "proficiency": "advanced"},
        )
        assert r.status_code == 201

    pref_res = await client.put(
        "/api/v1/preferences",
        headers=headers,
        json={
            "target_roles": ["AI Engineer", "Full Stack Developer", "Python Developer"],
            "excluded_roles": ["Recruiter"],
            "preferred_locations": ["Mohali, Punjab"],
            "preferred_country": "IN",
            "preferred_state": "Punjab",
            "workplace_types": ["remote", "hybrid", "onsite"],
            "employment_types": ["full-time", "internship"],
            "max_experience_years": 2,
            "max_distance_km": 100,
            "auto_apply_min_score": 65,
            "auto_apply_enabled": True,
            "has_salary_only": False,
        },
    )
    assert pref_res.status_code == 200
    assert pref_res.json()["max_distance_km"] == 100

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
                canonical_hash="ch-berlin-foreign",
                title="AI Engineer",
                company="Berlin GmbH",
                location="Berlin",
                workplace_type="hybrid",
                employment_type="full-time",
                required_skills=["Python", "AI"],
                description="Hybrid AI Engineer in Berlin Germany.",
                primary_source="arbeitnow",
                apply_url="https://example.com/jobs/berlin-ai",
                normalized_apply_url="https://example.com/jobs/berlin-ai",
            ),
            Job(
                canonical_hash="ch-austin-usa",
                title="Full Stack Developer",
                company="Texas Cloud Co",
                location="Austin, TX",
                workplace_type="onsite",
                employment_type="full-time",
                required_skills=["Next.js", "Python"],
                description="Onsite Full Stack Developer in Austin, TX.",
                primary_source="google_jobs",
                apply_url="https://example.com/jobs/austin-fs",
                normalized_apply_url="https://example.com/jobs/austin-fs",
            ),
            Job(
                canonical_hash="ch-kernel-noise",
                title="Software Engineer - Kernel development",
                company="LowLevel Co",
                location="Remote",
                workplace_type="remote",
                employment_type="full-time",
                required_skills=["C", "Linux"],
                description="Kernel driver work.",
                primary_source="arbeitnow",
                apply_url="https://example.com/jobs/kernel",
                normalized_apply_url="https://example.com/jobs/kernel",
            ),
            Job(
                canonical_hash="ch-commercial-noise",
                title="Commercial Analyst - Unit Economics",
                company="Pricing Co",
                location="Remote",
                workplace_type="remote",
                employment_type="full-time",
                required_skills=["Excel"],
                description="Unit economics pricing analyst.",
                primary_source="arbeitnow",
                apply_url="https://example.com/jobs/commercial",
                normalized_apply_url="https://example.com/jobs/commercial",
            ),
            Job(
                canonical_hash="ch-marketing-india",
                title="Digital Marketing Manager",
                company="Growth Studio India",
                location="Mohali, Punjab",
                workplace_type="onsite",
                employment_type="full-time",
                required_skills=["SEO", "Google Ads"],
                description="Lead digital marketing campaigns in Mohali.",
                primary_source="google_jobs",
                apply_url="https://example.com/jobs/mohali-mkt",
                normalized_apply_url="https://example.com/jobs/mohali-mkt",
            ),
        ]
    )
    await db_session.commit()

    await client.post("/api/v1/matches/recompute", headers=headers)

    # 1. India + Punjab + Mohali (even with radius_km=0 Whole Country -> Berlin & Austin MUST NOT appear!)
    split_in = await client.get(
        "/api/v1/jobs/split?country=IN&state=Punjab&location=Mohali,%20Punjab&radius_km=0&min_score=65",
        headers=headers,
    )
    assert split_in.status_code == 200
    data_in = split_in.json()
    remote_titles = [j["title"] for j in data_in["remote_jobs"]]
    nearby_titles = [j["title"] for j in data_in["nearby_jobs"]]
    nearby_locs = [j["location"] for j in data_in["nearby_jobs"]]

    assert "AI Engineer - Remote" in remote_titles
    assert "Software Engineer - Kernel development" not in remote_titles
    assert "Commercial Analyst - Unit Economics" not in remote_titles

    assert "AI Developer" in nearby_titles
    assert "Python Developer" in nearby_titles
    assert "Digital Marketing Manager" not in nearby_titles  # user wants AI/Full Stack, not Marketing
    assert "Berlin" not in nearby_locs
    assert "Austin, TX" not in nearby_locs

    # 2. Switch user to USA / Texas / Austin -> ONLY Austin US onsite job appears, zero India/Berlin!
    split_us = await client.get(
        "/api/v1/jobs/split?country=US&state=Texas&location=Austin,%20Texas&radius_km=100&min_score=0",
        headers=headers,
    )
    assert split_us.status_code == 200
    us_nearby_locs = [j["location"] for j in split_us.json()["nearby_jobs"]]
    assert "Austin, TX" in us_nearby_locs
    assert "Mohali, Punjab" not in us_nearby_locs
    assert "Berlin" not in us_nearby_locs

    # 3. Dynamic User-Filter Driven check: if a user selects Digital Marketing in filters, Marketing job matches!
    split_mkt = await client.get(
        "/api/v1/jobs/split?country=IN&state=Punjab&location=Mohali,%20Punjab&radius_km=100&role=Digital%20Marketing&min_score=0",
        headers=headers,
    )
    assert split_mkt.status_code == 200
    mkt_titles = [j["title"] for j in split_mkt.json()["nearby_jobs"]]
    assert "Digital Marketing Manager" in mkt_titles

    # 4. Agent Start supports explicit workplace_mode='onsite' with desired city/state/country (no remote spam)
    start_onsite = await client.post(
        "/api/v1/agent/start",
        headers=headers,
        json={
            "keywords": ["AI Engineer", "Python Developer"],
            "location": "Mohali, Punjab",
            "workplace_mode": "onsite",
            "country": "IN",
            "state": "Punjab",
            "radius_km": 100,
            "source_adapters": ["greenhouse"],
        },
    )
    assert start_onsite.status_code == 200
    start_json = start_onsite.json()
    assert "Onsite/Hybrid" in start_json["summary"]
    for tm in start_json["top_matches"]:
        assert tm["location"] != "Remote"
        assert tm["location"] != "Berlin"

    updated_prefs = await client.get("/api/v1/preferences", headers=headers)
    assert updated_prefs.status_code == 200
    assert updated_prefs.json()["workplace_types"] == ["onsite", "hybrid"]
    assert updated_prefs.json()["preferred_country"] == "IN"
