import httpx
import pytest
import respx

from app.engine.url_security import UnsafeURLError, normalize_url, validate_external_url
from app.sources.arbeitnow import ArbeitnowSource
from app.sources.ashby import AshbySource
from app.sources.firecrawl import FirecrawlSource
from app.sources.greenhouse import GreenhouseSource
from app.sources.lever import LeverSource
from app.sources.rss import RSSSource
from app.sources.smartrecruiters import SmartRecruitersSource
from app.sources.workable import WorkableSource


def test_ssrf_url_validation_and_normalization():
    with pytest.raises(UnsafeURLError):
        validate_external_url("http://127.0.0.1:8000/secret")
    with pytest.raises(UnsafeURLError):
        validate_external_url("http://169.254.169.254/latest/meta-data/")
    with pytest.raises(UnsafeURLError):
        validate_external_url("file:///etc/passwd")
    with pytest.raises(UnsafeURLError):
        validate_external_url("https://evil.example.com/jobs", allowed_domains={"boards-api.greenhouse.io"})

    cleaned = normalize_url("https://Example.com/jobs/123/?utm_source=linkedin&ref=abc&id=9")
    assert cleaned == "https://example.com/jobs/123?id=9"


@pytest.mark.asyncio
async def test_greenhouse_lever_ashby_adapters():
    async with respx.mock(assert_all_called=True) as mock:
        mock.get("https://boards-api.greenhouse.io/v1/boards/acme/jobs?content=true").respond(
            200,
            json={
                "jobs": [
                    {
                        "id": 101,
                        "title": "Python Developer Intern",
                        "location": {"name": "Mohali, India"},
                        "content": "<p>Build FastAPI and PostgreSQL services.</p><script>alert(1)</script>",
                        "absolute_url": "https://boards.greenhouse.io/acme/jobs/101",
                        "updated_at": "2026-12-12T10:00:00Z",
                    }
                ]
            },
        )
        mock.get("https://api.lever.co/v0/postings/acme?mode=json").respond(
            200,
            json=[
                {
                    "id": "lev-202",
                    "text": "Backend Engineer (Python)",
                    "categories": {"location": "Remote, India", "commitment": "Full-time"},
                    "description": "FastAPI, Redis, Docker",
                    "hostedUrl": "https://jobs.lever.co/acme/lev-202",
                    "workplaceType": "remote",
                }
            ],
        )
        mock.get("https://api.ashbyhq.com/posting-api/job-board/acme").respond(
            200,
            json={
                "jobs": [
                    {
                        "id": "ash-303",
                        "title": "AI Agent Engineer",
                        "location": "Bengaluru",
                        "isRemote": False,
                        "employmentType": "FullTime",
                        "descriptionHtml": "<p>Python and LLM orchestration</p>",
                        "jobUrl": "https://jobs.ashbyhq.com/acme/ash-303",
                    }
                ]
            },
        )

        async with httpx.AsyncClient() as http_client:
            gh = await GreenhouseSource(client=http_client).fetch_jobs("acme", company_name="Acme")
            lv = await LeverSource(client=http_client).fetch_jobs("acme", company_name="Acme")
            ab = await AshbySource(client=http_client).fetch_jobs("acme", company_name="Acme")

        assert len(gh) == 1
        assert gh[0].title == "Python Developer Intern"
        assert "alert(1)" not in gh[0].description
        assert "Python" in gh[0].required_skills
        assert "FastAPI" in gh[0].required_skills
        assert gh[0].employment_type == "internship"

        assert len(lv) == 1
        assert lv[0].workplace_type == "remote"

        assert len(ab) == 1
        assert ab[0].external_id == "ash-303"


@pytest.mark.asyncio
async def test_smartrecruiters_workable_arbeitnow_rss_adapters():
    rss_xml = """<?xml version="1.0" encoding="UTF-8" ?>
    <rss version="2.0"><channel><title>Jobs</title>
    <item>
      <title>Security Analyst Trainee</title>
      <link>https://example.org/careers/sec-1</link>
      <description>Python scripting and Linux security</description>
    </item>
    </channel></rss>"""

    async with respx.mock(assert_all_called=True) as mock:
        mock.get("https://api.smartrecruiters.com/v1/companies/sr-co/postings?limit=50").respond(
            200,
            json={
                "content": [
                    {
                        "id": "sr-1",
                        "name": "Full Stack Engineer",
                        "company": {"name": "SR Co"},
                        "location": {"city": "Pune", "country": "IN", "remote": False},
                        "ref": "https://jobs.smartrecruiters.com/SRCo/sr-1",
                    }
                ]
            },
        )
        mock.post("https://apply.workable.com/api/v3/accounts/wk-co/jobs").respond(
            200,
            json={
                "results": [
                    {
                        "shortcode": "WK123",
                        "title": "React Frontend Developer",
                        "location": {"city": "Remote", "country": "India"},
                        "remote": True,
                        "type": "full-time",
                    }
                ]
            },
        )
        mock.get("https://www.arbeitnow.com/api/job-board-api").respond(
            200,
            json={
                "data": [
                    {
                        "slug": "python-fastapi-dev",
                        "title": "Python FastAPI Developer",
                        "company_name": "BerlinTech",
                        "location": "Remote",
                        "remote": True,
                        "tags": ["Python", "FastAPI"],
                        "description": "Async Python services",
                        "url": "https://www.arbeitnow.com/jobs/python-fastapi-dev",
                    }
                ]
            },
        )
        mock.get("https://example.org/jobs.rss").respond(200, text=rss_xml)

        async with httpx.AsyncClient() as http_client:
            sr = await SmartRecruitersSource(client=http_client).fetch_jobs("sr-co")
            wk = await WorkableSource(client=http_client).fetch_jobs("wk-co")
            ab = await ArbeitnowSource(client=http_client).fetch_jobs("python")
            rs = await RSSSource(client=http_client).fetch_jobs("https://example.org/jobs.rss", company_name="Example")

        assert sr[0].company == "SR Co"
        assert wk[0].workplace_type == "remote"
        assert ab[0].external_id == "python-fastapi-dev"
        assert rs[0].title == "Security Analyst Trainee"


@pytest.mark.asyncio
async def test_firecrawl_scrape_fallback_and_search(monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setenv("FIRECRAWL_API_KEY", "fc-test-key")
    get_settings.cache_clear()
    try:
        async with respx.mock(assert_all_called=True) as mock:
            mock.post("https://api.firecrawl.dev/v2/scrape").mock(
                side_effect=[
                    httpx.Response(
                        200,
                        json={
                            "success": True,
                            "data": {
                                "json": {
                                    "jobs": [
                                        {
                                            "title": "Backend Python Intern",
                                            "company": "Acme Corp",
                                            "location": "Remote, India",
                                            "apply_url": "/careers/backend-intern",
                                            "description": "FastAPI, PostgreSQL, Docker",
                                        }
                                    ]
                                },
                                "markdown": "",
                            },
                        },
                    ),
                    httpx.Response(
                        200,
                        json={
                            "success": True,
                            "data": {
                                "json": {"jobs": []},
                                "markdown": "## Open Roles\n- [AI Engineer Intern](https://acme.example.com/jobs/ai-intern)\n- [About Us](https://acme.example.com/about)",
                            },
                        },
                    ),
                ]
            )
            mock.post("https://api.firecrawl.dev/v2/search").respond(
                200,
                json={
                    "success": True,
                    "data": {
                        "web": [
                            {
                                "title": "Junior FastAPI Developer",
                                "url": "https://jobs.example.org/fastapi-dev",
                                "description": "Build Python APIs with PostgreSQL and Redis",
                            }
                        ]
                    },
                },
            )

            async with httpx.AsyncClient() as http_client:
                adapter = FirecrawlSource(client=http_client)
                scraped = await adapter.fetch_jobs("https://acme.example.com/careers", company_name="Acme Corp")
                fallback = await adapter.fetch_jobs("https://acme.example.com/jobs", company_name="Acme Corp")
                searched = await adapter.fetch_jobs("Junior FastAPI Developer")
                with pytest.raises(UnsafeURLError):
                    await adapter.fetch_jobs("http://127.0.0.1:8000/careers")

        assert len(scraped) == 1
        assert scraped[0].apply_url == "https://acme.example.com/careers/backend-intern"
        assert "FastAPI" in scraped[0].required_skills
        assert scraped[0].workplace_type == "remote"

        assert len(fallback) == 1
        assert fallback[0].title == "AI Engineer Intern"
        assert fallback[0].apply_url == "https://acme.example.com/jobs/ai-intern"

        assert len(searched) == 1
        assert searched[0].source == "firecrawl"
        assert "PostgreSQL" in searched[0].required_skills
    finally:
        get_settings.cache_clear()


def test_google_jobs_prioritizes_direct_ats_over_simplyhired():
    from app.sources.serpapi_jobs import GoogleJobsSerpApiSource

    src = GoogleJobsSerpApiSource()
    norm = src.normalize(
        {
            "job_id": "gjob-1",
            "title": "Full Stack Developer",
            "company_name": "Synlumex AI",
            "location": "Mohali, Punjab, India",
            "description": "Python, FastAPI, Next.js",
            "apply_options": [
                {"title": "Apply on SimplyHired", "link": "https://www.simplyhired.co.in/job/xyz"},
                {"title": "Apply on Lever", "link": "https://jobs.lever.co/synlumex/123"},
            ],
        }
    )
    assert norm.apply_url == "https://jobs.lever.co/synlumex/123"

