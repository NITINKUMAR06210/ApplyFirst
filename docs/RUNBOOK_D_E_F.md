# Runbook — Discovery (D), Monitoring (E), Assisted Apply (F)

## Prerequisites

- PostgreSQL migrated through **`006_match_feedback`** (`uv run alembic upgrade head` in `backend/`).
- **Redis** reachable (`REDIS_URL`, default `redis://localhost:6379/0`).
- Root `.env` loaded by backend (see `.env.example` keys).

## Processes

| Process | Command | Purpose |
|--------|---------|---------|
| API | `uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000` | REST + `/metrics` |
| Worker | `uv run arq app.workers.worker.WorkerSettings` | Scheduled RSS pulls, IMAP sync, assisted-apply jobs |

Docker Compose (`profile: full`): services **`postgres`**, **`redis`**, **`backend`**, **`frontend`**, **`worker`**.

Run migrations **once** after Postgres is up (exec into backend container or host):

```bash
cd backend && uv run alembic upgrade head
```

## Feature flags (backend)

- `FEATURE_DISCOVERY_AUTOPULL` — cron RSS ingestion.
- `FEATURE_MONITORING_PROVIDERS` — IMAP polling in worker.
- `FEATURE_ASSISTED_APPLY_EXECUTION` — assisted-apply queue consumer.
- Runtime visibility endpoint: `GET /api/v1/system/flags`.

## Operational checks

- **Discovery:** UI shows feed `next_scheduled_at`; worker logs ingest counts; DB `job_feed_suggestions.relevance_score` populated when profile exists.
- **Email:** `POST /api/v1/email-connections` stores encrypted IMAP password; worker updates `email_connections.last_sync_at` or `last_error`.
- **Assisted apply:** dry-run `POST /jobs/{id}/assisted-apply/dry-run`; confirm enqueues `run_assisted_apply`; verify `apply_audit_logs` and run status `completed`.

## Metrics / limits

- Prometheus: `GET /metrics` (when `EXPOSE_PROMETHEUS_METRICS=true`).
- URL import rate limit: `RATE_LIMIT_PREVIEW_URL_PER_MINUTE` (SlowAPI).
- Discovery threshold: `DISCOVERY_MIN_RELEVANCE_SCORE`.
- Assisted apply policies: `ASSISTED_APPLY_WEEKLY_LIMIT`, `ASSISTED_APPLY_MIN_JOB_SCORE`, `ASSISTED_APPLY_DOMAIN_ALLOWLIST`.
- Request ID: response header `X-Request-ID`.
- Observability settings endpoint: `GET /api/v1/system/observability`.

## Failure triage

| Symptom | Check |
|--------|--------|
| Feeds never refresh | Redis up? Worker running? `FEATURE_DISCOVERY_AUTOPULL`? |
| IMAP errors | `email_connections.last_error`, credentials, firewall to IMAP host |
| Assisted apply blocked on confirm | Check allowlist/weekly cap/min score policy env vars and latest job match score |
| Assisted apply stuck `queued` | Worker running? Redis connectivity; `worker_dead_letters` row |

## Compliance

Respect site **robots.txt** / **ToS** for automated fetches. Assisted apply defaults to **human-in-the-loop**; extend with Playwright only after legal review per target site.
