# Video script: exactly 3:00

The curriculum says the video must be **exactly 3 minutes** and must cover, in this order:

1. the problem statement;
2. the SDG the project is aligned to;
3. the AI concepts, domains and algorithms used;
4. the working of the project;
5. a conclusion;
6. an acknowledgement to the teacher.

We speak at about **140 words a minute**, which is calm and clear. That gives a budget of about 420 words for 3 minutes. The script uses fewer, because the demo needs pauses while things load and the viewer needs a moment to read the screen.

| Time | Length | Segment (required order) | Speaker | Word budget | Words in script |
|---|---|---|---|---|---|
| 0:00–0:25 | 25 s | 1. Problem statement (and who we are) | Student B | ≈ 58 | 58 |
| 0:25–0:40 | 15 s | 2. SDG 4 alignment | Student B | ≈ 35 | 32 |
| 0:40–1:30 | 50 s | 3. AI concepts used | Student A | ≈ 117 | 112 |
| 1:30–2:30 | 60 s | 4. Working of the project: live demo | Student C | ≈ 140 (less, for pauses) | 111 |
| 2:30–2:50 | 20 s | 5. Conclusion and future work | Student C | ≈ 47 | 38 |
| 2:50–3:00 | 10 s | 6. Acknowledgement to the teacher | All | ≈ 23 | 18 |
| | **3:00** | | | **≈ 420** | **369** |

The word counts treat each placeholder as the 2–3 words it will be when spoken ("zero point eight one"). Real names may be longer than "Student A", so re-time segment 1 once they're in. Placeholders like `{{BEST_F1}}` are filled from `metrics.json` (see [PLACEHOLDERS.md](PLACEHOLDERS.md)). Read numbers aloud simply: "zero point eight one", or "eighty-one percent" if the Model Lab shows percentages. Use whichever matches the screen.

---

## Segment 1 — Problem statement (0:00–0:25) · Student B

**On screen:** Student B to camera, or all three together for the first line. Then a quick shot of a crossed-out paper timetable, then the problem statement as on-screen text.

<!-- say -->
We're Student A, Student B and Student C from Class 12. Before our Class 11 finals, we each made a revision timetable, and every one fell apart. We kept re-reading chapters we liked and ran out of time for the rest. We asked: how can we help students spend limited study time on what they don't know yet?
<!-- /say -->

**On-screen text (no need to read it all aloud):** *How can we help Class 11–12 students preparing for board exams spend limited study time on the topics they don't know yet, so they can raise their measured mastery before the exam?*

> ✍️ TEAM TO FILL: The timetable story is a **draft**. Only keep it if it's true for you; otherwise replace it with your own real experience from logbook step 1, or with something your classmates said often in the interviews (step 4). Keep it to the same length, and don't invent a quote.

## Segment 2 — SDG alignment (0:25–0:40) · Student B

**On screen:** the SDG 4 icon (use the official UN icon, and credit it in the description), then text: "Target 4.1: effective learning outcomes · Target 4.4: relevant skills".

<!-- say -->
This links to Sustainable Development Goal 4, Quality Education: target 4.1, effective learning outcomes, and 4.4, relevant skills. Tutors do this for students who can afford them. Our app does it free.
<!-- /say -->

## Segment 3 — AI concepts used (0:40–1:30) · Student A

**On screen:** a simple slide or animation for each idea as it's mentioned: (1) "baseline formula" vs "trained models"; (2) a small table of rows labelled **SYNTHETIC**; (3) icons for logistic regression, decision tree, neural network (a few circles joined by lines); (4) "split by student · 5-fold cross-validation"; (5) a bar chart of F1 for all four models from the Model Lab page; (6) two boxes: "Discriminative: right or wrong?" and "Generative: writes new text".

<!-- say -->
Our app already had a hand-written formula for mastery, so we kept it as the baseline. We built a simulator of {{DATASET_STUDENTS}} pretend students, clearly labelled synthetic, and trained three classifiers to predict whether the next answer will be right: logistic regression, a decision tree, and a small neural network with hidden layers and activation functions. We split by student and used five-fold cross-validation. Accuracy can mislead, so we compared F1 scores. The best, {{BEST_MODEL_NAME}}, scored {{BEST_F1}}, against the formula's {{BASELINE_F1}}. That classifier is discriminative: it separates right from wrong. For generative AI, Ask my notes uses retrieval, so Claude answers from your own notes.
<!-- /say -->

> ✍️ TEAM TO FILL: If the baseline turned out better than every trained model, change the result sentence to say so honestly, for example: "Surprisingly, the formula's {{BASELINE_F1}} beat our best model's {{BEST_F1}}, so the app keeps the formula in charge." Also change segment 5.

## Segment 4 — Working of the project: live demo (1:30–2:30) · Student C

**On screen:** a screen recording of the real app (demo account), with Student C's voice over it. Zoom in on the parts being talked about. Each paragraph below goes with one demo action.

| Time | Demo action |
|---|---|
| 1:30–1:52 | Open **Model Lab**. Scroll slowly past the metrics table and the confusion matrices. Hover over the feature-importance chart. Stop on the fairness check (weak / average / strong). Make sure the "synthetic data" label is visible. |
| 1:52–2:08 | Open a topic and show the **"chance you'll get the next question right"** card. Point the cursor at the percentage, then at the list of reasons below it. |
| 2:08–2:30 | Open **Ask my notes** with notes already uploaded. Type the question (prepare it beforehand). Show the answer with its page citation, click or highlight the citation, then show the **without notes** answer next to it. |

<!-- say -->
This is the Model Lab. Here are all four models side by side, with their confusion matrices. This chart shows which features matter most, and this one checks the model works about as well for weak students as for strong ones.

Now a real topic. The card says I have a {{DEMO_PROBABILITY}} chance of getting the next question right, and here's why. It's advice: the planner stays in charge.

Next, Ask my notes. I've uploaded my chemistry notes. The answer cites the page, so I can check it. On the right, the same question without my notes. It sounds confident, but it's wrong. That's hallucination, and retrieval reduces it.
<!-- /say -->

> ✍️ TEAM TO FILL: Before recording, pick a question where the "without notes" answer really is different from your notes, and check it. Don't fake the comparison. If it gives a correct answer without notes, say "It sounds right here, but nothing shows where it came from, so you can't check it" instead. Also replace "chemistry" with your real subject, and write down the real percentage shown on the card for `{{DEMO_PROBABILITY}}`.

## Segment 5 — Conclusion and future work (2:30–2:50) · Student C

**On screen:** Student C to camera, or a summary slide: "Beats the baseline · Explains every prediction · Advisory only · Next: real data".

<!-- say -->
So our model beat the formula on unseen students, explains every prediction, and never takes control of the plan. Its big limit is synthetic data. Next, we want consented real data from classmates, then retrain and recheck fairness.
<!-- /say -->

## Segment 6 — Acknowledgement (2:50–3:00) · All

**On screen:** all three of us together. End card: project name, our names, school, "Thank you, {{TEACHER_NAME}}".

<!-- say -->
Thank you to our teacher, {{TEACHER_NAME}}, for guiding us through this project. And thank you for watching!
<!-- /say -->

---

## How the cookbook's pitch points fit in

The cookbook's video section also asks for these. We fit them inside the curriculum's order, without adding time:

| Cookbook asks for | Where it is |
|---|---|
| Introduce your team and why the issue matters to you | Segment 1 (our names and the timetable story) |
| The problem, who is affected, who uses the solution | Segments 1 and 2 |
| Evidence of users testing it | Add a 2–3 second clip of a classmate testing the app (with their permission) behind the start of segment 4 or segment 5 |
| Understanding of AI and of users' needs | Segments 3 and 4 |
| Team roles and collaboration | Each of us presents the part we built; put our names and roles as captions |
| Acting ethically and responsibly | Synthetic data labelled, fairness check, advisory only, citations (segments 3–5) |
| The plan ahead | Segment 5 |

## Recording tips

- **Time it before you film.** Read the whole script aloud with a stopwatch, three times. If a segment runs long, cut words; don't speed up.
- **Exactly 3:00 means exactly.** Edit the final video to 3:00. Leave a second of silence at the start and end so nothing gets cut off, and check the length on the upload page.
- **Sound first.** Record in a quiet room with soft things around (curtains, a bed) to cut echo. Hold a phone close (about 20–30 cm) or use earphones with a mic. Bad sound is worse than a plain picture.
- **Light from the front.** Face a window; don't sit with a window behind you.
- **Phone horizontal**, at eye level, propped on books.
- **Screen recording:** use the demo account (`demo@example.com`) so no real classmate's data appears. Set the browser zoom to 125–150% so text is readable on a phone. Close other tabs and turn off notifications.
- **Record the demo separately** from the voice if that's easier, then put the voice over it in editing.
- **Don't read off the screen in a flat voice.** Know the script well enough to look at the camera. It's fine to sound like a student; it should.
- **Free editors:** CapCut, Clipchamp (Windows), iMovie (Mac/iPhone) or Shotcut all work. Add captions if you can; they help when the sound isn't perfect.

## The cookbook's video tips (checklist)

**Presentation**

- [ ] Clear, logical order; well paced; clearly spoken
- [ ] Demonstrations of the prototype and visuals used to illustrate points
- [ ] Accurate science and technology, appropriate language (say "synthetic data", don't overclaim)
- [ ] Our interest in the topic shows
- [ ] Good sound and image quality
- [ ] No longer than 3 minutes (and for CBSE, **exactly** 3:00)

**Content**

- [ ] Shows how well the solution addresses the problem
- [ ] Shows how it meets users' needs (a tester clip helps)
- [ ] Shows what's original about our problem and solution
- [ ] Shows how we collaborated, with each member's role clear
- [ ] Shows what we learned about AI and design thinking

**Submitting:** upload to YouTube or Vimeo and put the link in [the logbook, step 12](01-project-logbook.md#step-12-create-a-video-pitch). If it's private, include the password.
