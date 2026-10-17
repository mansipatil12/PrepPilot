# Model card: next-question classifier

A model card is a short, honest summary of what a model is for, what it was trained on, how well it works, and where it shouldn't be trusted. We wrote one for the model the app actually uses.

| | |
|---|---|
| **Model** | Logistic regression (`logistic_regression`) |
| **Built by** | Student A, Student B, Student C, for the CBSE Class 12 AI (843) capstone |
| **File** | `backend/ml/artifacts/model.joblib` |
| **Metrics generated** | 2026-10-17 |
| **Library** | scikit-learn |
| **Trained on** | **Synthetic data** from our student simulator (45,945 rows), plus 0 consented real rows |

## Purpose

**What it does:** for one student and one topic, it predicts the **probability that the student will answer the next question on that topic correctly**. The app shows this as "chance you'll get the next question right", with the main reasons.

**Intended use:**

- To help a Class 11–12 student see which topics they're likely to slip up on, so they can revise those first.
- As **advice** to the planner, alongside the existing rule-based engine.

**Not intended for:**

- Grading students, ranking them, or comparing them with each other.
- Predicting exam marks or pass/fail. The app deliberately never shows a pass probability.
- Any decision about a student made by someone else (a teacher, a parent, a school).

## Data

- **Source:** a synthetic student simulator. Each pretend student has a hidden "true ability" per topic, and their answers are generated from it using the item response theory idea (higher ability and easier questions mean a higher chance of being right). **The data is synthetic and is labelled as synthetic** in the dataset (`source` column), on the Model Lab page, and here.
- **Real data:** 0 rows from classmates who gave written consent, de-identified (see [Privacy](#privacy)).
- **Size:** 45,945 graded answers from 300 students.
- **Split:** by student. 240 students for training, 60 for testing. No student appears in both.
- **Label:** `correct` (1 = right, 0 = wrong). 64% of answers are correct.

## Features

All features use only the student's history **before** the answer being predicted.

| Feature | Meaning |
|---|---|
| `question_difficulty` | 1 = easy, 2 = medium, 3 = hard |
| `prior_attempts_topic` | How many answers on this topic before |
| `prior_accuracy_topic` | Share right on this topic before (blank if none) |
| `baseline_mastery` | The existing formula's mastery estimate |
| `days_since_last_practice` | Days since last answering on this topic |
| `self_rating` | The student's own 1–5 rating of the topic (often missing) |
| `confidence` | "How sure are you?" for this answer |
| `time_spent_seconds` | Time taken on the question |

Not used as features: `student_id`, `subject`, `topic`, `attempt_index`, `source`, and `true_ability` (the hidden ground truth, which a real app could never know).

Most important features for this model: **the formula's mastery estimate**, then **question difficulty**.

## Metrics

On the test students (never seen during training):

| Metric | This model | Baseline formula |
|---|---|---|
| Accuracy | 0.70 | 0.65 |
| Precision | 0.74 | 0.72 |
| Recall | 0.83 | 0.74 |
| **F1** | **0.78** | **0.73** |
| ROC-AUC | 0.76 | 0.69 |
| 5-fold CV F1 (grouped by student) | 0.79 ± 0.005 | 0.73 ± 0.005 |

Confusion matrix (test set): TN = 1,549, FP = 1,751, FN = 981, TP = 4,859.

Overfitting check (learning curve, largest training size): training F1 0.79, validation F1 0.79.

How each metric is calculated: [02-data-science-methodology.md, stage 8](02-data-science-methodology.md#8-evaluation).

## Fairness by student group

We split the test students into weak, average and strong groups and measured the model separately for each. A model that is much worse for weak students would give the worst advice to the students who need it most.

| Group | n | Accuracy | F1 |
|---|---|---|---|
| Weak students | 2,944 | 0.60 | 0.56 |
| Average | 2,986 | 0.68 | 0.77 |
| Strong students | 3,210 | 0.82 | 0.89 |

> ✍️ TEAM TO FILL (Student A): In 2–3 sentences, say whether the gap between groups is small or large, which group the model is worst for, and one likely reason. Note that F1 for a group can look low simply because that group has few correct answers (few positives), so look at accuracy and n as well.

These groups come from the simulator's hidden ability, so they exist only for synthetic students. We can't check fairness by gender, school, language or anything else, because the dataset deliberately doesn't contain those.

## Limitations

- **Synthetic data is the biggest limit.** The model can only learn patterns we built into the simulator. Real students guess, get tired, have bad days, copy, and learn in ways the simulator doesn't model. Its real-world accuracy is unknown until it's tested on real data, and it is probably lower than the numbers above.
- **New students and new topics:** with no history on a topic, most features are blank, so the prediction relies mostly on difficulty and the self-rating. It's least reliable exactly when a student starts.
- **Self-reported inputs:** self-rating and confidence are opinions, and many are missing.
- **Time spent** is reported by the browser, so it can be wrong (for example, if the student left the tab open).
- **One kind of question:** it predicts graded quiz answers in the app, not long-answer exam questions.
- **Probabilities aren't promises:** 70% means "about 7 times in 10 for students like this", not a guarantee.

## Ethical considerations

- **Advisory only.** The model advises; the deterministic rule-based planner stays in charge and is the fallback. If the model file is missing, the app uses the baseline formula and labels it as a fallback.
- **Explained.** Every prediction shown to a student comes with its main contributing factors, so they can question it.
- **No labelling of people.** It predicts the next answer on a topic, not what kind of student someone is. Nothing is ranked or compared between students.
- **Honest labelling.** Synthetic data and AI-generated text are always labelled.
- **Self-fulfilling risk.** If a student sees "30% chance" and gives up on a topic, the prediction could make things worse. A low chance should read as "this is where practice will help most", not as a judgement on the student.

> ✍️ TEAM TO FILL (Student B): Check how the prediction card words a low chance. If it sounds discouraging, note what you changed (it's a good refinement for logbook step 9).
- **The baseline stays visible.** On the Model Lab page anyone can see whether the trained model actually beats the simple formula.

## Privacy

- The training data contains **no names, emails, school names or account IDs**. Synthetic students are `S0001`…; real students are a salted hash of their account ID, which can't be reversed into who they are.
- No free text (like mistake notes) is used for training.
- Real data is used only with written consent, seen only by the team, and deleted after the project is marked.
- In the app, a student's predictions are visible only to them. Records owned by another account are never returned.
