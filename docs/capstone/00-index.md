# Adaptive Study OS: Capstone project documentation

**Subject:** Artificial Intelligence (843), Class XII, session 2026-27
**Project:** Adaptive Study OS, a study planner that learns from your quiz history
**SDG:** 4, Quality Education (targets 4.1 and 4.4)
**Team:** Student A, Student B, Student C

> ✍️ TEAM TO FILL: Replace "Student A / B / C" with your real names, roll numbers, class and section, school name, and your teacher's name, here and in every other file. A find-and-replace for "Student A", "Student B" and "Student C" across `docs/capstone/` works.

This folder holds everything we submit for the capstone apart from the code itself. We followed the **CBSE-IBM AI Projects Cookbook** project guidelines (its 12 steps) for the logbook, and the **Data Science Methodology** from Unit 2 for the technical report.

## Document map

| File | What it is | Main owner |
|---|---|---|
| [00-index.md](00-index.md) | This page: map, marks, roles, checklist | Student C |
| [01-project-logbook.md](01-project-logbook.md) | The cookbook's 12 steps, from preparing to the video pitch | Everyone (Student C collates) |
| [02-data-science-methodology.md](02-data-science-methodology.md) | The 10 Data Science Methodology stages, mapped to what we built | Student C, with Student A for the numbers |
| [03-model-card.md](03-model-card.md) | A model card for our best classifier: data, metrics, fairness, limits, ethics | Student A |
| [04-ai-concepts-map.md](04-ai-concepts-map.md) | Every syllabus unit (U1–U8) mapped to where it appears in the project | Everyone |
| [05-video-script.md](05-video-script.md) | The exactly-3-minute video script, with timings and shots | Student C |
| [06-viva-prep.md](06-viva-prep.md) | About 40 likely viva questions with short answers, by owner | Everyone |
| [PLACEHOLDERS.md](PLACEHOLDERS.md) | Every `{{PLACEHOLDER}}` in these files and where its value comes from | Student A |

Model results in these files come from `backend/ml/artifacts/metrics.json` (filled in on 2026-10-17). If the models are retrained, update them using [PLACEHOLDERS.md](PLACEHOLDERS.md). Only `{{DEMO_PROBABILITY}}` and `{{TEACHER_NAME}}` are left for the team to fill.

## What the marks are for

Total: 100 marks, 50 theory and 50 practical. The project feeds 30 of the practical marks directly (capstone, documentation, video and viva) and helps with 10 more, because our notebooks double as the practical file.

| Component | Marks | What earns it |
|---|---|---|
| Capstone project | 15 | Working AI solution, SDG-aligned, built by the team |
| Project documentation | 6 | The cookbook's 12 steps ([01-project-logbook.md](01-project-logbook.md)) |
| Video | 4 | **Exactly 3 minutes**, fixed order ([05-video-script.md](05-video-script.md)) |
| Viva voce | 5 | Questions on the capstone and the practical file; every member must explain their part |
| Practical file | 10 | 6+ Python programs, 3+ Orange programs, 1 data story (our notebooks double as these) |
| Lab test | 10 | Individual Python and Orange skill; not affected by the project |

Capstone rules from the curriculum:

- groups of 3–5 students (we are 3);
- aligned with an SDG (we chose SDG 4);
- documented following the cookbook;
- either Python or Orange may be used (we used Python, and Orange for analysis).

## Team roles

Each of us owns one area deeply, so we can answer viva questions on it without help. The cookbook's role names are in the last column. In a small team, the cookbook says members can take more than one role.

| Member | Owns | Cookbook roles |
|---|---|---|
| **Student A** | Data, models, evaluation, Model Lab page (workstreams W1 + W2) | Data expert, prototype builder |
| **Student B** | "Ask my notes", generative AI, RAG, ethics of LLMs, the app demo (W3) | Information researcher, designer, project leader |
| **Student C** | Notebooks, Orange, data story, documentation, video (W4 + W5) | Tester, marketing/communications leader, video producer |

All three of us take part in user testing, and each of us writes our own individual reflection.

## Submission checklist

### Project and code

- [ ] The app runs from a clean checkout (follow `README.md`), with demo data loaded
- [ ] Models trained and `backend/ml/artifacts/metrics.json` + `model.joblib` present
- [ ] Model Lab page shows the metrics, confusion matrices, feature importance and fairness check
- [ ] The "chance you'll get the next question right" card shows a probability and its main reasons
- [ ] "Ask my notes" answers with page citations, and the "without notes" comparison works
- [ ] Synthetic data and AI-generated text are labelled everywhere they appear

### Documentation (this folder)

- [ ] `{{DEMO_PROBABILITY}}` and `{{TEACHER_NAME}}` filled in; metrics re-checked against `metrics.json` if the models were retrained ([PLACEHOLDERS.md](PLACEHOLDERS.md))
- [ ] Every `✍️ TEAM TO FILL` section filled in (search the folder for "TEAM TO FILL")
- [ ] Real names in place of Student A / B / C
- [ ] Screenshots added where the logbook asks for them
- [ ] Logbook, methodology report and model card proof-read by someone who didn't write them
- [ ] Video link (YouTube or Vimeo, with password if private) pasted into the logbook, step 12

### Practical file

- [ ] At least 6 Python programs, with code and output (from `notebooks/`)
- [ ] At least 3 Orange programs, with screenshots of every step and the output
- [ ] At least 1 data story using all the steps of data storytelling (Freytag's pyramid)
- [ ] Printed or bound the way our teacher wants

### Video

- [ ] Script rehearsed and timed ([05-video-script.md](05-video-script.md))
- [ ] Recorded and edited to **exactly 3:00**
- [ ] Order: problem → SDG → AI concepts → working → conclusion → thanks to teacher
- [ ] Uploaded, link tested from a different device

### Things only we can do (no one can do these for us)

- [ ] Interview 3–5 classmates and build the empathy map (logbook step 4)
- [ ] Run user tests with 3–5 classmates and record their feedback (logbook step 9)
- [ ] Get written consent before using any real classmate data (logbook step 7)
- [ ] Build the Orange workflows ourselves in the Orange GUI and paste screenshots into the practical file (the guides help, but the lab test checks *our* skill)
- [ ] Write meeting minutes after every meeting (logbook step 2)
- [ ] Each write our own individual reflection (logbook step 11)
- [ ] Record and edit the video
- [ ] Each read and understand our own workstream before the viva ([06-viva-prep.md](06-viva-prep.md))
- [ ] Ask our teacher whether consented real data is expected, or whether clearly labelled synthetic data is fine

> ✍️ TEAM TO FILL: Submission date: ____  Viva date: ____  Video deadline: ____  (Ask your teacher. These decide how much time is left for testing and refinements.)
