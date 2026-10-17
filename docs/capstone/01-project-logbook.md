# Project logbook: Adaptive Study OS

This logbook follows the 12 steps of the project guidelines in the **CBSE-IBM AI Projects Cookbook**. Where something can only come from us (interviews, meetings, testing, reflections), there is a fill-in box like this:

> ✍️ TEAM TO FILL: what to write goes here.

We have not made up any interview answers, test results or quotes. Every box like that has to be filled with what really happened.

**Team:** Student A, Student B, Student C
**Teacher:** ✍️ TEAM TO FILL (name)
**School:** ✍️ TEAM TO FILL

---

## Step 1: Prepare for the project

The cookbook asks us to find a local issue in our school or community that AI could help with.

**The issue we picked:** students in our school waste a lot of their revision time before the board exams. Many students revise in the order of the textbook, or re-read the chapters they already like, because that feels productive. The topics they are actually weak at get pushed to the end, and then there's no time left for them.

A common pattern: a timetable is made by dividing the chapters over the days left. It's based on the number of chapters, not on what the student actually knows, and when a day is missed there's no clear way to decide which topics to drop.

Why it matters:

- Board exam marks affect college admissions, so revision time is precious.
- Most students can't afford a personal tutor to tell them what to revise next.
- "I think I know this" is often wrong. Feeling confident and actually being able to answer questions are not the same thing.

> ✍️ TEAM TO FILL: Add 2–3 sentences in your own words about when you personally noticed this problem (a real exam, a real week). Keep it honest; it's fine if it's a small story. The video's opening line (segment 1 of the script) should use this same story.

---

## Step 2: Form a team

### Getting to know each other

The cookbook asks each member what they love doing, what they're good at, what they'd like to get better at, and what they know and think about AI.

| | Student A | Student B | Student C |
|---|---|---|---|
| Loves doing | ✍️ | ✍️ | ✍️ |
| Good at | ✍️ | ✍️ | ✍️ |
| Wants to get better at | ✍️ | ✍️ | ✍️ |
| Knew / thought about AI at the start | ✍️ | ✍️ | ✍️ |

> ✍️ TEAM TO FILL: Fill in the table above, one or two short phrases per cell. Write what you really thought about AI at the start, even if it was "I thought ChatGPT was all of AI".

### Roles

We are a team of three, so each of us has more than one cookbook role. Each of us owns one area deeply so we can explain it in the viva.

| Member | Owns | Cookbook roles |
|---|---|---|
| **Student A** | Data, the synthetic student simulator, the trained models and their evaluation, the Model Lab page | Data expert, prototype builder |
| **Student B** | "Ask my notes" (retrieval-augmented answers), generative AI and its ethics, the app demo | Information researcher, designer, project leader |
| **Student C** | Python notebooks, Orange workflows, the data story, this documentation, the video | Tester, marketing/communications leader, video producer |

What the roles mean (from the cookbook):

- **Project leader:** schedules tasks, makes sure they're done on time, talks to the teacher, sorts out team issues.
- **Data expert:** decides what data is needed, collects it, makes sure it's ethically sourced and free of unfair bias, works with the prototype builder to train the model.
- **Information researcher:** collects the team's questions, finds reliable sources, writes up the answers.
- **Designer:** plans the user flow and the screens.
- **Prototype builder:** trains the model with the data expert and builds the prototype.
- **Tester:** tests with users, gets feedback and sign-off, makes the action plan for fixes.
- **Marketing/communications leader:** puts the logbook together and writes the video content.
- **Video producer:** films and edits the video.

### Project plan

The cookbook suggests start and end dates for each phase.

| Phase | Owner | Start | End | Done? |
|---|---|---|---|---|
| Background reading on AI and tools | All | ✍️ | ✍️ | ☐ |
| Forming the team | All | ✍️ | ✍️ | ☐ |
| Defining the problem | Student B | ✍️ | ✍️ | ☐ |
| Understanding users (interviews, empathy map) | All | ✍️ | ✍️ | ☐ |
| Brainstorming the solution | All | ✍️ | ✍️ | ☐ |
| Designing the solution | Student B | ✍️ | ✍️ | ☐ |
| Collecting and preparing data | Student A | ✍️ | ✍️ | ☐ |
| Training the models | Student A | ✍️ | ✍️ | ☐ |
| Building the prototype | Students A and B | ✍️ | ✍️ | ☐ |
| Testing with users | Student C (all help) | ✍️ | ✍️ | ☐ |
| Refining the prototype | All | ✍️ | ✍️ | ☐ |
| Notebooks, Orange and data story | Student C | ✍️ | ✍️ | ☐ |
| Video, logbook and final submission | Student C | ✍️ | ✍️ | ☐ |

> ✍️ TEAM TO FILL: Put in real dates. If a phase ran late, keep the original date and add the real one; that's useful for the team reflection.

### Communication plan

> ✍️ TEAM TO FILL: Answer the cookbook's four questions in one line each:
> - Do we meet face-to-face, online, or both? (for example: "in the lab during the AI period, plus a video call on Sundays")
> - How often do we share progress?
> - Who sets up the shared documents and checks everyone is contributing? (suggested: Student B, as project leader)
> - What tools do we use? (for example: a group chat, a shared drive, GitHub for the code)

### Meeting minutes log

The cookbook asks us to log every meeting: the date, who attended, who was invited but couldn't come, the purpose, what was discussed, and what needs to be done next.

| # | Date | Attended | Invited, couldn't attend | Purpose | What we discussed | Action items (who, by when) |
|---|---|---|---|---|---|---|
| 1 | ✍️ | ✍️ | ✍️ | ✍️ | ✍️ | ✍️ |
| 2 | | | | | | |
| 3 | | | | | | |
| 4 | | | | | | |
| 5 | | | | | | |

> ✍️ TEAM TO FILL: Add a row after **every** meeting, on the same day. Short notes are fine. Aim for at least 6–8 meetings across the project. Don't write these from memory at the end; examiners can tell.

---

## Step 3: Define the problem

### The issues we considered

> ✍️ TEAM TO FILL: List the 4–6 local issues you discussed before choosing this one (for example: canteen food waste, students not knowing which topics to revise, library books going missing), grouped the way you grouped them. Say which one you voted for and roughly how the vote went.

The cookbook's discussion questions, answered for the issue we chose:

- **Does it matter to us?** Yes. We're in Class 12 ourselves, with boards coming.
- **Why solve it?** Because students spend hours revising and still get surprised in the exam by topics they thought they knew.
- **Likely solutions?** A better timetable, a tutor, practice tests, or a tool that measures what you know and plans around it.
- **Impact on the community?** Better use of the same study hours, for any student, without paying for tutoring.
- **Have others solved it?** Partly. School timetables and planner apps schedule by chapter count, not by what you know. Flashcard apps use spaced repetition but don't plan around exam dates and marks. Tutors do this well but cost money. We didn't find a free tool that combines a measured knowledge estimate with an exam-date planner and explains its choices.
- **Does it need AI?** See below.

> ✍️ TEAM TO FILL: Add any existing tools or apps your classmates actually use (from the interviews in step 4) and what they said is missing.

### Problem statement

Using the cookbook template, *"How can we help ___ find a way to ___ so that they can ___"*:

> **How can we help Class 11–12 students preparing for board exams find a way to spend limited study time on the topics they actually don't know yet, so that they can raise their measured topic mastery before the exam rather than re-studying what they already know?**

The last part is measurable, which the cookbook asks for: the app measures topic mastery from graded quiz answers, so we can see whether it goes up.

### Is AI a good fit?

The cookbook says AI may be a good fit if the solution needs one of four things: image recognition, natural interaction, **finding patterns in large amounts of data to reason or make decisions (recommender systems)**, or smart sensors.

Our solution fits the third one:

- **Pattern-finding in data:** whether a student will get the next question right depends on several things together: how hard the question is, how they did before on that topic, how long ago they practised, how confident they said they were, and how long they took. A trained model can learn how these combine from thousands of past answers. A hand-written rule can't easily weigh all of them.
- **Recommender:** the planner uses the prediction to recommend which topics to study next.
- **Natural interaction (second feature):** "Ask my notes" lets a student type a question in plain English and get an answer from their own uploaded notes, using a large language model.

The AI question we're answering: **can a model trained on quiz history predict whether a student will answer the next question on a topic correctly, better than the hand-written formula the app already uses?**

The app already had a rule-based formula for mastery. We keep it as the **baseline**, so we can show with real metrics whether the trained model is actually better. If it isn't, we'd say so.

---

## Step 4: Understand your users

### Who are our users?

Answering the cookbook's questions:

- **Who is the hero of the story?** A Class 11 or 12 student preparing for board exams, often also preparing for an entrance exam, with limited hours each day.
- **What's their struggle?** They don't know which topics to spend time on, and their own sense of "I know this" isn't always reliable.
- **What problems do they face?** Too many chapters, too little time, plans that fall apart after one missed day, and no quick way to check what they really know.
- **One idea to solve it:** a planner that measures what you can actually do through short quizzes, predicts where you'll slip up, and plans your days around that.
- **How would it improve their experience?** Less guessing, less re-studying of comfortable topics, and a plan that adjusts itself when they miss a day.

> ✍️ TEAM TO FILL: After the interviews, check whether these answers are still true. Change them if your classmates said something different. That's the point of interviewing.

### Interview question guide

We adapted the cookbook's interview questions for students. Ask open-ended questions, listen to the stories, and don't pitch our app during the interview.

**Before you start:** say who you are, that it's for our AI project, that it takes about 10 minutes, that they can skip any question, and that we won't write down their name. Ask if it's OK to take notes.

1. **Their story:** Tell me about how you revised for your last big exam. Walk me through a normal revision day.
2. **What they do, think and feel:** How do you decide what to study on a given day? How do you feel when you sit down to revise?
3. **Highs and lows:** When did revision go really well? When did it go badly? What happened?
4. **Who they work with:** Do you study alone or with friends? Do you use a tutor, coaching notes, YouTube, apps?
5. **Who they rely on, and who relies on them:** Who helps you decide what to study? Does anyone check your progress (parents, teachers)?
6. **What's expected of them:** What marks are you aiming for? What do your parents or teachers expect?
7. **Their needs:** If you had a helper for revision, what's the one thing you'd want it to do?
8. **What problem they're solving:** What's the hardest part of revising for boards?
9. **How they define success:** How do you know a topic is "done"? How would you know your revision went well?
10. **Self-knowledge:** Has a topic ever surprised you in a test, one you were sure you knew? What happened?
11. **Plans:** Do you make a timetable? What happens when you miss a day?
12. **Notes:** Where are your notes (notebook, PDFs, phone photos)? How do you find something in them when you need it?
13. **AI tools:** Have you used ChatGPT, Gemini or similar for studying? Did you trust the answers? Did it ever get something wrong?

**At the end:** thank them, and ask if they'd be willing to test the app later (step 9).

### Interview notes

> ✍️ TEAM TO FILL: Interview **3–5 classmates** (more is better; try to include students who find studies easy and students who find them hard, and different streams if possible). For each one, write:
> - an ID (Interviewee 1, 2, 3…), **not** their name;
> - class and stream (for example "Class 12, Science");
> - 4–8 bullet points of what they said, in their words where possible, and what you noticed;
> - who interviewed them and on what date.

| Interviewee | Class / stream | Interviewed by | Date | Key points |
|---|---|---|---|---|
| 1 | ✍️ | ✍️ | ✍️ | ✍️ |
| 2 | | | | |
| 3 | | | | |
| 4 | | | | |
| 5 | | | | |

### Empathy map

The cookbook asks us to pick a scenario and a user, write the persona's name in the middle, and put our observations in the four sections. We can make more than one map for different kinds of users.

> ✍️ TEAM TO FILL: Build the map **only from the interview notes above**. Give the persona a made-up first name (not a real classmate's). Write 3–5 sticky-note-style points per quadrant. Then show the map to one or two of the people you interviewed and ask "is this right?", as the cookbook suggests, and note any corrections.

**Scenario:** ✍️ (for example: "Three weeks before the pre-boards, deciding what to revise tonight")

| **Says** (things they said out loud) | **Thinks** (what they think but might not say) |
|---|---|
| ✍️ | ✍️ |
| | |
| | |

<p align="center"><b>Persona: ✍️ (name, class, stream)</b></p>

| **Does** (what they actually do) | **Feels** (worries, frustrations, what excites them) |
|---|---|
| ✍️ | ✍️ |
| | |
| | |

**Checked with users:** ✍️ (who, and what they corrected)

### Refined problem statement

The cookbook asks us to restate the problem as *"[users] are experiencing issues with [problem] today because of [cause]"*.

Our draft, before interviews:

> Class 11–12 students preparing for board exams are experiencing issues with **deciding what to revise each day** today because of **plans that are based on chapter counts and on how confident they feel, not on what they can actually answer**.

> ✍️ TEAM TO FILL: After the interviews and empathy map, rewrite this in the same format, using what your users actually said. If the cause turned out to be different (for example "no time to make a plan at all"), say so, and check whether the solution still fits.

---

## Step 5: Brainstorm the solution

The cookbook's challenge question: **How might we use the power of machine learning to help people increase their knowledge or improve their skills?**

### Ideas

> ✍️ TEAM TO FILL: The cookbook says each person writes ideas alone for 5 minutes first, then you combine and group them. Note how many ideas each person came up with, and add any that aren't in the table below.

These are the ideas we grouped together. Value and ease are scored 1 (low / hard) to 5 (high / easy).

| # | Idea | Value to user | Ease for us | Notes |
|---|---|---|---|---|
| 1 | **A model that predicts whether you'll get the next question on a topic right**, used to decide what to study next | 5 | 4 | Uses quiz data the app already collects; we can measure it against the existing formula |
| 2 | **"Ask my notes"**: ask a question and get an answer from your own uploaded notes, with page numbers | 4 | 3 | Needs retrieval plus a language model; must avoid made-up answers |
| 3 | A general doubt-solving chatbot (no notes) | 3 | 5 | Easy, but it can make things up with no way to check |
| 4 | Read handwritten notes from a photo and check which key terms you covered | 4 | 2 | Computer vision; handwriting is hard to read reliably |
| 5 | Group students into study-habit types ("steady", "last-minute") | 2 | 3 | Risk of labelling people; clustering isn't in our syllabus |
| 6 | Predict how many minutes a topic will take you | 3 | 2 | Needs lots of real timing data we don't have |
| 7 | Predict your board exam score | 2 | 2 | Unreliable and stressful; the app deliberately never shows a pass probability |
| 8 | Rank YouTube videos by how much they actually help | 4 | 1 | We'd need data on learning after each video, which we don't have |

### Priority grid

The cookbook's grid plots **value to the user** (low to high) against **ease of development** (easy to hard). Focus on high value and easy; avoid low value and hard ("not a good thing to do").

| | **Easy to build** | **Hard to build** |
|---|---|---|
| **High value** | **1. Next-question predictor** (chosen)<br>**2. Ask my notes** (chosen) | 4. Handwritten notes (stretch goal)<br>8. Rank videos by learning |
| **Low value** | 3. General chatbot | 5. Study-habit groups<br>6. Study-time predictor<br>7. Exam-score predictor (not a good thing to do) |

### Votes

> ✍️ TEAM TO FILL: The cookbook gives each person 2–3 votes. Record who voted for what, and **one sentence from each person on why**. The cookbook says the reasons matter more than the votes.

| Member | Votes | Reason |
|---|---|---|
| Student A | ✍️ | ✍️ |
| Student B | ✍️ | ✍️ |
| Student C | ✍️ | ✍️ |

### The idea we chose

Our AI solution helps a Class 11–12 student decide what to revise. We train a machine learning model on quiz history to predict the chance they'll get the next question on each topic right. We compare it with the app's existing formula using proper metrics, and the planner uses the prediction (with its reasons shown) to prioritise topics. As a second feature, "Ask my notes" answers questions from the student's own notes, citing the page, so the student can check every answer.

---

## Step 6: Design your solution

This is what a student does in the app, step by step. These are the app's screens (the menu names are in brackets). Steps 5, 7 and 8 are the AI features we added for this project.

1. **Sign up and set up (Get started).** The student enters what they're preparing for, their syllabus (subjects, chapters, topics, or the sample syllabus), their exam dates, how many hours they can study on weekdays and weekends, and a quick self-check of how well they think they know each topic (1–5).
2. **Take a short diagnostic (Diagnostics).** They answer questions on each topic. For each answer they can say how sure they are. The app records whether each answer was right, how long it took, and the confidence.
3. **See the plan (Plan, Dashboard).** The app builds a day-wise plan that never goes over the hours they gave. Each task says why it's there.
4. **Study (Learn, Revision, Mistakes).** They watch a suggested video, do the quizzes, revise topics that are due, and review mistakes. Every graded answer becomes new evidence.
5. **See the prediction.** For each topic, a card shows **"chance you'll get the next question right"** as a percentage, with the main reasons (for example: "you got 2 of the last 6 right" or "you haven't practised this for 12 days"). It is advice, and it's labelled as a prediction.
6. **Plan adapts.** When a quiz changes their mastery a lot, or they skip a day, the plan regenerates from tomorrow, and shows "what changed and why".
7. **Ask my notes.** They upload their notes on the Materials page (PDF, text or Markdown) and type a question. The app finds the most relevant passages and Claude writes an answer **citing the pages**. A side-by-side panel shows what the model says *without* the notes, to show why grounding matters.
8. **Look under the hood (Model Lab).** Anyone curious (or an examiner) can open the Model Lab page to see how the models were trained and how they compare: metrics, confusion matrices, which features matter most, and whether the model works equally well for weak, average and strong students.

### Storyboard

> ✍️ TEAM TO FILL: Draw a 6-panel storyboard (hand-drawn and photographed is fine) of one student using the app over one week: setting up, taking the diagnostic, seeing the plan, studying, seeing the prediction change, and asking a question about their notes. Paste the image here.

---

## Step 7: Identify and collect data

### What data and what labels

- **Type of data:** numbers in a table. One row is one graded answer to one question.
- **Label (what the model predicts):** `correct`, which is 1 if the answer was right and 0 if it was wrong.
- **Features (what the model uses to predict):** question difficulty (1–3), how many times the student has answered this topic before, their accuracy on this topic before, the app's existing mastery estimate, days since they last practised the topic, their self-rating (1–5), their confidence in the answer, and the time they spent.
- **Rule against cheating (leakage):** every feature is calculated only from the student's history **before** that answer. Otherwise the model could "see" the answer it's supposed to predict.

The full column list is in [02-data-science-methodology.md](02-data-science-methodology.md#3-data-requirements).

### Where the data comes from

We didn't have thousands of real quiz answers, and we didn't want to collect them from classmates without a proper process. So we used two sources:

1. **A synthetic student simulator (our main data).** We wrote a program that creates pretend students. Each one has a hidden "true ability" for each topic. When a pretend student answers a question, the chance of getting it right depends on their ability and the question's difficulty (the idea behind *item response theory*). Because we made the students, we know the ground truth, so we can check whether a model has learned something real.
   - **Labelled as synthetic:** every row has `source = synthetic`, and the Model Lab page and every chart say "synthetic data".
   - **Size:** {{DATASET_ROWS}} answers from {{DATASET_STUDENTS}} simulated students ({{SYNTHETIC_ROWS}} synthetic rows).
2. **Real data from classmates (optional, only with consent).** If our teacher agrees, a few classmates can use the app and let us include their quiz answers. Rows from them are marked `source = real`. Real rows used: {{REAL_ROWS}}.

> ✍️ TEAM TO FILL: Ask your teacher whether consented real data is expected or whether clearly labelled synthetic data is fine. Write their answer here, with the date. If you do collect real data, record how many classmates agreed, and keep the signed consent slips (don't paste them here; just say where they're kept).

### Consent for real data

If we use real classmate data, each person signs a slip like this before we use any of it:

> I agree that my quiz answers from Adaptive Study OS can be used, without my name, to train and test the models in [team names]'s AI capstone project. I understand that:
> - my name, email and anything else that identifies me will be removed;
> - only the team will see the data, and it will be deleted after the project is marked;
> - I can say no, or change my mind at any time before submission, and my data will be removed.
>
> Name: ________  Signature: ________  Date: ________

### Ethics and privacy

The cookbook asks: will collecting data harm anyone, will it put their privacy or reputation at risk, and how will we protect it?

- **Harm:** the synthetic data is about pretend students, so nobody can be harmed by it. For real data, a bad quiz score is personal. We don't show anyone's results to anyone else; the app has no leaderboards or comparisons with other students.
- **De-identifying:** the dataset keeps no names, emails, school, or account IDs. Synthetic students are `S0001`, `S0002`… Real students get a *salted hash* of their account ID: a scrambled code that can't be turned back into who they are. Free-text fields like mistake notes aren't in the training data.
- **Who can see it:** only the team. Real data is deleted after marking.
- **Already in the app:** passwords are hashed with Argon2id, sessions are stored only as hashes, and one student's records can never be opened by another account. Sharing progress is off by default.

### Data quality questions from the cookbook

- **Is the data accurate and recent?** The synthetic data is accurate by design (we control it) but it isn't *real*: real students are messier. That's the biggest limitation of the project, and we say it in the model card.
- **Is the sample representative?** The simulator creates students across a range of abilities, from weak to strong, so each group is represented. It can't represent things it doesn't simulate, like a student guessing, being tired, or cheating.
- **Which features must be removed for privacy?** Names, emails, account IDs, and free text. `true_ability` is removed from the model's inputs too, because a real app could never know it.
- **Are we avoiding unfair bias?** We run a **fairness check**: we measure the model's accuracy and F1 score separately for weak, average and strong students. If it works much worse for weak students, it would give them worse advice, which is exactly the students who need it most.

| Student group | Answers (n) | Accuracy | F1 |
|---|---|---|---|
| Weak students | {{FAIR_WEAK_N}} | {{FAIR_WEAK_ACCURACY}} | {{FAIR_WEAK_F1}} |
| Average | {{FAIR_AVERAGE_N}} | {{FAIR_AVERAGE_ACCURACY}} | {{FAIR_AVERAGE_F1}} |
| Strong students | {{FAIR_STRONG_N}} | {{FAIR_STRONG_ACCURACY}} | {{FAIR_STRONG_F1}} |

> ✍️ TEAM TO FILL: After the numbers are in, write 2–3 sentences: is there a big gap between groups? Which group is it worst for? Why might that be? (Hint: if weak students get few answers right, the model sees fewer examples of them being right.)

---

## Step 8: Build your prototype

### How it works

```
Student's browser ──► Next.js website ──► FastAPI backend (Python) ──► PostgreSQL database
                                                │
                                                ├─► Rule-based engine (baseline): mastery formula, planner
                                                ├─► Trained classifier (model.joblib): chance of next answer right
                                                └─► Ask my notes: BM25 retrieval over note chunks ──► Claude (Anthropic API)
```

1. **Data:** the simulator writes `backend/ml/data/responses.csv`.
2. **Training:** a Python script trains three models and the baseline on the same data, evaluates them, and writes `backend/ml/artifacts/metrics.json`. The best model is saved as `backend/ml/artifacts/model.joblib`.
3. **Prediction:** when a student opens a topic, the backend builds the same features from their real history and asks the saved model for a probability. If there is no trained model, it falls back to the baseline formula and says so.
4. **Decision and action:** the planner uses the prediction to help prioritise topics. **The model only advises.** The rule-based planner stays in charge and stays the fallback, so a bad prediction can't break someone's plan.
5. **Ask my notes:** notes are split into small chunks. When the student asks a question, BM25 (a keyword-matching search method) finds the most relevant chunks. Those chunks, with their page numbers, go to Claude with instructions to answer **only** from them and to cite pages. If the notes don't contain the answer, it should say so.

### The models we compared

| Model | What it is, in one line |
|---|---|
| Baseline formula | The app's existing hand-written mastery estimate (a weighted Beta-Bernoulli average of past answers, with recent answers counting more), turned into a yes/no prediction |
| Logistic regression | Learns a weight for each feature and turns the weighted sum into a probability with the sigmoid function |
| Decision tree | Learns a flowchart of yes/no questions about the features |
| Neural network (MLP) | A small multi-layer perceptron: layers of neurons with activation functions, trained by backpropagation |

Best model: **{{BEST_MODEL_NAME}}** with F1 = {{BEST_F1}}, against the baseline's F1 = {{BASELINE_F1}}. Full results are in [02-data-science-methodology.md](02-data-science-methodology.md#8-evaluation).

### Tools we used

| Tool | What we used it for |
|---|---|
| **Python** | All the data, models and backend code |
| **pandas, NumPy** | Building and cleaning the dataset, handling missing values |
| **scikit-learn** | Logistic regression, decision tree, MLP neural network, train-test split, cross-validation, metrics |
| **joblib** | Saving the trained model so the website can load it |
| **Matplotlib, Jupyter notebooks** | Exploring the data and drawing charts for the practical file and data story |
| **Orange Data Mining** | Rebuilding the classifier with widgets, confusion matrix, word cloud |
| **FastAPI** | The backend web API in Python |
| **Next.js (TypeScript)** | The website students use |
| **PostgreSQL** | The database |
| **BM25 retrieval** | Finding the right passages in a student's notes |
| **Claude, via the Anthropic API** | Generative features: answering questions from notes, generating practice questions and revision packs from uploaded material |
| **Git / GitHub** | Working on the code together |

The cookbook lists beginner tools such as Machine Learning for Kids and Teachable Machine. We used Python and scikit-learn instead because our data is a table of numbers, not images or sounds, and because the curriculum allows Python for the capstone.

### Screens

> ✍️ TEAM TO FILL: Paste screenshots of: the plan, a diagnostic question with "How sure are you?", the topic card with "chance you'll get the next question right" and its reasons, the Model Lab page (metrics table, confusion matrix, feature importance, fairness check), and Ask my notes (an answer with page citations, next to the "without notes" answer). Add a one-line caption under each.

---

## Step 9: Test your prototype

The cookbook asks three things: how well does the prototype solve the user's problem, what must change now, and what can improve later.

### Test plan

- **Who:** 3–5 classmates in Class 11 or 12, including at least one who finds studies hard and one who finds them easy. Ideally some of the people we interviewed, plus someone new.
- **Why them:** they are the real users, and a mix of abilities checks whether the app works for everyone (the same reason we did the fairness check).
- **Setup:** a laptop with the app running and the demo account or a fresh account. One of us gives them the starting instructions; another takes notes.
- **Tasks we give them:** (1) set up a profile with two subjects; (2) take the diagnostic; (3) find out what the app wants you to study tomorrow and why; (4) find the chance you'll get the next question right on one topic, and explain why it's that number; (5) upload a page of notes and ask a question about it.
- **Rules (from the cookbook):** give only basic instructions and let them explore; let them make mistakes and don't correct them straight away; write down every question they ask.

> ✍️ TEAM TO FILL: Write who you actually tested with (IDs like Tester 1, Tester 2, not names; class and stream), the dates, and whether they're representative. If you tested fewer than 3 people, say why.

### Observation sheet

> ✍️ TEAM TO FILL: One row per tester per task. Write what they actually did, not what you hoped. Note where they got stuck, how long it took, and any questions they asked.

| Tester | Task | What they did | Where they got stuck | Questions they asked | Observer |
|---|---|---|---|---|---|
| 1 | ✍️ | ✍️ | ✍️ | ✍️ | ✍️ |
| | | | | | |
| | | | | | |

### Feedback form

We give this to each tester right after the session. Questions 1–5 are the cookbook's.

**Adaptive Study OS: tester feedback** (no name needed)

Class and stream: ____  Date: ____

1. What were you thinking as you used this tool?
2. How did this solution make you feel?
3. What confused you?
4. What surprised you?
5. What do you wish the tool would do? Why?
6. The app said you had a ____% chance of getting the next question right on a topic. Did that feel about right? (Too high / About right / Too low / Not sure)
7. Did the reasons shown next to the prediction make sense to you? (Yes / Partly / No) What would make them clearer?
8. When you asked a question about your notes, did the answer match your notes? Did you check the page it cited?
9. Would you trust this app to decide what you study tomorrow? (Yes / With changes / No) Why?
10. On a scale of 1 to 5, how useful would this be in the month before boards?
11. Anything else?

### Feedback summary

> ✍️ TEAM TO FILL: Summarise the forms: count the answers to the multiple-choice questions (6, 7, 9, 10), and pick out the 3–5 most common points from the open questions. Only quote testers if they agreed to be quoted, and don't put their names.

### Refinements

> ✍️ TEAM TO FILL: List what you changed because of testing, and what you're leaving for later. Then test again after the changes, as the cookbook says, and note whether it helped.

| Feedback | Change now or later? | What we changed | Did re-testing confirm it helped? |
|---|---|---|---|
| ✍️ | ✍️ | ✍️ | ✍️ |
| | | | |

**User sign-off:** ✍️ (the cookbook's tester role gets sign-off from users once the minimum requirements are met: who signed off, and on what date)

---

## Step 10: Reflect as a team

> ✍️ TEAM TO FILL: Write this together, about half a page. Use the cookbook's prompts:
> - How did we actively work with each other? Give one real example of good teamwork and one time something went wrong and how we fixed it.
> - How did we work with our users and stakeholders (classmates, our teacher)? What did they change about our project?
> - Did we stick to the project plan in step 2? What took longer than expected, and why?
> - What would we do differently if we started again?
>
> You can point to the meeting minutes log (step 2) as evidence.

---

## Step 11: Reflect individually

The cookbook suggests asking yourself **what surprised you** during the project. Each of us writes our own, about half a page, in our own words. Don't copy each other's.

### Student A

> ✍️ TEAM TO FILL (Student A only):
> - What surprised me during the project? (List a few things.)
> - What did I learn about AI that I didn't know before? (For example, about metrics, overfitting, or synthetic data.)
> - What did I learn about the problem of revising for exams, in our school or community?
> - What was the hardest part of my role (data expert, prototype builder), and how did I deal with it?
> - What skill do I want to keep building after this project?

### Student B

> ✍️ TEAM TO FILL (Student B only):
> - What surprised me during the project?
> - What did I learn about AI that I didn't know before? (For example, about how LLMs make things up, and how retrieval helps.)
> - What did I learn about the problem of revising for exams, in our school or community?
> - What was the hardest part of my role (project leader, designer, information researcher), and how did I deal with it?
> - What skill do I want to keep building after this project?

### Student C

> ✍️ TEAM TO FILL (Student C only):
> - What surprised me during the project?
> - What did I learn about AI that I didn't know before? (For example, from Orange, the notebooks, or user testing.)
> - What did I learn about the problem of revising for exams, in our school or community?
> - What was the hardest part of my role (tester, communications leader, video producer), and how did I deal with it?
> - What skill do I want to keep building after this project?

---

## Step 12: Create a video pitch

The full script, with timings and shots, is in [05-video-script.md](05-video-script.md). The curriculum says the video must be **exactly 3 minutes** and cover, in this order: the problem statement, the SDG, the AI concepts and algorithms used, the working of the project, a conclusion, and an acknowledgement to the teacher.

The cookbook also asks the pitch to introduce the team and why the issue matters to us, show evidence of user testing, show how we acted ethically, and talk about the plan ahead. We fit these into the required order (see the script).

### SDG alignment

**SDG 4: Quality Education.** *Ensure inclusive and equitable quality education and promote lifelong learning opportunities for all.*

- **Target 4.1** (all children complete free, equitable and quality primary and secondary education leading to relevant and effective learning outcomes): our app helps secondary students turn the same study hours into better *measured* learning, by spending them on what they don't know yet.
- **Target 4.4** (more young people with relevant skills): the app shows students how to plan with evidence, and "Ask my notes" helps them use their own material instead of relying on answers they can't check. Building it also taught us real AI skills.
- **Why it fits "equitable":** students who can afford a tutor already get personal guidance on what to revise. Our app tries to give some of that to any student with a browser, for free.

### Plan ahead

If we continued this project, we would:

- collect consented real data from more students and retrain, because real students behave differently from simulated ones;
- check the fairness results again on real data;
- read handwritten notes from photos (our stretch goal);
- test with students from other schools and streams.

> ✍️ TEAM TO FILL: Add anything from user testing that you'd build next.

### Video link

> ✍️ TEAM TO FILL: Upload the video to YouTube or Vimeo (the cookbook's instruction) and paste the link here. If it's private or unlisted, include the password if there is one. Check the link works from someone else's phone.

**Video URL:** ✍️
**Password (if any):** ✍️
**Length:** 3:00 (check the exact length in the upload page)
