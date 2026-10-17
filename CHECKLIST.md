# Adaptive Study OS — Build Checklist

Build day: **2026-10-17**. Spec: [SPEC.md](SPEC.md) (section numbers in brackets).

Today's goal: **Milestones 0–2 working end to end (P0 + P1).** Milestones 3–5 were stretch goals — **all completed**.

**Definition of done for each item:** the code runs, it has tests where they make sense, and it works without external API keys.

---

## Milestone 0 — Foundation & scaffolding ✅

### Repo & tooling
- [x] `git init`, `.gitignore`, `README.md`
- [x] Monorepo layout: `backend/`, `frontend/`, `docker-compose.yml`
- [x] `.env.example` with no real credentials [§2]
- [x] Docker Compose: `db` (PostgreSQL), `backend`, `frontend` *(config validated; `docker compose up` not yet run because Docker wasn't running)*
- [x] Brief architecture + milestone plan written in README [Role]

### Backend skeleton
- [x] FastAPI app, settings loaded from env (Pydantic settings)
- [x] SQLAlchemy 2.x + Alembic configured; first migration runs
- [x] `/health` endpoint
- [x] Structured logging + consistent error response format [§15]
- [x] CORS restricted to frontend origin [§15]
- [x] pytest setup with test DB + fixtures

### Auth & authorization [§15]
- [x] User model, password hashing
- [x] Register / login / logout; session or JWT handling
- [x] `current_user` dependency; ownership-check helper for student-owned records
- [x] Test: user A cannot read/modify user B's data [§29]

### Provider interfaces (stubs now, real later) [§14]
- [x] `LLMProvider` interface + `MockLLMProvider` (clearly labelled mock)
- [x] `VideoSearchProvider` interface + `MockVideoSearchProvider` (never fabricates real URLs)
- [x] `QuestionProvider` interface + `SeededQuestionProvider`
- [x] Provider selection driven by env vars; timeouts and failure handling

### Frontend skeleton
- [x] Next.js + TypeScript + Tailwind + shadcn/ui
- [x] API client (typed), auth pages, protected layout + nav
- [x] Frontend test framework configured

---

## Milestone 1 — P0 Core MVP ✅

### Data model (initial migration) [§12]
- [x] User, StudentProfile *(and every student-owned row carries `user_id` for one-step ownership checks)*
- [x] Subject, Chapter, Topic (difficulty, weightage incl. **unknown**, est. time, status) [§3, §21]
- [x] TopicPrerequisite (edge table)
- [x] Exam (per subject, date)
- [x] AvailabilityWindow, AvailabilityException, Commitment [§20]
- [x] StudentTopicState (self-reported understanding, confidence, mastery — kept **separate**) [§1, §16]
- [x] Question, AnswerOption (with `source` field: seeded / generated / verified PYQ) [§24]
- [x] Assessment, AssessmentAttempt, Response (timestamps) *(each attempt is its own `assessments` row, answers live in `assessment_responses`)*
- [x] StudyPlan, PlanVersion, StudyTask (date, topic, activity type, duration, priority, status, reason, expected outcome) [§6]
- [x] StudyActivityEvent
- [x] FKs, unique constraints, indexes, timestamps, delete policies

### Onboarding & profile [§3, §20]
- [x] API: `POST /students`, `GET/PATCH /students/me`
- [x] Onboarding wizard: profile → subjects → exams → syllabus → availability → self-ratings
- [x] Availability: weekday/weekend hours, study windows, max daily duration, session length, breaks, unavailable dates
- [x] Everything editable after onboarding

### Syllabus tracker [§3]
- [x] CRUD endpoints for subjects / chapters / topics / prerequisites
- [x] Sample syllabus seed data (works with no AI)
- [x] Syllabus explorer screen (C): hierarchy, understanding, mastery, status
- [x] Self-reported understanding rating per topic

### Exam countdown
- [x] `GET /exams`, exam CRUD
- [x] Countdown widget on dashboard

### Diagnostic assessment [§4]
- [x] `POST /assessments/diagnostic` (pick subject/topics, mixed difficulties)
- [x] Seeded MCQ bank covering sample syllabus
- [x] Correct answers **never** sent before submission
- [x] Resume an in-progress attempt *(answers autosave; starting again resumes)*
- [x] `POST /assessments/{id}/submit` → score, explanations, per-topic accuracy
- [x] Initial mastery estimate (no "mastered" from self-report alone)
- [x] Diagnostic screen (D): question flow + results

### Availability-aware daily planner [§6, §20]
- [x] Deterministic Python scheduling engine (modular, weight config)
- [x] Respects exam dates, daily limits, windows, session length, breaks, unavailable dates
- [x] Mix of activity types incl. screen-free study, revision, quizzes
- [x] Per-task explanation string
- [x] Shortfall detection: explain instead of producing an impossible plan
- [x] `POST /study-plans/generate`, `GET /study-plans/current`
- [x] `POST /study-tasks/{id}/complete | skip | reschedule`
- [x] Planner screen (E): day-wise tasks, status, duration, priority, reason
- [x] Tests: respects availability and exam dates; never exceeds daily limit [§29]

### Dashboard (B) — first version
- [x] Exams + countdowns, today's plan, subject progress, recent results

**✅ P0 checkpoint:** onboard → syllabus → diagnostic → plan generated → complete a task, all with no API keys.

---

## Milestone 2 — P1 Adaptive engine ✅

### Mastery calibration [§16]
- [x] Mastery engine: accounts for difficulty, sample size, recency, consistency
- [x] Confidence vs. performance mismatch rules (flag high-conf/low-score; validate low-conf/high-score)
- [x] Uncertainty / "provisional" output when evidence is thin
- [x] Single easy quiz cannot jump a topic to full mastery [§8]
- [x] MasteryEvidence + ConfidenceHistory tables (with calculation metadata) [§27] *(graded responses are the evidence; `mastery_snapshots` store each calculation with method + parameters)*
- [x] Endpoints: confidence update, mastery evidence/history [§28]
- [x] Tests: mismatch → reassessment; strong perf not downgraded by low confidence; thin data → provisional [§29]

### Topic prioritization [§21]
- [x] Priority engine: normalized factors (weightage, mastery, difficulty, prereq importance, time needed, days remaining, mistakes) *(forgetting risk arrives with spaced revision in M3)*
- [x] Configurable weights (SchedulingWeights table / config)
- [x] Explicit fallback when weightage is unknown
- [x] Buckets: needs attention / mastered-needs-revision / deferrable / may not fit
- [x] Priority snapshot table + "why" endpoint
- [x] Top factors shown in UI
- [x] Tests: priorities respond to mastery, weightage, time remaining [§29]

### Dynamic rescheduling / adaptive loop [§9]
- [x] Event triggers: quiz submitted, task completed/missed, availability changed
- [x] Recalculate mastery → priorities → affected future tasks only
- [x] Completed tasks and history preserved; new PlanVersion on meaningful change
- [x] Plan diff ("what changed and why") shown to student
- [x] Availability change only re-plans affected future tasks [§20]

### Mistake notebook [§18]
- [x] MistakeEntry + MistakeReview tables
- [x] Auto-create on wrong answers; error category optional (never guessed)
- [x] Notebook screen (J): filter, review, retry, recurring patterns
- [x] "Resolved" only after later correct performance
- [x] Mistakes feed targeted review tasks into the planner
- [x] Test: repeated mistakes → targeted follow-up practice [§29]

### SWOT & behavior (rules-based) [§5]
- [x] Behavioral metrics: planned vs completed, missed/postponed, time per activity, trends
- [x] SWOT generator with evidence links
- [x] `GET /analytics/swot`; Analytics screen (H) with Recharts

**✅ P1 checkpoint:** a quiz result visibly changes mastery, priorities, and tomorrow's plan, and shows why.

---

## Milestone 3 — P2 Learning intelligence ✅

### Prerequisite graph [§19]
- [x] DAG validation (reject cycles on create/update) *(built in M1)*
- [x] Weak prerequisites → targeted revision recommendations (not hard blocks)
- [x] Dependency view screen (K)
- [x] Tests: no cycles; weak prereqs influence recommendations [§29]

### Spaced revision [§17]
- [x] RevisionSchedule + RecallAttempt tables; forgetting-risk calculation
- [x] Intervals shrink on failure, grow on success; exam-date aware
- [x] Revision time reserved separately from new-learning time
- [x] Revision attempt endpoint
- [x] Test: poor recall schedules earlier revision [§29]

### Readiness & risk [§22]
- [x] Separate measures: coverage, mastery, readiness
- [x] Readiness estimate with evidence + "provisional" label
- [x] Rule-based preparation-risk indicator
- [x] Readiness panel (L) on dashboard/analytics
- [x] Test: readiness distinguishes coverage from mastery [§29]

### Exam rescue & backlog recovery [§10, §23]
- [x] Configurable activation thresholds
- [x] Balanced mode + Maximum attainable preparation mode
- [x] Minimum coverage per subject; list of content that won't fit
- [x] Backlog recovery (don't dump all missed tasks into tomorrow)
- [x] Student reviews & accepts plan; RecoveryDecision stored
- [x] `POST /study-plans/recovery`; Exam rescue screen (I)
- [x] Quick rescue session (15/30 min) generator + screen (M)
- [x] Tests: rescue fits time; recovery never exceeds workload limits [§29]

---

## Milestone 4 — P3 AI enhancements ✅

### YouTube discovery [§7]
- [x] YouTube Data API v3 provider (env-configured), quota-aware, cached *(tested with a mocked transport; not run against the live API — no key in this environment)*
- [x] Query builder (topic, level, language); metadata-based ranking
- [x] Honest labelling: metadata only, no claims about video contents
- [x] `GET /resources/search`; select & attach resource to topic
- [x] Resources screen (F) with learning sequence

### Learning session [§8]
- [x] `POST /learning-sessions`; official YouTube embed
- [x] Checkpoints for long videos, quiz after short ones
- [x] `POST /learning-sessions/{id}/submit-quiz` → score, explanations, mastery update
- [x] Follow-up screen-free task + follow-up assessment
- [x] Session screen (G)

### Notes-to-revision [§25]
- [x] Upload PDF/text (size + format limits), link to topics
- [x] Generate notes / flashcards / questions via LLM provider, labelled as AI-generated, with source attribution
- [x] Fallback when extraction/AI fails (keep original file)
- [x] Study materials screen (O)

### LLM providers [§14]
- [x] Real LLM provider; structured output validation before saving *(Anthropic SDK, `claude-opus-5-5`; tested with a mocked client — no key in this environment)*
- [x] LLM explains recommendations only, never overrides the scheduler

---

## Milestone 5 — P4 Advanced exam tools ✅

- [x] PYQ source metadata (year, source, verified flag) [§24] *(`verified_pyq` for authorised datasets, `past_paper` for student-entered; DB constraint enforces provenance)*
- [x] Timed mock test builder + attempt timing records
- [x] Post-test report: strengths, weak topics, timing issues, follow-ups
- [x] Test: generated questions never labelled as verified PYQs [§29]
- [x] Weekly progress summary + goal setting [§26]
- [x] Optional accountability sharing (private by default, no leaderboards)
- [x] Weekly review screen (P)

---

## Wrap-up (end of day) ✅

- [x] All backend tests pass (`pytest`); frontend tests pass
- [x] `docker compose up` brings up a working app *(verified with the working tree on alternate ports 3100/8100, including seeding and uploads)*
- [x] Seed script loads a demo student with syllabus, exams, and attempts
- [x] README: setup, env vars, architecture, algorithm assumptions & limitations [§29]
- [x] OpenAPI docs reachable at `/docs`
- [x] Note which milestones were completed and what's left *(README → Status and known limitations)*
