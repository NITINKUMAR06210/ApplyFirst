# ApplyFirst

Monorepo for an automated job search assistant: **FastAPI** backend (async SQLAlchemy + **uv**), **Vite + React** dashboard, **PostgreSQL** and **Redis** via Docker Compose.

## Prerequisites

- **Node.js** 20+ (for the frontend)
- **uv** ([install](https://docs.astral.sh/uv/getting-started/installation/))
- **Docker** (optional but recommended for Postgres/Redis)

## Environment

```bash
cp .env.example .env
```

Edit `.env` with your secrets. **Never commit `.env`.** The example values match the default `docker-compose` Postgres user/database.

The backend loads **`ApplyFirst/.env` first**, then optional `backend/.env`, so you can keep a single env file at the repo root even when running commands from `backend/`.

## Infrastructure (Postgres + Redis)

```bash
docker compose up -d postgres redis
```

Wait until Postgres is healthy (`docker compose ps`).

### Full stack in Docker (optional)

Build and run API + web + databases:

```bash
docker compose --profile full up --build
```

The bundled UI is served on **[http://localhost:8080](http://localhost:8080)** (nginx proxies `/api` to the API container). Run Alembic migrations inside the backend container once Postgres is up.

For day-to-day development, running backend and frontend on the host (below) usually gives faster reloads.

## Backend

```bash
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API base path: `http://localhost:8000/api/v1`.

OpenAPI docs: `http://localhost:8000/docs`.

### Profile & resume (Phase 1)

If uploads return **503** / “missing tables”, run **`python -m uv run alembic upgrade head`** in `backend/` (migration **`002_profile`** creates `user_profiles`).

- Requires **`POST /api/v1/profile/resume`** with multipart field **`file`** (PDF or DOCX). Files land under `backend/uploads/` (ignored by git).
- Text is extracted with **PyMuPDF** (PDF) and **python-docx** (DOCX) and then structured using a **local parser only** (no LLM dependency for resume extraction).
- **`GET /api/v1/profile`** / **`PUT /api/v1/profile`** return/update the structured JSON (`summary`, `skills`, `experience`, …).

### Resume-job matching (hybrid)

- Endpoint: **`POST /api/v1/matching/score`** with `{ job_title?, job_description, use_llm }`.
- Local scoring is always computed (no LLM needed): embedding-first semantic similarity (falls back to TF-IDF if embedding model unavailable) + keyword overlap (with synonym map) + experience alignment + profile completeness.
- If `use_llm=true` and LLM settings are valid, response includes an optional `llm_note` (advisory only). Core score remains local and deterministic.
- Response now also includes explainability lists: `strengths`, `risks`, and `improvement_suggestions`.
- Feedback loop: **`POST /api/v1/matching/feedback`** stores whether a score felt right/wrong plus optional notes.

### Jobs + Pipeline

- Save JDs: `POST /api/v1/jobs`, list via `GET /api/v1/jobs`, update status/notes via `PATCH /api/v1/jobs/{id}`.
- Pipeline statuses supported: `discovered`, `matched`, `applied`, `interview`, `rejected`, `offer`.
- Match persisted jobs via `POST /api/v1/matching/jobs/{job_id}/score` and list prior match records via `GET /api/v1/matching/records`.

### Optional high-value LLM tools

- `POST /api/v1/ai/profile-refine` (optional summary refinement)
- `POST /api/v1/ai/resume-rewrite` (optional JD-targeted resume draft)
- `POST /api/v1/ai/cover-letter` (optional cover letter generation)
- `POST /api/v1/ai/tailoring-analyze` (deterministic ATS-style keyword coverage analysis for tailored drafts)

### QA Test Mode

- UI route: `/qa-test`
- Runs sequential smoke checks and shows pass/fail for auth, profile, jobs, and matching.

### Alembic migrations

If Postgres returns **database does not exist**, create it once (uses `DATABASE_URL` from `.env`):

```bash
cd backend
python -m uv run python scripts/ensure_database.py
```

Create a new revision after model changes:

```bash
cd backend
python -m uv run alembic revision --autogenerate -m "describe change"
python -m uv run alembic upgrade head
```

**Note:** The app uses **`postgresql+asyncpg://`** at runtime. Alembic uses a **sync** URL derived automatically in `alembic/env.py` (`+asyncpg` → `+psycopg`) for migrations only.

### Tests

Backend unit tests:

```bash
cd backend
uv run pytest -q
```

CI:

- GitHub Actions workflow at `.github/workflows/ci.yml`
- Runs backend `ruff` + `pytest`, and frontend production build

## Frontend

```bash
cd frontend
npm install
npm run dev
```

App: `http://localhost:5173`. API requests to `/api` are proxied to the backend in dev.

## First user

1. Start Postgres, run migrations, start backend + frontend.
2. Open **Register** (`/register`), create an account.
3. Sign in at `/login`, then open **LLM settings** (`/settings/llm`) to save your provider and API key (stored encrypted server-side; the full key is not returned after save).

Alternatively (example):

```bash
curl -X POST http://localhost:8000/api/v1/auth/register ^
  -H "Content-Type: application/json" ^
  -d "{\"email\":\"you@example.com\",\"password\":\"your-secure-password\"}"
```

## Security notes

- **Auth transition:** The backend now supports httpOnly auth cookies and accepts either `Authorization: Bearer` or cookie token for authenticated APIs. Frontend login/register now uses cookie-session mode by default.
- **Session continuity:** Cookie sessions now include refresh-token rotation (`/auth/refresh`) and automatic client retry on 401 for non-auth API routes.
- **CSRF protection:** Cookie-auth write requests require `X-CSRF-Token` matching the CSRF cookie (double-submit pattern).
- **Production hardening:** Set `AUTH_COOKIE_SECURE=true` and ensure appropriate same-site policy in production.
- **Discovery guardrails:** Feed suggestions can be threshold-gated with `DISCOVERY_MIN_RELEVANCE_SCORE`.
- **Assisted-apply guardrails:** Confirmation flow enforces domain allowlist (optional), weekly execution cap, and minimum latest job-match score.
- **LLM keys:** Encrypted at rest with **Fernet** derived from `SECRET_KEY`. For production, prefer a **secrets manager** (AWS Secrets Manager, HashiCorp Vault, Doppler) for master key handling and rotation—see `backend/app/core/crypto.py`.
- **Automation / scraping:** Any future job ingestion or apply automation must respect **platform Terms of Service**, **robots.txt**, rate limits, and ethical use—see the banner comment in `backend/app/api/v1/endpoints/jobs.py`.

## Project layout

- `backend/` — FastAPI app, Alembic, async Postgres via asyncpg
- `frontend/` — Vite + React + TypeScript, TanStack Query, Zustand, shadcn-style UI under `src/components/ui`
