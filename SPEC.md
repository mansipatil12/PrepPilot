# Adaptive Study OS — Product & Engineering Specification

## Role

Act as a senior full-stack engineer, AI engineer, and product architect. Build a working MVP of an adaptive, personalized exam preparation platform.

You are responsible for designing the architecture, implementing the application, creating the database schema, integrating external services where configured, writing tests, and documenting how to run and deploy the project.

Do not stop after producing a plan, architecture document, or frontend mockup. Inspect the existing repository, make reasonable implementation decisions, and build the working application incrementally. If the repository is empty, initialize the project using the stack below.

Before implementation, provide a brief architecture and milestone plan. Then proceed with implementation without waiting for approval on ordinary technical decisions. Ask for clarification only when a missing decision genuinely blocks progress.

> **Note on structure:** Sections 16–29 extend the earlier sections. Treat them as extensions to existing requirements, not as instructions to create duplicate database models, endpoints, or screens.

---

## Table of contents

**Part A — Core specification**

1. [Product vision](#1-product-vision)
2. [Recommended technology stack](#2-recommended-technology-stack)
3. [Student onboarding and profile](#3-student-onboarding-and-profile)
4. [Initial diagnostic assessment](#4-initial-diagnostic-assessment)
5. [Student SWOT and behavioral analysis](#5-student-swot-and-behavioral-analysis)
6. [Personalized day-wise study planner](#6-personalized-day-wise-study-planner)
7. [YouTube learning resource discovery](#7-youtube-learning-resource-discovery)
8. [Video-based learning and assessments](#8-video-based-learning-and-assessments)
9. [Adaptive feedback loop](#9-adaptive-feedback-loop)
10. [Failover mode: Exam rescue planning](#10-failover-mode-exam-rescue-planning)
11. [Main application screens](#11-main-application-screens)
12. [Database design](#12-database-design)
13. [API design](#13-api-design)
14. [AI and external service integration](#14-ai-and-external-service-integration)
15. [Security, reliability, and correctness](#15-security-reliability-and-correctness)

**Part B — Extensions**

16. [Confidence calibration and knowledge gap detection](#16-confidence-calibration-and-knowledge-gap-detection)
17. [Forgetting-risk detection and spaced revision](#17-forgetting-risk-detection-and-spaced-revision)
18. [Mistake notebook and error analysis](#18-mistake-notebook-and-error-analysis)
19. [Prerequisite-aware learning](#19-prerequisite-aware-learning)
20. [Realistic availability and study-time planning](#20-realistic-availability-and-study-time-planning)
21. [Marks-weighted prioritization and topic value](#21-marks-weighted-prioritization-and-topic-value)
22. [Readiness estimates and preparation risk](#22-readiness-estimates-and-preparation-risk)
23. [Daily rescue sessions and backlog recovery](#23-daily-rescue-sessions-and-backlog-recovery)
24. [Previous-year questions and exam simulation](#24-previous-year-questions-and-exam-simulation)
25. [Notes-to-revision workflow](#25-notes-to-revision-workflow)
26. [Study accountability and progress review](#26-study-accountability-and-progress-review)
27. [Expanded data models](#27-expanded-data-models)
28. [Additional API endpoints](#28-additional-api-endpoints)
29. [Testing requirements for adaptive behavior](#29-testing-requirements-for-adaptive-behavior)

**Part C — Delivery**

- [Recommended implementation order](#recommended-implementation-order)

---

# Part A — Core specification

## 1. Product vision

Adaptive Study OS is a personalized exam preparation system that helps students prepare for upcoming examinations using their syllabus, exam schedule, current knowledge, available study time, and learning behavior.

The system should continuously perform this loop:

1. Understand the student and their academic goals.
2. Import or construct their syllabus and exam schedule.
3. Assess their current knowledge using diagnostic questions.
4. Identify strengths, weaknesses, and knowledge gaps.
5. Generate a realistic, personalized, day-wise study plan.
6. Find relevant YouTube learning resources for individual topics.
7. Combine video-based learning with screen-free reading, handwritten notes, recall, and problem-solving.
8. Assess learning using quizzes and practice questions.
9. Update the student's mastery estimates and performance records.
10. Adapt the study plan based on new evidence.
11. Activate a failover strategy when the student falls behind or an exam approaches.

The system must be adaptive rather than a static timetable generator.

### Core product principle

**Self-reported understanding is not the same as demonstrated knowledge.** Maintain both separately and use assessment results to calibrate the student's estimated mastery.

---

## 2. Recommended technology stack

Use the following stack unless the existing repository has a compelling reason to use an alternative.

| Layer | Choice |
| --- | --- |
| Frontend | Next.js with TypeScript and React |
| Styling | Tailwind CSS + an accessible component library such as shadcn/ui |
| Backend | Python with FastAPI |
| Database | PostgreSQL |
| ORM & migrations | SQLAlchemy 2.x and Alembic |
| Validation | Pydantic |
| Background jobs | Simple background-task mechanism for the MVP; add a queue only if genuinely required |
| Charts | Recharts |
| Testing | pytest (backend) + an appropriate frontend testing framework |
| Deployment | Docker and Docker Compose for local development |

- Use environment variables for secrets, API keys, and configuration. Provide an `.env.example` file without real credentials.
- If external AI or search credentials are unavailable, the application must still run using clearly identified mock or deterministic providers. **Never silently pretend that mock results are real external search results.**

---

## 3. Student onboarding and profile

Implement an onboarding flow that collects the information needed to generate a personalized study plan.

### Required information

- Student name or display name.
- Academic level, board, examination type, and subjects.
- Syllabus, organized by subject, chapter, and topic.
- Exam dates for each subject.
- Topic difficulty and exam weightage, where available.
- Available study hours on weekdays and weekends.
- Existing commitments and preferred study times.
- Preferred language for learning resources.
- Self-reported understanding of topics, where known.

Allow students to edit this information later.

> Extended by [§20 Realistic availability](#20-realistic-availability-and-study-time-planning).

### Syllabus management

Provide a way to create, edit, and organize syllabus content manually.

Support a structured hierarchy: **Subject → Chapter → Topic**.

Each topic should support:

- Name and description.
- Difficulty level.
- Exam weightage or importance.
- Prerequisite topics.
- Estimated learning time.
- Completion status.
- Self-reported understanding.
- Estimated mastery based on assessment evidence.
- Associated learning resources.

Do not require an AI API to create or edit syllabus entries.

For the MVP, manual syllabus entry and sample syllabus data are sufficient. Keep the design extensible for future syllabus imports.

---

## 4. Initial diagnostic assessment

Before generating the first personalized study plan, run an initial diagnostic assessment.

### Assessment flow

1. Select a subject and the relevant syllabus topics.
2. Generate or retrieve diagnostic questions for those topics.
3. Ask questions at a range of difficulty levels.
4. Collect answers and evaluate them.
5. Record the results by topic.
6. Calculate an initial mastery estimate.
7. Identify likely strengths and weaknesses.
8. Use these results to generate the initial study plan.

- Where an LLM is configured, it may generate questions based on topic descriptions and available learning material.
- Where no LLM is configured, use seeded questions or a deterministic question provider.
- Question generation must not be a hard dependency for starting or running the application.

### Assessment requirements

- Support multiple-choice questions initially.
- Store the question, options, correct answer, explanation, topic, and difficulty.
- Record student responses and timestamps.
- Calculate accuracy by topic and subject.
- Do not expose correct answers before submission.
- Allow a student to finish or resume an assessment where practical.
- Keep self-reported confidence separate from test performance.
- Do not label a topic as mastered solely because a student says they understand it.

> Extended by [§16 Confidence calibration](#16-confidence-calibration-and-knowledge-gap-detection).

---

## 5. Student SWOT and behavioral analysis

Generate an explainable student preparation profile after the initial assessment and update it as new evidence becomes available.

### SWOT analysis

**Strengths**

- Topics with consistently strong assessment performance.
- Subjects with good demonstrated mastery.
- Effective study patterns observed over time.

**Weaknesses**

- Topics with low diagnostic scores.
- Repeated errors or knowledge gaps.
- Incomplete prerequisite concepts.

**Opportunities**

- High-weightage topics that can be improved within the remaining time.
- Topics where targeted revision could yield meaningful gains.
- Available time slots that can be used more effectively.

**Threats**

- Upcoming exams with insufficient preparation time.
- Large amounts of unfinished syllabus.
- Repeatedly missed study sessions.
- Insufficient time reserved for revision and mock exams.

Each observation should be supported by recorded evidence whenever possible.

### Behavioral analysis

Track observable study behavior, including:

- Planned versus completed study sessions.
- Missed or postponed tasks.
- Time spent on different activities.
- Quiz performance trends.
- Self-reported confidence compared with actual scores.
- Revision frequency and subsequent assessment performance.

Use these observations to suggest changes to the study plan.

- Do not infer medical conditions, personality traits, intelligence, or psychological diagnoses.
- For the MVP, a rules-based behavioral analysis engine is acceptable. AI may summarize the findings, but it should not replace the underlying calculations.

---

## 6. Personalized day-wise study planner

Build a scheduling engine that generates a day-wise plan from the student's syllabus, exams, mastery estimates, learning preferences, and available study hours.

### Each study task must include

- Date.
- Subject, chapter, and topic.
- Activity type.
- Estimated duration.
- Priority.
- Completion status.
- Reason for assignment.
- Expected outcome.

### Supported activity types

- Watch a learning video.
- Read a textbook or other material.
- Write handwritten notes.
- Practice active recall.
- Solve practice questions.
- Revise a previously studied topic.
- Take a quiz or mock assessment.
- Review mistakes.

### Scheduling constraints

The planner must:

- Respect subject-specific exam dates.
- Respect daily availability and study-hour limits.
- Allocate more attention to weak, important topics.
- Account for topic difficulty and prerequisites.
- Include screen-free study and practice time.
- Schedule revision and assessment time.
- Avoid assigning unrealistic workloads.
- Allow students to complete, skip, or reschedule tasks.
- Recalculate the remaining plan when meaningful changes occur.

Avoid treating every chapter equally. Topic priority should depend on factors such as exam weightage, current mastery, difficulty, prerequisites, time remaining, and estimated time required.

- Implement the initial scheduling algorithm as **deterministic Python code, not as an LLM prompt**.
- Keep the algorithm modular so that its priority weights can be adjusted and tested.

> Extended by [§20 Availability](#20-realistic-availability-and-study-time-planning) and [§21 Prioritization](#21-marks-weighted-prioritization-and-topic-value).

### Explainability

For each recommended task, provide a short explanation such as:

> "Prioritized because this topic has high exam weightage, low demonstrated mastery, and is required for two upcoming topics."

When the plan changes, show the student what changed and why.

---

## 7. YouTube learning resource discovery

For each topic assigned to the student, search for relevant educational videos.

- Use the official **YouTube Data API v3** when credentials are configured.
- Keep resource discovery behind a provider interface so alternative search services can be added later.

### Resource discovery workflow

1. Construct a search query from the topic, syllabus, academic level, and preferred language.
2. Retrieve candidate videos.
3. Collect available metadata such as title, channel, description, duration, and publication date.
4. Filter out irrelevant or unsuitable results where possible.
5. Rank the remaining candidates.
6. Present a small, useful selection of videos for the topic.
7. Allow the student to select a video.
8. Store the selected resource and its association with the syllabus topic.

### Ranking criteria

- Relevance to the topic and syllabus.
- Academic level.
- Language preference.
- Coverage of the intended learning objectives.
- Video duration.
- Source or channel quality, where verifiable.
- Whether the video appears suitable for the student's available time.

Guardrails:

- Do not assume popularity guarantees educational quality.
- Do not claim to have verified the full contents of a video unless those contents have actually been examined. If transcripts are unavailable, rank using the available metadata and label the limitations honestly.
- Respect API quotas and cache resource-search results where appropriate.

### Learning sequence

Recommend an ordered sequence of activities for each topic:

1. Briefly review prerequisites or learning objectives.
2. Watch the selected educational video.
3. Complete a comprehension test.
4. Put the screen away and read a textbook or notes.
5. Write a summary or solve problems independently.
6. Complete a short recall quiz.
7. Record remaining doubts or mistakes.

The system should not assume that watching a video alone constitutes learning.

Store video URLs and metadata, not copies of copyrighted videos.

---

## 8. Video-based learning and assessments

Create a learning-session interface associated with a specific topic and video.

### Video session

Display:

- Video title and channel.
- Embedded YouTube player where supported.
- Topic and learning objectives.
- Estimated duration.
- Progress and completion controls.
- Related questions and notes.

Use the official YouTube embed where possible. Do not attempt to download videos or bypass platform restrictions.

### Assessment timing

- For short videos, provide a quiz after the video.
- For longer videos, divide the session into meaningful segments and provide checkpoints between them.
- For the MVP, checkpoint questions may be generated or configured before the session. Do not assume that reliable transcript analysis, automatic scene understanding, or precise playback-event tracking is available without the required integration.

A student should be able to:

1. Start a learning session.
2. Watch the video.
3. Complete the relevant checkpoint or end-of-video quiz.
4. Submit answers.
5. See their score and explanations.
6. Mark the video session complete.
7. Proceed to the screen-free study activity.
8. Complete a follow-up assessment.

Do not rely exclusively on self-reported video completion to measure learning.

### Assessment feedback

After submission:

- Calculate the score.
- Record results by topic.
- Identify incorrect answers and misconceptions where the evidence supports them.
- Update the student's assessment history.
- Update the mastery estimate.
- Recommend additional practice or revision if needed.

Do not let a single easy quiz cause an unjustified jump to full mastery.

---

## 9. Adaptive feedback loop

**This is a central feature, not an optional enhancement.**

Whenever the student completes a quiz, finishes a study activity, misses a task, or changes their available time, evaluate whether the remaining study plan needs to change.

### Update process

1. Save the new event and assessment results.
2. Recalculate topic mastery estimates.
3. Update subject-level progress.
4. Re-evaluate strengths, weaknesses, and study behavior.
5. Recalculate task priorities.
6. Rebuild or adjust the remaining schedule.
7. Preserve completed tasks and historical records.
8. Explain meaningful changes to the student.

- Keep historical plans or plan versions so that adaptation can be inspected and tested.
- Avoid unnecessarily regenerating the entire plan after every minor interaction. Recalculate only when useful and preserve stable commitments where possible.
- Use deterministic rules for mastery calculations and scheduling. An LLM may explain recommendations but should not silently override the scheduling engine.

---

## 10. Failover mode: Exam rescue planning

Implement a dedicated recovery mode for students who have fallen significantly behind or whose exams are approaching.

This mode should be activated when defined rules indicate that the original plan is no longer feasible, or when the student explicitly requests it.

### Activation signals

- Too many overdue tasks.
- Remaining estimated study time exceeds available time.
- An upcoming exam has substantial unprepared syllabus content.
- Assessment results indicate major gaps close to the exam date.

Make activation thresholds configurable.

### Recovery strategy

1. Recalculate the remaining available study hours.
2. Identify the topics with the greatest expected value for preparation.
3. Prioritize weak, high-weightage topics and important prerequisites.
4. Protect time for revision and exam-style practice.
5. Maintain minimum viable coverage across all relevant subjects.
6. Reduce low-priority or repetitive tasks where appropriate.
7. Clearly identify content that may not fit before the exam.
8. Generate a revised daily plan.
9. Explain the trade-offs and ask the student to accept the new plan.

Use exam weightage, mastery, estimated study time, prerequisite relationships, and time remaining to inform priorities.

Do not simply abandon an entire subject because it is difficult, and do not promise that a student will pass or achieve a particular score.

### Modes

- **Balanced mode:** distribute effort across subjects while prioritizing weak, important topics.
- **Maximum attainable preparation mode:** focus more aggressively on the topics with the greatest expected improvement within the remaining time, while respecting configurable minimum-coverage requirements.

The recovery engine must use the same scheduling constraints as the normal planner.

> Extended by [§23 Daily rescue sessions and backlog recovery](#23-daily-rescue-sessions-and-backlog-recovery).

---

## 11. Main application screens

Implement a functional interface with the following pages.

| # | Screen | Purpose |
| --- | --- | --- |
| A | **Onboarding** | Collect profile information, exams, syllabus, and study availability. |
| B | **Dashboard** | Upcoming exams & countdowns; today's study plan; overall and subject-level syllabus progress; topics requiring attention; recent assessment results; preparation risks; access to recovery mode when appropriate. |
| C | **Syllabus explorer** | Subjects, chapters, topics, understanding ratings, mastery estimates, and completion status. |
| D | **Diagnostic assessment** | Present initial questions, collect responses, and show results. |
| E | **Daily study planner** | Day-wise schedule with task status, duration, priority, and reasons. |
| F | **Learning resources** | Recommended YouTube videos, resource metadata, and the intended learning sequence. |
| G | **Learning session** | Video, checkpoints or quizzes, and follow-up screen-free tasks. |
| H | **Analytics & SWOT** | Mastery trends, strengths, weaknesses, behavioral patterns, and evidence-backed recommendations. |
| I | **Exam rescue** | Explain why the original plan is at risk and let the student review and accept a recovery plan. |

Additional screens introduced by Part B (integrate with the above rather than duplicating):

| # | Screen | Source |
| --- | --- | --- |
| J | **Mistake notebook** — review, retry, recurring patterns | §18 |
| K | **Syllabus dependency view** — prerequisite graph | §19 |
| L | **Readiness dashboard** — subject-wise readiness & risk (may live inside Dashboard/Analytics) | §22 |
| M | **Quick rescue session** — 15/30-minute bounded session | §23 |
| N | **Mock tests & PYQ practice** — timed tests and post-test report | §24 |
| O | **Study materials** — uploads, generated notes, flashcards | §25 |
| P | **Weekly review & accountability settings** | §26 |

Keep the interface clean, responsive, accessible, and student-friendly. Prioritize a coherent workflow over decorative animations or unnecessary gamification.

---

## 12. Database design

Create normalized, persistent data models for at least:

- Users and student profiles.
- Subjects.
- Exams.
- Chapters.
- Topics.
- Topic prerequisites.
- Student topic mastery.
- Diagnostic assessments.
- Questions and answer options.
- Assessment attempts and responses.
- Study plans and plan versions.
- Study tasks.
- Learning resources.
- Resource-to-topic associations.
- Learning sessions.
- Quiz results.
- Study activity events.
- SWOT observations and evidence.
- Behavioral metrics.
- Recovery-plan decisions.

Requirements:

- Add appropriate foreign keys, uniqueness constraints, indexes, timestamps, and deletion policies.
- Use migrations rather than relying solely on automatic table creation.
- Store sensitive information only when necessary.
- Enforce user-level authorization so that one student cannot read or modify another student's data.

> Extended by [§27 Expanded data models](#27-expanded-data-models).

---

## 13. API design

Create documented REST endpoints for the core workflows. Examples:

| Method | Path |
| --- | --- |
| POST | `/students` |
| GET | `/students/me` |
| POST | `/syllabus/import` (or equivalent syllabus creation endpoints) |
| GET | `/subjects` |
| GET | `/exams` |
| POST | `/assessments/diagnostic` |
| POST | `/assessments/{id}/submit` |
| GET | `/study-plans/current` |
| POST | `/study-plans/generate` |
| POST | `/study-tasks/{id}/complete` |
| POST | `/study-tasks/{id}/reschedule` |
| GET | `/resources/search` |
| POST | `/learning-sessions` |
| POST | `/learning-sessions/{id}/submit-quiz` |
| GET | `/analytics/swot` |
| POST | `/study-plans/recovery` |

- Adjust endpoint names and payloads to fit a consistent API design.
- Use Pydantic request and response schemas. Validate input and return appropriate HTTP errors.
- Provide OpenAPI documentation through FastAPI.

> Extended by [§28 Additional API endpoints](#28-additional-api-endpoints).

---

## 14. AI and external service integration

Use provider interfaces for:

- Language model access.
- YouTube search.
- Question generation.
- Question explanation or answer evaluation, if required.

The application must remain usable when these services are unavailable.

Requirements:

- Read credentials from environment variables.
- Handle rate limits, timeouts, invalid responses, and provider failures.
- Validate structured AI outputs before saving them.
- Avoid exposing API keys to the frontend.
- Provide deterministic fallback implementations.
- Clearly distinguish generated content from verified external content.
- Never fabricate video URLs or claim that a search succeeded when it did not.
- Record sufficient metadata to debug failed integrations.

Keep the first version small. Do not introduce a vector database, multi-agent framework, or complex orchestration platform unless a demonstrated requirement justifies it.

---

## 15. Security, reliability, and correctness

> ⚠️ The source text for this section was cut off after "Environment-based se…". Items marked *(completed)* were filled in to finish the section — review and adjust.

Implement:

- Authentication and session management.
- Authorization checks for student-owned records.
- Server-side validation.
- Safe handling of user input and external API responses.
- Environment-based secrets and configuration management.
- Secure password hashing and session/token handling. *(completed)*
- Rate limiting on authentication and external-provider-backed endpoints. *(completed)*
- Restrictive CORS configuration. *(completed)*
- Structured logging and consistent error responses that do not leak secrets or internals. *(completed)*
- Timezone-aware date handling for schedules and exam dates. *(completed)*
- Transactional, idempotent updates for plan regeneration and assessment submission. *(completed)*
- Health-check endpoint for local and container deployments. *(completed)*

---

# Part B — Extensions

## 16. Confidence calibration and knowledge gap detection

Build a knowledge gap engine that compares the student's self-reported understanding with demonstrated performance.

For each topic, maintain separate values for:

- Self-reported understanding.
- Confidence in answering questions.
- Assessment accuracy.
- Estimated mastery.
- Recency of the latest assessment.
- Historical performance and consistency.

Identify mismatches between confidence and performance:

- **High confidence + repeated poor scores** → flag the topic for reassessment and targeted practice.
- **Low confidence + consistently strong results** → recommend a short validation assessment rather than automatically assigning extensive revision.

Requirements:

- Do not treat self-reported understanding as proof of mastery.
- Avoid drawing conclusions from a single question or an assessment that is too small.
- Consider assessment difficulty and sample size when interpreting scores.
- Explain why a topic has been flagged.
- Use new assessment evidence to recalibrate mastery estimates.
- Display uncertainty when evidence is insufficient.

Implement the initial calibration logic using transparent, deterministic rules.

---

## 17. Forgetting-risk detection and spaced revision

Implement a revision scheduling engine that determines when previously studied topics should be revisited.

Consider:

- Time since the last successful recall.
- Previous assessment results.
- Number of successful and unsuccessful revision attempts.
- Topic difficulty.
- Estimated mastery.
- Time remaining before the relevant examination.

Schedule revision sessions at appropriate intervals, bringing back difficult or poorly retained topics sooner than consistently recalled topics.

When a student fails a revision quiz:

1. Record the result.
2. Reassess the topic's mastery.
3. Schedule an appropriate follow-up session.
4. Recommend targeted practice if necessary.
5. Update the remaining study plan.

- Keep revision scheduling separate from initial learning so that revision does not repeatedly get displaced by unfinished syllabus content.
- The revision engine must respect available study hours and examination deadlines.

---

## 18. Mistake notebook and error analysis

Create a persistent mistake notebook that records incorrect answers and recurring learning difficulties.

For each mistake, store:

- Subject, chapter, and topic.
- Original question and the student's answer.
- Correct answer and explanation.
- Date of the mistake.
- Question difficulty.
- Error category, where identifiable.
- Whether the mistake has been reviewed.
- Subsequent performance on similar questions.

Supported error categories:

- Conceptual misunderstanding.
- Incorrect formula or method.
- Calculation error.
- Misinterpretation of the question.
- Forgotten information.
- Careless mistake.

Requirements:

- Do not automatically assign an error category when the evidence is insufficient.
- Provide a dedicated interface to review mistakes, retry questions, and identify recurring patterns.
- Use mistake history to generate targeted revision tasks and practice questions.
- A successfully reviewed mistake should not be permanently considered resolved until subsequent performance provides supporting evidence.

---

## 19. Prerequisite-aware learning

Use the topic prerequisite relationships to prevent the planner from assigning advanced topics before essential foundations have been addressed.

Represent prerequisites as a **directed graph** and validate the graph to prevent circular dependencies.

When a student struggles with a topic:

1. Inspect its prerequisite topics.
2. Identify prerequisites with weak mastery.
3. Recommend targeted prerequisite revision.
4. Adjust the learning sequence where appropriate.
5. Explain how the prerequisite relates to the current topic.

- Do not blindly block all advanced topics when a prerequisite is weak. Consider exam urgency and whether the student can make useful progress in parallel.
- Provide a syllabus dependency view that helps students understand how concepts connect.

---

## 20. Realistic availability and study-time planning

Expand the onboarding and scheduling system to support realistic daily availability.

Allow students to configure:

- Weekday and weekend availability.
- School, college, coaching, work, and other commitments.
- Preferred study windows.
- Maximum daily study duration.
- Preferred session length.
- Breaks between study sessions.
- Exceptional unavailable dates.
- Temporary changes in availability.

Requirements:

- Use these constraints to generate feasible schedules.
- When availability changes, recalculate only the affected future tasks where practical.
- **Never silently exceed the student's configured daily limits.**
- If the remaining syllabus cannot fit into the available time, explain the shortfall and offer recovery options instead of generating an impossible timetable.
- Allow students to manually override their availability and provide an updated schedule.

---

## 21. Marks-weighted prioritization and topic value

Implement a configurable topic-priority engine that estimates which study activities deserve attention first.

Consider:

- Examination weightage, when known.
- Estimated mastery.
- Topic difficulty.
- Prerequisite importance.
- Estimated time needed.
- Days remaining until the relevant exam.
- Forgetting risk.
- Previous mistakes.
- Expected improvement from additional practice, where measurable.

Requirements:

- Use transparent scoring rules rather than asking an LLM to make scheduling decisions.
- Normalize input values and make priority weights configurable.
- Avoid assigning arbitrary weightage when reliable data is unavailable. Allow students to mark weightage as **unknown** and use a clearly identified fallback strategy.
- For each recommendation, display the main factors influencing its priority.

Distinguish between:

- High-priority topics that need attention.
- High-priority topics already mastered but requiring revision.
- Lower-priority topics that can be deferred.
- Topics that may not fit before the examination.

Do not promise a particular marks increase or examination outcome.

---

## 22. Readiness estimates and preparation risk

Build a subject-wise exam readiness dashboard using demonstrated performance and preparation progress.

Consider:

- Assessment-based mastery.
- Syllabus coverage.
- Recent timed-test performance.
- Performance consistency.
- Revision status.
- Unresolved knowledge gaps.
- Time remaining.
- Estimated workload versus available study time.

Requirements:

- Display a readiness estimate with an explanation of its underlying evidence and limitations.
- Where sufficient data is available, show trends over time. When data is insufficient, label the estimate as **provisional** rather than presenting false precision.
- Provide a preparation-risk indicator based on explicit rules, such as overdue high-priority topics, low assessment performance, or an infeasible remaining workload.
- Keep **syllabus completion**, **estimated mastery**, and **exam readiness** as separate measures.
- Do not present a readiness estimate as a guaranteed probability of passing or achieving a particular score.

---

## 23. Daily rescue sessions and backlog recovery

Add a lightweight daily rescue feature for students who have less time or energy than expected.

- Allow the student to request a shorter session, such as 15 or 30 minutes.
- Generate a useful, bounded task using the student's current priorities, available time, and upcoming exams.
- A short session might contain a quick recall exercise, a few targeted questions, or a focused review of a recurring mistake.

Also implement **backlog recovery** when overdue work accumulates.

Requirements:

- Recalculate remaining workload.
- Prioritize important unfinished tasks.
- Preserve necessary revision and mock-test time.
- Avoid moving every missed task into the next day.
- Explain what has been deferred or removed from the immediate plan.
- Allow the student to review and accept substantial changes.
- Track the effectiveness of rescue sessions without treating them as substitutes for adequate preparation.

---

## 24. Previous-year questions and exam simulation

Extend the assessment system to support previous-year questions and timed examination practice.

Where verified question datasets or authorized sources are available:

- Associate questions with relevant subjects and topics.
- Store examination year and source metadata.
- Track difficulty and question format where known.
- Provide topic-wise practice.
- Generate timed mock tests from eligible questions.
- Record accuracy, time spent, and error categories.
- Analyze performance by topic and subject.

Requirements:

- Distinguish verified historical questions from AI-generated practice questions.
- **Never label an AI-generated question as a genuine previous-year question.**
- For mock tests, provide a post-test report showing strengths, weak topics, timing issues, and recommended follow-up tasks.
- Do not claim that historical question frequency guarantees future examination coverage.

---

## 25. Notes-to-revision workflow

Allow students to upload supported study materials, such as PDFs or text documents, and associate them with syllabus topics.

Where document processing is configured, provide the ability to generate:

- Concise revision notes.
- Flashcards.
- Practice questions.
- Key-term lists.
- Formula summaries.
- Topic-specific recall exercises.

Requirements:

- Show which uploaded material was used to generate each output where source attribution is available.
- Validate generated content and clearly identify AI-generated material.
- If document extraction or AI services fail, retain the original uploaded material and provide a useful fallback.
- Respect file-size limits, supported formats, access permissions, and applicable copyright restrictions.
- Do not assume that an uploaded document fully covers the official syllabus.

---

## 26. Study accountability and progress review

Provide optional tools that help students maintain consistency without introducing unnecessary social pressure.

Implement:

- Daily and weekly progress summaries.
- Planned versus completed study time.
- Weekly goal setting.
- Missed-session review.
- Study consistency trends.
- Optional accountability sharing with a trusted study partner.

Requirements:

- Allow students to keep their performance private.
- Avoid public leaderboards based on marks, punitive streak mechanics, or comparisons that expose another student's academic information.
- Generate actionable weekly reviews covering what improved, what remains weak, and how the next week's plan should change.

---

## 27. Expanded data models

Extend the database schema (§12) to support the additional capabilities. Add appropriate models or equivalent normalized structures for:

- Topic confidence history.
- Topic mastery evidence and calculation metadata.
- Prerequisite dependency validation.
- Revision schedules and recall attempts.
- Forgetting-risk assessments.
- Mistake notebook entries.
- Error categories and mistake review history.
- Student availability windows and exceptions.
- Configurable scheduling weights.
- Topic-priority calculation snapshots.
- Readiness estimates and supporting evidence.
- Preparation-risk events.
- Backlog recovery decisions.
- Short rescue sessions.
- Previous-year question source metadata.
- Mock-test attempts and timing records.
- Uploaded learning materials.
- Generated notes, flashcards, and question sets.
- Weekly progress summaries.
- Optional accountability-sharing permissions.

Requirements:

- Use timestamps and appropriate foreign keys to preserve history.
- Avoid storing redundant derived values without a clear reason. Where calculated values are persisted for performance or auditability, retain sufficient metadata to explain how they were produced.

---

## 28. Additional API endpoints

Add endpoints (extending §13) as appropriate for:

- Topic confidence updates.
- Topic mastery evidence and history.
- Prerequisite graph retrieval and validation.
- Revision schedule generation.
- Revision attempt submission.
- Mistake notebook listing and review.
- Availability management.
- Topic-priority explanations.
- Readiness estimates.
- Preparation-risk summaries.
- Short rescue-session generation.
- Previous-year question retrieval.
- Mock-test creation and submission.
- Learning-material uploads.
- Notes and flashcard generation.
- Weekly progress summaries.
- Optional accountability-sharing settings.

Follow the existing API conventions, authorization requirements, and validation rules.

---

## 29. Testing requirements for adaptive behavior

Add unit and integration tests that verify the adaptive features work correctly. At minimum, test that:

- High confidence combined with poor repeated performance triggers reassessment.
- Strong performance is not incorrectly downgraded solely because self-reported confidence is low.
- Insufficient evidence produces an uncertain or provisional estimate.
- Poor recall schedules appropriate revision.
- Repeated mistakes lead to targeted follow-up practice.
- Prerequisite relationships do not contain cycles.
- Weak prerequisites influence learning recommendations.
- Scheduling respects daily availability and exam dates.
- Topic priorities respond to mastery, weightage, and time remaining.
- Readiness estimates distinguish coverage from demonstrated mastery.
- Rescue sessions fit within the available time.
- Recovery planning does not silently exceed workload limits.
- Generated questions are not mislabeled as verified historical questions.
- Student-owned records remain inaccessible to other users.

Use deterministic test data and avoid relying on external APIs in unit tests. Document any assumptions or limitations in the implemented algorithms.

---

# Part C — Delivery

## Recommended implementation order

Don't build all these features at once. Prioritize in this order:

| Priority | Features |
| --- | --- |
| **P0 — Core MVP** | Syllabus tracker, understanding ratings, diagnostic assessment, exam countdown, availability-aware daily planner |
| **P1 — Adaptive engine** | Mastery calibration, dynamic rescheduling, topic prioritization, mistake notebook |
| **P2 — Learning intelligence** | Spaced revision, prerequisite graph, readiness estimates, backlog recovery |
| **P3 — AI enhancements** | YouTube discovery, notes-to-questions, flashcards, AI study companion |
| **P4 — Advanced exam tools** | Previous-year question analysis, timed mock tests, weekly insights, accountability sharing |

The specification covers several of these concepts in multiple sections. Treat the Part B additions as extensions to the existing requirements, not as instructions to create duplicate database models, endpoints, or screens.

See [CHECKLIST.md](CHECKLIST.md) for the build checklist.
