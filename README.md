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

## Security Notes
- Never expose database credentials or provider API keys to `NEXT_PUBLIC_*` frontend variables.
- External job URLs and crawler domains are validated against SSRF rules before fetching.
- Job descriptions are treated as untrusted input to LLMs.
