# Autonomous_Job_Agent

Personal AI-powered job discovery, structured matching, deduplication, and instant notification system (V1: Discover & Notify).

## Architecture

- **Frontend (`frontend/`)**: Next.js (App Router, TypeScript), Tailwind CSS, TanStack Query, React Hook Form + Zod, Recharts.
- **Backend (`backend/`)**: FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, HTTPX, BeautifulSoup4, feedparser, RapidFuzz, LiteLLM, Celery + Redis.
- **Database (Self-Hosted)**: PostgreSQL 16 (via Docker Compose or your own Postgres instance) with Alembic migrations, or local SQLite (WAL mode) for zero-config local runs — no external BaaS or auto-pausing cloud dependency.
- **Notifications**: Meta WhatsApp Cloud API / Brevo WhatsApp + Brevo Transactional Email.

## Quick Start (Local Development)

### 1. Environment Variables
Copy `.env.example` to `.env` and fill in your credentials (database, Redis, OpenRouter/Groq/Gemini, Brevo, WhatsApp).

- For local dev without Docker, `.env` defaults to SQLite (`sqlite+aiosqlite:///./autonomous_job_agent.db`).
- For Docker Compose or your own PostgreSQL server, use `postgresql+asyncpg://postgres:postgres@localhost:5432/autonomous_job_agent` (Docker Compose sets this automatically for containers).

### 2. Run with Docker Compose (Self-Hosted PostgreSQL + Redis)
```bash
docker compose up --build
```
- Frontend: `http://localhost:3000`
- Backend API & Docs: `http://localhost:8000/docs`
- Optional Web DB UI (Adminer) to browse tables & run SQL:
  ```bash
  docker compose --profile tools up -d
  ```
  Open `http://localhost:8080` (Server: `postgres`, User/Password/DB from `.env`).

### 3. Run Backend Locally (Without Docker)
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Manage or back up your database anytime:
```bash
cd backend
python -m app.db.manage status
python -m app.db.manage backup
```

Run backend tests:
```bash
cd backend
pytest
```

### 4. Run Frontend Locally
```bash
cd frontend
npm install
npm run dev
```

## Free Job Data Sources & API Key Policy

Public job discovery prioritizes **official zero-API-key public ATS endpoints and feeds**:

| Provider | Category | Endpoint Pattern | Auth Required | Notes |
| --- | --- | --- | --- | --- |
| **Greenhouse** | ATS | `https://boards-api.greenhouse.io/v1/boards/{token}/jobs` | None | Public Job Board API |
| **Lever** | ATS | `https://api.lever.co/v0/postings/{slug}?mode=json` | None | Public Postings API |
| **Ashby** | ATS | `https://api.ashbyhq.com/posting-api/job-board/{board}?includeCompensation=true` | None | Includes public compensation when exposed |
| **SmartRecruiters** | ATS | `https://api.smartrecruiters.com/v1/companies/{company}/postings` | None | Links candidate postings to `jobs.smartrecruiters.com` |
| **Workable** | ATS | `https://apply.workable.com/api/v3/accounts/{company}/jobs` | None | Public widget job listing endpoint |
| **Recruitee** | ATS | `https://{company}.recruitee.com/api/offers/` | None | Public published offers API |
| **Personio** | ATS | `https://{company}.jobs.personio.de/xml` | None | Official XML career feed |
| **Remotive** | Aggregator | `https://remotive.com/api/remote-jobs` | None | Global remote tech jobs feed |
| **RemoteOK** | Aggregator | `https://remoteok.com/api` | None | Global remote jobs JSON feed |
| **Arbeitnow** | Aggregator | `https://www.arbeitnow.com/api/job-board-api` | None | Public remote/EU jobs feed |
| **RSS / Atom** | Feed | Any valid public RSS/Atom job feed URL | None | SSRF-validated before fetch |
| Adzuna / Jooble / Firecrawl | Optional | Configured via `.env` | Optional free tier | Skipped cleanly when env keys are unset |

### Example Company Registry Configuration

You can register companies dynamically from the UI (`/sources`) or via the REST API:

```json
[
  { "adapter_type": "greenhouse", "company_name": "Stripe", "identifier": "stripe", "careers_url": "https://stripe.com/jobs" },
  { "adapter_type": "lever", "company_name": "Palantir", "identifier": "palantir", "careers_url": "https://www.palantir.com/careers/" },
  { "adapter_type": "ashby", "company_name": "Linear", "identifier": "linear", "careers_url": "https://linear.app/careers" },
  { "adapter_type": "smartrecruiters", "company_name": "Bosch", "identifier": "BoschGroup" },
  { "adapter_type": "personio", "company_name": "Personio", "identifier": "personio" }
]
```

### Sources & Registry API Endpoints

- `GET /api/v1/sources` — List all job source adapters, API key policy metadata, health status, and company monitors.
- `GET /api/v1/sources/overview` — Aggregate telemetry: connected sources, companies tracked, total/active/expired jobs, platform counts, recent sync runs, and failed sync logs.
- `POST /api/v1/sources/monitors/validate` — Test a public ATS board identifier live before saving.
- `POST /api/v1/sources/{source_id}/monitors` — Add a company to track (`company_name`, `identifier`, optional `careers_url`).
- `PATCH /api/v1/sources/monitors/{monitor_id}` — Edit company details or enable/disable monitoring.
- `DELETE /api/v1/sources/monitors/{monitor_id}` — Remove a tracked company from the registry.
- `POST /api/v1/sources/monitors/{monitor_id}/sync` — Run incremental sync + expired-job detection for one company.
- `POST /api/v1/sources/{source_id}/crawl` & `POST /api/v1/sources/sync-all` — Trigger collection for a platform or all enabled sources.

## Security Notes
- Never expose database credentials or provider API keys to `NEXT_PUBLIC_*` frontend variables.
- External job URLs and crawler domains are validated against SSRF rules before fetching.
- Job descriptions are treated as untrusted input to LLMs.
