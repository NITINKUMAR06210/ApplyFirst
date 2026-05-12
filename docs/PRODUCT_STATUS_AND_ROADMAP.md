# ApplyFirst — Product status & roadmap

This document describes **what we have built so far**, **how the main concepts fit together**, and **what we plan to tackle next**, in enough detail for planning and onboarding.

---

## 1. Original vision (north star)

ApplyFirst aims to become an **intelligent job-search assistant** that can:

- **Discover** relevant opportunities (with quality and compliance in mind).
- **Match** your profile to roles with transparent scoring.
- **Tailor** resumes and cover letters (ATS-aware, truthful to your facts).
- **Track** applications and outcomes in a clear dashboard.
- **Monitor** responses (email/Slack, etc.) in later phases.

The product intentionally favors **high-confidence, selective applications** over mass spam, both for outcomes and for platform ethics (ToS, rate limits).

---

## 2. Where we are today (honest snapshot)

We have completed a **solid Phase 1 / MVP foundation**: authenticated users, structured profile from resume, manual job pipeline, local-first matching with optional LLM add-ons, and basic QA tooling.

We have **not** yet built:

- Automatic job **discovery** from the web at scale.
- Automatic **application submission** to employer portals.
- Full **response monitoring** (inbox parsing, Slack).

Those items remain **future phases** once intake and tailoring workflows are excellent on their own.

---

## 3. Why three pillars exist: Profile, Pipeline, Matching

Many users ask: *“We already parsed the resume—why manually add jobs?”*

They answer **different questions**:


| Concept             | Answers the question                                                 | What it stores                                                                                                  |
| ------------------- | -------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| **Profile**         | “Who am I professionally?”                                           | Your skills, experience, education, projects—derived mainly from your resume + your edits.                      |
| **Pipeline (jobs)** | “Which specific roles am I pursuing, and where am I in the process?” | Per-opportunity records: title, company, JD text, URL, notes, **stage** (discovered → applied → interview → …). |
| **Matching**        | “How well does *my profile* fit *this specific JD*?”                 | A score and explanation **for that pair** (your profile + one job’s description).                               |


Your resume does **not** contain the jobs you want. Openings live on LinkedIn, company sites, referrals, etc. Until we **import** those automatically, **someone** must bring each opportunity into the app (today: manual create / paste JD). Pipeline is that **per-job workspace**; matching is the **bridge** between your static profile and each dynamic posting.

---

## 4. Completed work (detailed)

### 4.1 Infrastructure & project scaffold

- **Monorepo**: `backend/` (FastAPI), `frontend/` (Vite + React + TypeScript).
- **Docker Compose**: PostgreSQL, Redis; optional full-stack profile for contributors.
- **Python tooling**: `uv`, `pyproject.toml`, Alembic migrations.
- **Frontend tooling**: npm, TanStack Query, Zustand, shadcn-style UI components.

### 4.2 Authentication & security (MVP level)

- User **registration** and **login** with JWT.
- Password hashing (bcrypt).
- **Important limitation (documented in README)**: tokens in SPA storage today; production should move toward **httpOnly cookies** where appropriate.

### 4.3 LLM settings (optional)

- Users can configure **provider**, **API key**, optional **base URL**, optional **model**.
- Keys are **encrypted at rest** (Fernet derived from `SECRET_KEY`), with README notes on moving to a secrets manager in production.
- **Resume extraction does not depend on LLM** (see Profile below). LLM is for **optional enrichment** and **generative helpers**.
- UX/backend improvements include **base URL normalization**, clearer errors when LLM calls fail (`llm_note_error` on matching, warnings when keys cannot be decrypted), and a **test connection** endpoint to validate credentials.

### 4.4 Profile & resume (Phase 1 core)

**Goal:** One structured representation of the candidate tied to the account.

**Implemented:**

- **Upload** PDF or DOCX (`POST /api/v1/profile/resume`).
- **Text extraction**: PyMuPDF (PDF), python-docx (DOCX).
- **Structured parsing (local, no LLM required)**: Heuristic parser producing JSON aligned with the profile schema (summary, skills, experience bullets, education, projects).
- **Optional LLM enrichment**: If LLM is configured and succeeds, fields can be enriched/merged; on failure, **local parse remains** and errors are surfaced where relevant.
- **GET/PUT profile** for viewing and editing structured data in the UI.
- **Duplicate upload detection** (same bytes as current file → conflict with guidance).
- **Delete resume** resets profile file + structured state appropriately; **history** snapshots for prior structured versions (limited prune).
- **Extracted text stats** (e.g. character/line counts) so users can trust full-document extraction vs preview truncation.

**Database:** `user_profiles`, `resume_upload_history` (Alembic migration `002`).

### 4.5 Pipeline jobs (manual CRM)

**Goal:** Track each opportunity as its own record with a lifecycle stage.

**Implemented:**

- CRUD-style API for job postings: create, list, update (including **pipeline_status**), delete.
- **Statuses** used in UI: `discovered`, `matched`, `applied`, `interview`, `rejected`, `offer` (extensible in schema).
- Frontend **Pipeline** page: add job manually, view cards, bump status.

**Why it matters:** Even when automation arrives, you still need **per-job state** (applied date, outcome, notes). This table is the backbone for that.

**Database:** `job_postings` (migration `003`).

### 4.6 Matching (hybrid, quality-first)

**Goal:** Transparent **resume ↔ JD** fit without mandatory LLM cost.

**Implemented:**

- **Local scoring always on**: semantic similarity (embedding-first with TF-IDF fallback), keyword overlap (with light synonym handling), experience alignment heuristics, profile completeness factor.
- **Endpoints**: paste JD scoring (`POST /matching/score`), score a **saved** job (`POST /matching/jobs/{id}/score`), **compare multiple** saved jobs (`POST /matching/compare-multiple`), list recent **match records** (`GET /matching/records`).
- **Optional LLM**: Advisory note only; core score stays local. Failures return `**llm_note_error`** so the UI is not silently empty.

**Database:** `job_match_records` stores scores/explanations (and optional LLM note) for history.

### 4.7 Optional AI helpers (generative)

Endpoints (require valid LLM configuration):

- Profile refinement (`/ai/profile-refine`).
- Resume rewrite aligned to a JD (`/ai/resume-rewrite`).
- Cover letter draft (`/ai/cover-letter`).

These are **assistive**; user review is assumed.

### 4.8 Testing & operations

- **QA Test Mode** page in the UI (`/qa-test`): quick sequential checks against the API.
- **Scripts**: database ensure helper, resume upload test, **E2E API smoke** script for regression.
- **README**: setup, migrations, security notes, ToS/scraping caution in jobs stub.

---

## 5. Known gaps & limitations (current MVP)

- **No automated job ingestion**: Jobs must be entered manually (or via future URL/import features).
- **No auto-apply**: No browser automation or ATS submission flows.
- **Limited outbound integrations**: No email/Slack monitoring yet.
- **JWT storage**: SPA-oriented; tighten for production.
- **Scraping/automation**: Any future discovery must be built with **robots.txt**, **ToS**, and **rate limits** as hard requirements.

---

## 6. Recommended roadmap (what’s next, in detail)

Stages below are **ordered by dependency and user value**. Each stage lists purpose, scope, and concrete deliverables.

---

### Stage A — Job intake without full manual retyping (recommended next)

**Purpose:** Reduce friction between “I found a posting” and “it exists in ApplyFirst with a JD,” **without** pretending we auto-apply.

**Scope:**

- **URL paste → draft job**: User pastes a posting URL; backend fetches HTML (timeouts, max bytes), extracts likely **title**, **company** (best-effort), and **main description** into a **draft** pipeline row.
- **Editable preview**: User confirms/edits before saving (never blindly trust extractors).
- **Compliance hooks**: Configurable allowlist/blocklist domains, robots awareness where applicable, clear failures for login-walls and CAPTCHAs.

**Deliverables:**

- New API: e.g. `POST /jobs/from-url` or `POST /jobs/preview-import`.
- Frontend: “Import from URL” on Pipeline page + preview modal.
- Logging/metrics for fetch failures (timeouts, 403, empty extraction).

**Success criteria:** Median case saves **minutes per job** vs copy-paste; user always approves text before commit.

---

### Stage B — Tailoring artifacts per pipeline job

**Purpose:** Close the loop: for **each saved job**, generate **job-specific** materials while staying truthful.

**Scope:**

- UI on job card: “Tailor resume” / “Draft cover letter” using existing AI endpoints or specialized prompts.
- **Diff or section preview** before saving; store **which draft** was used when marking `applied`.
- Optional: keyword gap view from matching → suggested bullet edits (human-approved).

**Deliverables:**

- `job_application_materials` table (or JSONB on job): versions, timestamps, optional “sent with application” flag.
- Frontend flows wired to Pipeline detail.

**Success criteria:** User can produce a **traceable** tailored version per employer without editing the global profile irreversibly.

---

### Stage C — Richer pipeline tracking

**Purpose:** Match how real job hunts work—dates, links, follow-ups.

**Scope:**

- Fields: **applied_at**, **application portal URL**, **follow_up_at**, **contact**, **interview rounds**, **offer details** (high-level).
- Simple reminders (UI-only first; email later).

**Deliverables:**

- Migration extending `job_postings` or normalized related tables.
- Pipeline UI filters/sorts (e.g. by stage, by date).

---

### Stage D — Discovery assistance (careful, phased)

**Purpose:** Bring opportunities **to** the user without abusive scraping.

**Scope (incremental):**

1. **Manual feeds**: User adds RSS/Atom or approved JSON feeds; jobs appear as **suggestions** (not auto-applied).
2. **Saved searches** (where APIs exist legally): scheduled pulls with strict rate limits.
3. **Browser companion** (later): bookmarklet/extension that sends **current page** JD to ApplyFirst (user-triggered only).

**Deliverables:**

- Worker/service skeleton (Redis queue already hinted in infra).
- Policy module: domain rules, user-agent, backoff.

**Success criteria:** Suggestions are **high quality** and **user-approved** before entering the pipeline.

---

### Stage E — Monitoring & outcomes

**Purpose:** Close the feedback loop after apply.

**Scope:**

- Email forwarding address or OAuth read-only inbox parsing **with explicit user consent**.
- Mark threads as “related to job X.”
- Dashboard: response rate, funnel timing.

**Deliverables:**

- Integration design doc + minimal parser MVP.

---

### Stage F — Assisted apply (last, highest risk)

**Purpose:** Reduce repetitive form filling **where permitted**.

**Scope:**

- Strictly opt-in, site-specific strategies; human confirmation before submit.
- Audit log per submission.

**Note:** This stage requires legal/product review per target platform; it is intentionally **late** in the roadmap.

---

## 7. How to read progress percentage-wise (informal)

Approximate completion against the **full north-star vision**:


| Area                       | Rough completion                                    |
| -------------------------- | --------------------------------------------------- |
| Auth & user accounts       | ~90% (MVP done; cookie hardening later)             |
| Profile & resume structure | ~85% (strong baseline; richer parsers optional)     |
| Manual pipeline            | ~70% (core done; richer fields next)                |
| Matching                   | ~75% (local core solid; tuning/evals ongoing)       |
| LLM-assisted tools         | ~50% (endpoints exist; productized UX per job next) |
| Job intake automation      | ~5% (manual only today)                             |
| Discovery                  | ~0–10% (not started as productized feature)         |
| Auto-apply                 | ~0% (explicitly out of scope for current MVP)       |
| Monitoring                 | ~0%                                                 |


These percentages are **planning aids**, not promises—priorities can shift based on user feedback.

---

## 8. Summary

- **Done:** You can **upload a resume**, get a **structured profile**, **save jobs manually**, **score/compare fit**, optionally use **LLM** for notes and drafts, and **track stages** in a pipeline.
- **Why pipeline/matching still matter:** Your profile is **you**; each job is **a distinct opportunity**. Matching connects them; pipeline records **progress**.
- **Next (recommended):** **Stage A — URL/job text intake** with human-approved preview, then **Stage B — per-job tailoring** with saved artifacts.

---

*Last updated: aligned with the repository’s MVP scope as documented in `README.md` and implemented backend/frontend modules.*