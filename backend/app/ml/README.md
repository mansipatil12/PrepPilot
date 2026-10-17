# Machine learning: will the student get the next question right?

This folder holds the capstone's machine learning. It answers one question: **will this student answer the next question on this topic correctly?** The app's original rule-based mastery formula is the *baseline*, and three trained models are compared with it.

Trained models only **advise**. The planner stays rule-based, and if no trained model exists the app uses the formula instead.

| File | What it does |
|---|---|
| `simulator.py` | Makes synthetic (pretend) students and their answers |
| `features.py` | Turns a list of answers into the table the models learn from |
| `dataset.py` | Reads real answers from the database and writes the CSV |
| `baseline.py` | The original formula, wrapped so it can be scored like a model |
| `train.py` | Trains and evaluates the models and saves the results |
| `predict.py` | Used by the app to make one prediction and explain it |

## 1. The data: a synthetic student simulator

We don't have thousands of real students, so we **simulate** them using *item response theory* (IRT), the same idea used to mark adaptive exams.

- Every simulated student has a hidden **ability θ** ("theta") for each topic. θ = 0 is average, +1 is strong and −1 is weak. Students get a general ability from a normal distribution, and each topic varies around it. So there are weak, average and strong students, and each has better and worse topics.
- Every question has a **difficulty b**: the topic's difficulty, then −1 for an easy question, 0 for medium and +1 for hard.
- The chance of a correct answer is

  `P(correct) = c + (1 − c) × sigmoid(a × (θ − b))`, where `sigmoid(x) = 1 / (1 + e^(−x))`

  - `c = 0.25` is the chance of guessing right on a 4-option MCQ.
  - `a` is how sharply the topic separates weak and strong students.
  - When θ is much bigger than b the chance is close to 1. When θ is much smaller, it drops to the guessing chance of 0.25.
- **Learning:** θ goes up a little after every answer (each student has their own learning rate).
- **Forgetting:** θ goes down by 0.02 for every day since the student last practised the topic, up to 0.6.
- Practice is spread over 90 simulated days, with 1–6 sessions per topic and 3–8 questions per session.
- **Clues about ability** are generated with noise, because real students aren't perfectly accurate about themselves:
  - `confidence` ("how sure are you?") depends on θ − b, plus noise and a personal over- or under-confidence bias. Some students usually skip it.
  - `self_rating` (1–5 for the topic) is given at the start of some sessions. About 40% of students never rate, so it is often blank. That gives the missing-value practical something to work on.
  - `time_spent_seconds` is longer for hard questions and for students below the question's level.
- `true_ability` in the CSV is θ **as a logit** (the θ number itself, not a probability) at the moment of the answer. Real data has no true ability, so it is blank there. It is never given to the models.
- The simulator uses a fixed random seed (843), so it makes exactly the same data every time. The default is 300 students × 8 topics, about 46,000 answers.

All synthetic rows have `source = synthetic`. Real rows (`source = real`) only come from the database when exporting with `--include-real`. Their student ids are replaced by a salted hash, and names and emails are never exported. Only use classmates' data with their consent.

## 2. The features (columns of `backend/ml/data/responses.csv`)

For each answer, the features only use what was known **before** that answer, so the model can't cheat by "seeing the future" (this is called avoiding *leakage*).

| Feature | Meaning |
|---|---|
| `question_difficulty` | 1 easy, 2 medium, 3 hard |
| `prior_attempts_topic` | How many answers on this topic came before this one |
| `prior_accuracy_topic` | Share of those answers that were correct (blank if none) |
| `baseline_mastery` | The app's own mastery formula (`app/assessment/mastery.py`) just before this answer; 0.5 with no history |
| `days_since_last_practice` | Days since the previous answer on this topic (blank if none) |
| `self_rating` | Latest 1–5 self-rating of the topic (often blank) |
| `confidence` | "How sure?" for this question, on a 1–5 scale (often blank) |
| `time_spent_seconds` | Seconds spent on this question |

The label is `correct` (1 = right, 0 = wrong). The same code builds these columns for simulated students and for real database answers. `attempt_index` is in the CSV but not given to the models, because it is always `prior_attempts_topic + 1`.

In the app, a prediction is made *before* the student sees the question, so `confidence` and `time_spent_seconds` aren't known yet. They are left blank and the model fills them in (see below).

## 3. Training and testing

- **Split by student:** 80% of students are used for training and 20% for testing. No student is in both. That way the test shows how the model does for *new* students, not students it has already seen.
- **Cross-validation:** the training students are split into 5 groups (`GroupKFold`, k = 5). Each model is trained 5 times, each time tested on a different group. The mean and spread of F1 show how stable the model is.
- **Missing values:** blanks are filled with the column's median, and a yes/no "was missing" column is added, so the model can learn whether a blank itself means something.
- **Scaling:** for logistic regression and the neural network, each column is rescaled to mean 0 and standard deviation 1, so no column dominates just because its numbers are bigger.
- **Metrics** (on the test students): accuracy, precision, recall, F1, ROC-AUC, and the confusion matrix `[[TN, FP], [FN, TP]]`.
- **The best model** is the one with the highest test F1.

## 4. The models

| id | Model | In one sentence |
|---|---|---|
| `baseline_formula` | Rule-based formula | Predicts correct when the app's mastery score is at least 50%; it learns nothing. |
| `logistic_regression` | Logistic regression | Multiplies each feature by a learned weight, adds them up and uses the sigmoid to turn the total into a probability. |
| `decision_tree` | Decision tree (depth ≤ 4) | Asks up to 4 yes/no questions about the features to reach an answer. The full tree is in `backend/ml/artifacts/decision_tree.txt`. |
| `mlp` | Neural network | One hidden layer of 16 neurons with the **ReLU** activation (`max(0, x)`) and a sigmoid output, trained with early stopping. |

**Feature importance** shows which features matter:

- logistic regression: the weights (on scaled features);
- decision tree: how much each feature's splits reduce impurity;
- neural network and baseline: *permutation importance*, meaning how much the test ROC-AUC drops when that column is shuffled.

**Learning curves** show training F1 and validation F1 as the training set grows.

- If both are low, the model is too simple (*underfitting*).
- If training F1 is much higher than validation F1, it has memorised the data (*overfitting*). `metrics.json` notes that a tree with no depth limit does exactly that.

**Fairness check:** test students are split into thirds by their hidden ability (weak, average, strong). The best model's accuracy and F1 are reported for each group. The model is less accurate for weak students. Its predictions for them deserve more caution.

**Ceiling:** because of guessing and luck, even a model that knew each student's true θ couldn't be perfect. `metrics.json` reports the score of that "perfect knowledge" predictor for comparison.

## 5. Explaining a prediction

`predict.predict_next_correct(features)` returns a probability and **contributions**. A contribution is each feature's weight × its scaled value in the logistic regression: positive pushes the chance up, negative pushes it down. When the best model is the logistic regression this is exact. For the other models it is an approximation. If no trained model file exists, the formula is used and `is_fallback` is `true`.

## 6. Outputs

- `backend/ml/data/responses.csv`: the dataset
- `backend/ml/artifacts/metrics.json`: all results (read by the Model Lab page)
- `backend/ml/artifacts/model.joblib`: the best model, used by the app
- `backend/ml/artifacts/decision_tree.txt`: the decision tree as text

## How to retrain

Run these from `backend/`:

```bash
uv run python -m scripts.export_dataset        # rebuild responses.csv from the simulator
uv run python -m scripts.train_models          # train, evaluate, write ml/artifacts/
```

To add consented real data from the database:

```bash
ML_EXPORT_SALT='a-secret-phrase' uv run python -m scripts.export_dataset --include-real
uv run python -m scripts.train_models
```

Keep the salt secret, and use the same one each time so a student's anonymous id stays the same. Training takes about 10 seconds.

## Checking the committed numbers are reproducible

A slow test retrains from the committed `responses.csv` into a temporary folder and checks that every number in the new `metrics.json` equals the committed one (within 1e-6; only `generated_at` may differ) and that `decision_tree.txt` is identical. It is skipped in the normal `uv run pytest` run. From `backend/`:

```bash
RUN_SLOW=1 uv run pytest tests/unit/test_training_reproducible.py -s   # or: uv run pytest -m slow -s
```

It takes about 20 seconds (17.5 s of training on a 16-core laptop). If it fails after you changed the training code or the data on purpose, retrain and commit the new artifacts, then update the docs: `tests/unit/test_capstone_docs.py` checks that `docs/capstone/` quotes the numbers in `metrics.json`.
