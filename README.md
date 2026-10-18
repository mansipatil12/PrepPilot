# PrepPilot

PrepPilot is a personalized exam-preparation platform. It builds a day-wise study plan from a student's syllabus, exam dates, available hours and *demonstrated* knowledge, and adapts the plan as new evidence comes in.

- **Spec:** [SPEC.md](SPEC.md)
- **Build checklist / progress:** [CHECKLIST.md](CHECKLIST.md)
- **Privacy Policy and Terms of Use:** served at `/privacy` and `/terms` (`frontend/src/app/privacy/`, `frontend/src/app/terms/`). Update them whenever the app's data handling changes.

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
                    assessments|assessments/[id]|mistakes|analytics|exams|settings|account;
                    page.tsx (landing), privacy, terms: public, statically prerendered
  src/components/   app shell, auth form, provider notice, ui/ (shadcn)
  src/lib/          api client (+ generated schema.d.ts), auth context
  src/proxy.ts      optimistic redirect for signed-out visitors
docker-compose.yml
```

### Milestones

Delivery followed the priority order in the spec: **M0** foundation → **M1** P0 core MVP → **M2** P1 adaptive engine → **M3** P2 learning intelligence → **M4** P3 AI enhancements → **M5** P4 exam tools. **All six milestones are complete**; see [CHECKLIST.md](CHECKLIST.md) and [Status](#status-and-known-limitations).

## Interface

- **Navigation:** pages are grouped by what the student is doing: **Plan** (dashboard, which also holds the weekly review and analytics; study plan with its exam dates; revision), **Learn** (syllabus, lessons, materials, Ask my notes, handwritten notes), **Practice** (diagnostics, mistake notebook, mock tests), **Insights** (Model Lab) and **Account** (settings, account and devices). It's a sidebar on wide screens and a **Menu** drawer on phones; the current page is marked with `aria-current`. Onboarding and lessons (`/learn/[id]`) are reached from inside their flows. The footer links to `/privacy` and `/terms`. The groups live in `frontend/src/components/app-nav.tsx`.
- **Theme:** an "exercise book" look: notebook-paper surfaces, fountain-pen blue for text and actions, and a red margin rule beside the navigation. Light and dark palettes avoid pure black and white and keep text at WCAG AA contrast; chart colours are separate tokens tuned for each theme (`frontend/src/app/globals.css`). The **Light / Dark / System** switch sits under the navigation (and in the public pages' footer). [next-themes](https://github.com/pacocoursey/next-themes) stores the choice in `localStorage` under the key `theme`, and an inline script applies it before the first paint, so there's no flash. "System" follows the device setting.
- **Reading comfort:** 16px body text with 1.6 line height, paragraphs capped at 75 characters, and animations turned off when the device asks for reduced motion. Body text is Atkinson Hyperlegible and headings are Literata, both self-hosted by `next/font` with size-matched fallbacks, so text doesn't jump when the fonts load.
- **Loading:** the app shell and each page's header render straight away, with skeletons where data will go. No API call is made until the session is confirmed, so a signed-out visitor never sees anyone's data (`src/proxy.ts` redirects them before that). Reads are cached per tab and shared between pages (`src/lib/query-cache.ts`); any successful change clears the cache, so nothing stale is shown after an action. Hovering a nav link warms that page's data, and the dashboard prefetches Model Lab and Ask my notes once it's idle. Chart code (recharts) loads only after the page text.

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

### Demo data

```bash
cd backend && uv run python -m scripts.seed_demo
```

This creates (or resets) **demo@example.com / demo-password-1**: a Class 11 student with the sample syllabus, exams 2–4 weeks away, two diagnostics with mixed results, a week of completed and skipped tasks, mistakes, a spaced-revision recall, a past-paper question, a finished mock test and a weekly goal. Only the demo user is touched.

## Running with Docker Compose

```bash
cp .env.example .env   # optional; defaults work
docker compose up --build
```

- App: http://localhost:3000. API: http://localhost:8000 (docs at `/docs`).
- If those ports are taken (for example by a local dev server), pick others: `FRONTEND_PORT=3100 BACKEND_PORT=8100 docker compose up --build`.
- Postgres is exposed on host port **5433** so it doesn't clash with a local install. Uploaded materials live in the `materials` volume.
- The backend container runs `alembic upgrade head` before starting.
- Demo data: `docker compose exec backend python -m scripts.seed_demo`.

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

### End-to-end tests (Playwright)

```bash
cd frontend
npx playwright install chromium         # once
createdb adaptive_study_os_e2e          # once
npm run test:e2e                        # builds into .next-e2e, starts both servers, runs every test
E2E_SKIP_BUILD=1 npm run test:e2e       # reuse the last e2e build
npm run test:e2e:metrics                # timings, API waterfalls, JS size and axe counts
```

- **Isolation:** the tests run against a production build on ports **3100** (frontend) and **8100** (backend) and the `adaptive_study_os_e2e` database (override with `E2E_DATABASE_URL`), so a dev server on 3000/8000 is never touched. The setup step migrates the database and runs `scripts.seed_demo`.
- **Deterministic:** no API keys are passed, so every provider runs in mock/seeded mode.
- **Coverage:** the landing page, `/privacy`, `/terms` and the register page's consent links; registering and onboarding; the demo login, dashboard and prediction card; Model Lab charts and confusion matrix; uploading notes and asking Ask my notes about Ms. Iyer's TRACE checklist; handwritten notes (4 stages, covered and missing terms); the planner; a full diagnostic; the theme switch across reloads (and with the app's JavaScript blocked); the phone menu at 390px; every navigation link; and sign-out.
- **Accessibility:** axe scans the public pages and twelve app pages in both themes, and fails on any serious or critical WCAG 2.1 A/AA violation.
- **Screenshots:** light and dark screenshots of those pages are written to `frontend/e2e/screenshots/` (gitignored).
- **Metrics:** `test:e2e:metrics` writes `frontend/e2e/results/metrics-<E2E_LABEL>.json`. Compare it with `metrics-before.json` (the numbers from before the UX overhaul).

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
| `LLM_PROVIDER` (`mock`/`openrouter`/`anthropic`), `OPENROUTER_API_KEY`, `LLM_MODEL` | `mock` | Language model; `nvidia/nemotron-3.5-super-vl:free` via OpenRouter by default |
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

- **Mastery** ([backend/app/assessment/mastery.py](backend/app/assessment/mastery.py)) is a difficulty- and recency-weighted Beta-Bernoulli estimate (21-day half-life) with a Beta(1, 1) prior. Small samples are pulled toward 50%, so one easy correct answer can't produce "strong". Fewer than 4 graded answers marks the estimate as *provisional*. It also reports an uncertainty range and a trend. Self-ratings are stored separately and never feed into mastery. Unanswered questions count against the score but aren't used as mastery evidence. Each recalculation is saved as a snapshot with its method and parameters.
- **Calibration** ([backend/app/assessment/calibration.py](backend/app/assessment/calibration.py)) compares the latest confidence reading (per-question "how sure?", or the topic self-rating) with mastery, but only once there are at least 3 graded answers.
  - **Overconfident:** rated 4 or 5 out of 5, but mastery is below 45%. The topic is flagged for reassessment.
  - **Underconfident:** rated 1 or 2 out of 5, but mastery is 70% or more. The app suggests a short validation check rather than extra revision.
  - Calibration never changes mastery.
- **Mistake notebook** ([backend/app/services/mistakes.py](backend/app/services/mistakes.py)):
  - **Entries:** one per question answered wrong, reopened if it's answered wrong again.
  - **Categories:** the error category is only ever set by the student.
  - **Resolved:** only when the mistake has been reviewed *and* answered correctly at least 24 hours after the last wrong answer.
  - **Planning:** unresolved mistakes add a mistake-review task at the start of the topic's sequence and raise the topic's priority.
- **Adaptive loop** ([backend/app/services/planning.py](backend/app/services/planning.py)):
  - **Versions:** every change creates a new plan version; earlier versions are left intact.
  - **What's kept:** each new version keeps completed tasks and everything before the re-plan date, and regenerates only from that date. Finished work isn't scheduled again.
  - **Triggers:**
    - A quiz that meaningfully changes mastery re-plans from tomorrow.
    - A skipped task re-plans from tomorrow.
    - Missed tasks (detected by `POST /study-plans/sync`) re-plan from today.
    - An availability change re-plans from the first day whose capacity changed.
    - Completing a task never triggers a re-plan.
  - **Explanations:** each version stores a per-topic diff with the reason, which is shown as "what changed and why".
- **Daily capacity** ([backend/app/planning/availability.py](backend/app/planning/availability.py)) is the weekday or weekend budget (or a date exception), capped by the daily maximum, then limited by study windows minus commitments. If no windows are set, 06:00–22:00 is assumed. Breaks use window time but not study budget.
- **Topic priority** ([backend/app/planning/priority.py](backend/app/planning/priority.py)) is a weighted sum of seven normalised factors: weightage, knowledge gap, urgency, difficulty, prerequisite importance, time needed and unresolved mistakes.
  - Each student can adjust the weights (`/students/me/scheduling-weights`).
  - Unknown weightage falls back to the subject's median known weightage, and the explanation says so.
  - Each plan version saves a priority snapshot for every topic: its score, factor contributions, bucket (needs attention, mastered but needs revision, can wait, may not fit) and explanation.
- **SWOT and behaviour** ([backend/app/services/analytics.py](backend/app/services/analytics.py)) are rules-based. They're built from study events, assessments and the plan, and every observation carries its evidence. They describe study patterns only.
- **Scheduler** ([backend/app/planning/scheduler.py](backend/app/planning/scheduler.py)):
  - The day before each exam is reserved for revision and a mock quiz.
  - Learning activities are interleaved by time pressure, switching to earliest-deadline-first when shared capacity before a deadline gets tight.
  - Prerequisites go first: a dependent topic can start once its prerequisite is half scheduled. This is relaxed close to a deadline.
  - Nothing ever exceeds the daily budget or window time. Anything that doesn't fit is reported as a shortfall by subject and topic, lowest priority first, rather than producing an impossible timetable.

- **Spaced revision** ([backend/app/planning/revision.py](backend/app/planning/revision.py)) is SM-2-style and deterministic.
  - **Entry:** a topic joins revision when it's finished or assessed at "developing" or better.
  - **Intervals:** the first interval is 3, 2 or 1 days for easy, medium or hard topics. After a recall attempt, the interval multiplies by the topic's "ease" if recalled, stretches ×1.2 if shaky, and resets to 1 day if forgotten.
  - **Before exams:** due dates are pulled back to before the exam.
  - **Forgetting risk** is about 50% on the due date and rises when overdue. It feeds into priority and readiness.
  - **Scheduling:** revision gets its own lane in the scheduler, so new learning can't push it out.
- **Ask my notes (RAG)** ([backend/app/rag/retrieval.py](backend/app/rag/retrieval.py), [backend/app/services/notes_qa.py](backend/app/services/notes_qa.py)) splits the student's own materials into overlapping ~700-character chunks (per PDF page), ranks them with BM25 and answers `POST /notes/ask` from the top chunks only, with validated `[S1]` citations. With no LLM configured it quotes the best passages verbatim. `compare_without_notes` adds a labelled no-notes answer for the hallucination demo. Sample notes: `backend/app/seed/sample_notes_generative_ai.md`.
- **Read my handwritten notes (computer vision)** ([backend/app/vision/ocr.py](backend/app/vision/ocr.py), [backend/app/services/handwritten.py](backend/app/services/handwritten.py)) runs a photo through the four CV stages: acquisition (JPEG/PNG checked by content, size and pixel limits), OpenCV preprocessing (greyscale, resize, denoise, adaptive threshold, projection-profile deskew), Tesseract recognition with per-word confidence, and fuzzy (difflib) matching against the topic's key terms. `POST /vision/handwritten-notes` returns every stage's image so the page can show "how the machine sees your notes". The photo is not stored unless the student opts in (then it becomes one of their study materials). Needs the `tesseract` binary (installed in the Docker image); without it the endpoint returns `503 ocr_unavailable`. Sample photo: `backend/app/seed/handwritten_notes_sample.jpg` (regenerate with `uv run python -m app.seed.handwritten_sample`).
- **Readiness** ([backend/app/planning/readiness.py](backend/app/planning/readiness.py)) keeps three measures separate:
  - **coverage** — share of the syllabus whose learning is finished;
  - **mastery** — average mastery of the topics that have been assessed;
  - **readiness** — demonstrated share of the whole syllabus, discounted for forgetting risk, with unassessed topics counted as 0.
  - It's marked provisional when less than 60% of the syllabus has been assessed or there are fewer than 10 graded answers. It is never presented as a pass probability.
- **Preparation risk** is rules-based, with thresholds set in `.env`. It looks at missed or skipped tasks, workload versus capacity, and how much of a subject is still weak or unassessed close to its exam.
- **Recovery** uses the same scheduler, with trimmed sequences, a minimum share of each subject's top topics guaranteed, and two modes:
  - **Balanced:** spreads effort across subjects.
  - **Maximum attainable:** orders topics by importance × knowledge gap ÷ time needed.
  - **Review first:** proposals are previewed and only applied when the student accepts them. Missed work above `BACKLOG_AUTO_REPLAN_MAX_MINUTES` becomes a backlog proposal instead of being re-planned automatically.
- **Prerequisites:** a weak, assessed prerequisite adds a short targeted revision before the topic that depends on it, without blocking it. `/syllabus/graph` shows the dependency graph and highlights weak foundations.
- **Video discovery** ([backend/app/resources/ranking.py](backend/app/resources/ranking.py)):
  - **Source:** YouTube Data API v3, with search results cached for 7 days.
  - **Ranking:** uses metadata only — relevance, duration fit, language, and subject or level mentions — with a capped popularity tiebreak.
  - **Filtering:** shorts, live streams and irrelevant results are dropped.
  - **Honesty:** the UI says that video contents weren't checked. Mock results have no URLs and can't be saved.
- **Learning sessions** run in this order: the YouTube embed (`youtube-nocookie`) with checkpoint quizzes for videos over 20 minutes, a quiz after the video, screen-free work, then a follow-up quiz. Only the quizzes affect mastery.
- **AI** is used only to generate questions and revision packs, never to schedule.
  - **Provider:** `AnthropicLLMProvider` uses the official SDK's `beta.messages.parse` with a Pydantic schema and server-side refusal fallbacks, defaulting to `claude-opus-5-5` at medium effort.
  - **Validation:** output is validated again before saving. Invalid questions are dropped, and generated questions are stored with source `generated`, never shown as past papers.
  - **Fallback:** without an API key, material uploads produce a labelled rule-based extract.

- **Past papers** ([backend/app/services/exam_tools.py](backend/app/services/exam_tools.py)):
  - `verified_pyq` is reserved for an authorised dataset loaded with `import_verified_dataset`, and none ships with the app.
  - Questions a student enters are `past_paper`, labelled "as entered, not independently verified".
  - A database CHECK constraint rejects either label without an exam year and a source, and the API offers no way to relabel a question. So AI-generated questions can never become past papers.
  - Topic frequency statistics come with a note that past frequency doesn't guarantee future coverage.
- **Mock tests:**
  - **Questions:** spread across topics by exam weightage using a largest-remainder split, at roughly 2 minutes per question, preferring past-paper questions.
  - **Deadline:** fixed when the test starts. Answers saved after it, plus a 60-second grace period, are rejected or dropped.
  - **Report:** score; accuracy and time per topic; slow questions (more than 2× the median time and at least 90 s); rushed wrong answers (under 15 s); unanswered questions; follow-ups. It says it's a practice score, not a prediction.
- **Weekly review** ([backend/app/services/weekly.py](backend/app/services/weekly.py)):
  - Covers planned versus completed work, days studied, missed sessions with their reasons, mastery that improved or slipped, topics still weak, goal progress, a 6-week consistency trend, and suggestions for next week.
  - Finished weeks are frozen. There are no streaks or comparisons with other students.
- **Accountability sharing:** off by default.
  - A student can create a revocable read-only link; only a hash of its token is stored.
  - It shows study time and consistency, and quiz scores only if the student allows it. Nothing is public or ranked.

## Status and known limitations

**Done:** all milestones, M0–M5.
- **Tests:** 274 backend tests (pytest, including the spec's §29 list; one slow reproducibility test runs with `RUN_SLOW=1`), 56 frontend unit tests (Vitest) and 21 end-to-end tests (Playwright, with axe), with lint, typecheck and a production build passing.
- **Docker:** `docker compose up --build` was verified end to end, including demo seeding and file uploads.

**Not verified live:**
- **External services:** the YouTube Data API and Anthropic providers are tested against mocked transports and clients only, because no API keys were available. Set `VIDEO_SEARCH_PROVIDER=youtube` + `YOUTUBE_API_KEY` and `LLM_PROVIDER=anthropic` + `ANTHROPIC_API_KEY` to use them.

**Known limitations:**
- **Guessing:** multiple-choice guessing isn't modelled beyond the mastery prior. Mock-test time per question is reported by the browser, and capped by the server.
- **Missed tasks:** detected when the app is opened (`POST /study-plans/sync`), not by a background job.
- **History growth:** each plan version copies completed tasks so it's a complete snapshot. Storage grows with the number of versions.
- **Scanned PDFs:** pages with no text layer are read by Tesseract OCR (first 5 such pages only, flagged as OCR text). Without Tesseract installed they are kept but produce no text. OCR of handwriting is error-prone. Watching a video is self-reported.
- **Single-instance assumptions:** rate limiting is in-process and uploads are on local disk. Move both to shared stores (Redis, object storage) before running several backend instances.
- **No verified dataset:** no verified past-paper dataset is included; students add their own past-paper questions.
- **Not built (P3 "AI study companion"):** no chat over your notes and no retrieval layer. Generation puts a capped amount of an uploaded file straight into the prompt.
