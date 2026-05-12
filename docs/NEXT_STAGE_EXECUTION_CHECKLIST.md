# ApplyFirst Next Stage Execution Checklist

This checklist turns the current roadmap into an execution order that is safe for ongoing maintenance.

## Current baseline (verified)

- Frontend production build succeeds (`npm run build`).
- Backend lint now passes (`.venv\Scripts\python -m ruff check app`).
- Stage A/B/C foundation is implemented (jobs, matching, materials, URL preview import).
- Stage D/E/F scaffolding exists (feeds, monitoring events + analytics, assisted-apply queue + audit), with assisted-apply execution still stubbed.

## Stage 1: Stabilize existing features (maintenance first)

1. Add backend test runner support in dev dependencies (`pytest`, `pytest-asyncio`, `httpx` for API tests).
2. Add CI commands:
  - Backend: `ruff check app` + tests.
  - Frontend: `npm run build`.
3. Add smoke tests for:
  - `/jobs/preview-from-url` (valid page, blocked page, timeout path).
  - `/job-feeds` source creation + pull.
  - `/monitoring/events` create/list/analytics.
  - `/jobs/{id}/assisted-apply/*` dry-run/confirm/list.

## Stage 2: Complete Stage D discovery quality

1. Add stronger extraction fallback for JS-heavy job pages.
2. Add domain policy controls in admin/user settings (allow/deny list visibility in UI).
3. Add suggestion dedupe and relevance tuning metrics (accepted/dismissed conversion).

## Stage 3: Complete Stage E monitoring usability

1. Add frontend pages for:
  - Email connections management.
  - Monitoring event timeline.
  - Outcome analytics dashboard.
2. Improve message-to-job linking workflow (manual correction endpoint/UI).
3. Add alerts for stale sync or repeated provider failures.

## Stage 4: Move Stage F from stub to controlled automation

1. Replace `summarize_execution_stub` path with pluggable real executor interface.
2. Implement first site adapter as opt-in pilot with:
  - Explicit domain policy check.
  - Human confirmation gates before submit.
  - Full audit log of each action.
3. Keep default mode as human-in-the-loop until legal and reliability criteria are met.

## Definition of done for "next stage ready"

- CI green on every push.
- At least one automated test per public endpoint family.
- No silent failures: all async/background jobs report errors and are observable.
- Runbook updated with real commands used by contributors.

