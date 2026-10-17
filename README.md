# Adaptive Study OS

Adaptive Study OS is a personalized exam-preparation platform. It builds a day-wise study plan from a student's syllabus, exam dates, available hours and *demonstrated* knowledge, and adapts the plan as new evidence comes in.

- **Spec:** [SPEC.md](SPEC.md)
- **Build checklist / progress:** [CHECKLIST.md](CHECKLIST.md)

## Architecture

```
Browser ──► Next.js (frontend, :3000) ──/api/*──► FastAPI (backend, :8000) ──► PostgreSQL
                                                     │
                                                     └─► Provider interfaces (LLM, video search,
                                                         questions) → mock/seeded by default
```

| Layer | Tech | Notes |
| --- | --- | --- |
| Frontend | Next.js 16 (App Router), TypeScript, Tailwind v4, shadcn/ui (Base UI) | Client components call the API through a typed `openapi-fetch` client generated from FastAPI's OpenAPI schema. |
| API proxy | Next.js rewrites | `/api/*` → backend, so the httpOnly session cookie stays same-origin. |
| Backend | FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic | Synchronous endpoints; deterministic Python for all scheduling and mastery logic. |
| Database | PostgreSQL | Schema managed only through Alembic migrations. |
| Auth | Opaque session tokens in an httpOnly cookie | Only a SHA-256 hash of the token is stored, so logout and device revocation take effect immediately on the server. Passwords are hashed with Argon2id. |
| External services | Provider interfaces + mock/seeded fallbacks | `GET /providers/status` reports which services are mocked; the UI shows a "Demo mode" notice. |

### Repository layout

```
backend/
  app/
    api/            deps.py (auth, ownership checks, rate limits), routes/
    core/           config, logging (JSON), errors (consistent envelope), security
    db/             SQLAlchemy base + session
    models/         ORM models
    schemas/        Pydantic request/response models
    assessment/     mastery estimation (pure functions)
    planning/       availability, priority, activity sequences, scheduler (pure functions)
    services/       DB ↔ domain logic (syllabus, assessment, planning)
    providers/      LLM, video search, question providers + registry
    seed/           sample syllabus + curated question bank
  alembic/          migrations
  scripts/          export_openapi.py
  tests/
frontend/
  src/app/          (auth)/login|register; (app)/dashboard|onboarding|planner|syllabus|
                    assessments|assessments/[id]|exams|settings|account
  src/components/   app shell, auth form, provider notice, ui/ (shadcn)
  src/lib/          api client (+ generated schema.d.ts), auth context
  src/proxy.ts      optimistic redirect for signed-out visitors
docker-compose.yml
```

### Milestones

Delivery follows the priority order in the spec: **M0** foundation → **M1** P0 core MVP → **M2** P1 adaptive engine → **M3** P2 learning intelligence → **M4** P3 AI enhancements → **M5** P4 exam tools. See [CHECKLIST.md](CHECKLIST.md) for status.

## Running locally (without Docker)

Prerequisites: Python 3.12 with [uv](https://docs.astral.sh/uv/), Node 22, and PostgreSQL 14 or later running locally.

```bash
# 1. Databases
createdb adaptive_study_os
createdb adaptive_study_os_test

# 2. Backend
cd backend
cp ../.env.example .env          # edit DATABASE_URL if your Postgres needs a user/password
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
# API docs: http://localhost:8000/docs

# 3. Frontend (new terminal)
cd frontend
npm install
npm run dev
# App: http://localhost:3000
```

## Running with Docker Compose

```bash
cp .env.example .env   # optional; defaults work
docker compose up --build
```

- App: http://localhost:3000. API: http://localhost:8000 (docs at `/docs`).
- Postgres is exposed on host port **5433** so it doesn't clash with a local install.
- The backend container runs `alembic upgrade head` before starting.

## Tests and checks

```bash
# Backend: uses the adaptive_study_os_test database and rebuilds it through migrations
cd backend
uv run pytest
uv run ruff check . && uv run ruff format --check .

# Frontend
cd frontend
npm test            # Vitest + Testing Library
npm run typecheck   # next typegen && tsc
npm run lint
npm run build
```

Override the test database with `TEST_DATABASE_URL`.

## Regenerating the typed API client

After changing backend routes or schemas:

```bash
cd frontend && npm run gen:api
```

This exports `openapi.json` from FastAPI and regenerates `src/lib/api/schema.d.ts`.

## Configuration

All configuration comes from environment variables; see [.env.example](.env.example). No external credentials are needed. When they're missing, the app uses mock or seeded providers and says so in the UI and at `GET /providers/status`.

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | local Postgres | SQLAlchemy URL (`postgresql+psycopg://…`) |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated origins allowed to call the API directly |
| `SESSION_TTL_HOURS` / `SESSION_COOKIE_SECURE` | `336` / `false` | Session lifetime; set secure cookies behind HTTPS |
| `TRUSTED_PROXIES` | loopback | Proxies whose `X-Forwarded-For` is trusted |
| `LLM_PROVIDER` / `ANTHROPIC_API_KEY` | `mock` | Language model for explanations (real provider planned for M4) |
| `VIDEO_SEARCH_PROVIDER` / `YOUTUBE_API_KEY` | `mock` | Video discovery (YouTube Data API v3 planned for M4) |
| `QUESTION_PROVIDER` | `seeded` | Question source |

## API conventions

- Errors always use the envelope `{"error": {"code": "...", "message": "...", "details": ...}}`. `code` is stable and machine-readable.
- Records owned by another student return **404**, not 403, so their existence isn't revealed. Every endpoint that loads a student-owned record must use `get_owned_or_404` in `app/api/deps.py`.
- Every response carries an `X-Request-ID` header, which also appears in the JSON logs.
- Timestamps are timezone-aware and returned in UTC.

## Security notes

- **Rate limiting** is in-process (fixed window): 10 attempts per minute on `/auth/login` and `/auth/register`, per client IP, plus a per-account limit on login. It resets on restart and isn't shared across workers. Swap in Redis before running more than one process.
- **Client IP behind the proxy:** Next.js rewrites pass the incoming `X-Forwarded-For` header through unchanged and don't add the real client IP. The per-IP limit is only reliable when a reverse proxy in front of Next.js (nginx, a load balancer) **overwrites** `X-Forwarded-For`. The per-account login limit doesn't depend on that header.
- Set `SESSION_COOKIE_SECURE=true` whenever the app is served over HTTPS.

## Core algorithms

All scheduling and mastery logic is deterministic Python, with no LLM involved. The pure modules are unit-tested and each one documents its rules at the top of the file.

- **Mastery** ([backend/app/assessment/mastery.py](backend/app/assessment/mastery.py)) is a difficulty-weighted Beta-Bernoulli estimate with a Beta(1, 1) prior. Small samples are pulled toward 50%, so one easy correct answer can't produce "strong". Fewer than 4 graded answers marks the estimate as *provisional*. Self-ratings are stored separately and never feed into mastery. Unanswered questions count against the score but aren't used as mastery evidence.
- **Daily capacity** ([backend/app/planning/availability.py](backend/app/planning/availability.py)) is the weekday or weekend budget (or a date exception), capped by the daily maximum, then limited by study windows minus commitments. If no windows are set, 06:00–22:00 is assumed. Breaks use window time but not study budget.
- **Topic priority** ([backend/app/planning/priority.py](backend/app/planning/priority.py)) is a weighted sum of normalised weightage, knowledge gap, urgency, difficulty and prerequisite importance. Unknown weightage falls back to the subject's median known weightage, and the explanation says so.
- **Scheduler** ([backend/app/planning/scheduler.py](backend/app/planning/scheduler.py)):
  - The day before each exam is reserved for revision and a mock quiz.
  - Learning activities are interleaved by time pressure, switching to earliest-deadline-first when shared capacity before a deadline gets tight.
  - Prerequisites go first: a dependent topic can start once its prerequisite is half scheduled. This is relaxed close to a deadline.
  - Nothing ever exceeds the daily budget or window time. Anything that doesn't fit is reported as a shortfall by subject and topic, lowest priority first, rather than producing an impossible timetable.

## Known limitations (after Milestone 1)

- **Manual regeneration:** the plan is regenerated when you press the button. Automatic re-planning after quizzes, missed tasks or availability changes is Milestone 2.
- **Revision timing:** revision is only scheduled on the day before each exam. Spaced revision is Milestone 3.
- **Recency:** mastery ignores how old the evidence is (Milestone 2), and multiple-choice guessing isn't modelled beyond the prior.
- **Questions:** only sample-syllabus topics have questions. Topics you add yourself are listed as "skipped" in diagnostics until question generation (Milestone 4).
- **Providers:** the real Anthropic and YouTube providers aren't implemented yet. Selecting them falls back to mocks, and the fallback reason is shown at `/providers/status`.
