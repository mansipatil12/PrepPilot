# Data Science Methodology report

Unit 2 of our syllabus teaches the **Data Science Methodology**, a set of 10 stages for solving a problem with data. This chapter goes through each stage and says what we actually did in Adaptive Study OS.

The stages are usually grouped like this:

| Group | Stages |
|---|---|
| From problem to approach | 1. Business understanding, 2. Analytic approach |
| From requirements to collection | 3. Data requirements, 4. Data collection |
| From understanding to preparation | 5. Data understanding, 6. Data preparation |
| From modelling to evaluation | 7. Modelling, 8. Evaluation |
| From deployment to feedback | 9. Deployment, 10. Feedback |

The stages aren't a straight line. After evaluation or feedback you often go back to an earlier stage, and we did too.

Values like `{{BEST_F1}}` are filled in from `backend/ml/artifacts/metrics.json` (see [PLACEHOLDERS.md](PLACEHOLDERS.md)). **All model results in this chapter are on synthetic data** unless the dataset row counts show real rows.

---

## 1. Business understanding

*What is the problem, and what does success look like?*

Students preparing for board exams have limited time and often spend it on topics they already know. We want to help them spend it on the topics they don't know yet. (Problem statement and user research: [logbook steps 3–4](01-project-logbook.md#step-3-define-the-problem).)

The app already estimated each student's mastery of each topic with a hand-written formula, and the planner used that to prioritise topics. The question for this project:

> **Can a model trained on quiz history predict whether a student will answer the next question on a topic correctly, better than the existing formula?**

**What success means:**

- The trained model beats the formula (the **baseline**) on the test set, measured by F1 score.
- It works about equally well for weak, average and strong students.
- Every prediction shown to a student can be explained by its main factors.

**Why the prediction matters:** if we know a student is likely to get the next question wrong on a topic, that topic needs attention. A more accurate prediction means better advice about what to study.

## 2. Analytic approach

*Which kind of model answers the question?*

- The answer we want is yes or no: will the next answer be correct? So this is a **classification** problem, and in particular **binary classification** (two classes: correct = 1, wrong = 0).
- We have examples where we know the answer (past graded answers), so we use **supervised learning**.
- We also want a **probability**, not just yes/no, so the app can say "62% chance". All the models we chose can output a probability.
- We compare several models against a **baseline**, because a model is only worth using if it beats the simple approach that already exists.

Models compared:

| Model | Type | Why we tried it |
|---|---|---|
| Baseline formula | Rule-based (no training) | What the app already does; the thing to beat |
| Logistic regression | Linear classifier | Simple, fast, and its weights are easy to explain |
| Decision tree | Tree-based classifier | Learns yes/no rules a person can read; can capture non-linear patterns |
| MLP neural network | Neural network | Can learn more complex patterns; links to Unit 6 |

Other approaches we considered and didn't use: **regression** (predicting a number, like minutes needed: less useful here, and covered in our practical file instead); **clustering** (grouping students without labels: not in our syllabus, and risks labelling people).

## 3. Data requirements

*What data do we need, in what format?*

One row per graded answer. Every feature is computed only from the student's history **before** that answer, so the model can't peek at the answer it's predicting (this is called avoiding **data leakage**).

File: `backend/ml/data/responses.csv`

| Column | Type | Role | What it means |
|---|---|---|---|
| `student_id` | text | ID (not a feature) | Anonymised: `S0001`… for synthetic, a salted hash for real |
| `source` | `synthetic` / `real` | Label for honesty (not a feature) | Where the row came from |
| `subject`, `topic` | text | ID (not a feature) | Which topic the question was on |
| `attempt_index` | whole number | ID (not a feature) | Nth answer by this student on this topic |
| `question_difficulty` | 1–3 | Feature | Easy, medium, hard |
| `prior_attempts_topic` | whole number | Feature | Answers on this topic before this one |
| `prior_accuracy_topic` | decimal or blank | Feature | Share right on this topic before this one; blank if no earlier answers |
| `baseline_mastery` | decimal | Feature | The existing formula's estimate (`beta-recency-v2`) just before this answer |
| `days_since_last_practice` | decimal or blank | Feature | Days since the student last answered on this topic |
| `self_rating` | 1–5 or blank | Feature | "How well do you know this topic?"; often missing on purpose |
| `confidence` | 1–5 or blank | Feature | "How sure are you?" for this answer |
| `time_spent_seconds` | whole number or blank | Feature | Time taken on the question |
| `true_ability` | decimal or blank | Ground truth (not a feature) | Synthetic only: the simulated student's hidden real ability |
| `correct` | 0 / 1 | **Label** | Was the answer right? |

`true_ability` is never given to the model, because a real app can never know it. We keep it only to check whether the models learn something real.

## 4. Data collection

*Where does the data come from?*

**Synthetic student simulator (main source).** We didn't have thousands of real answers, so we wrote a program that creates pretend students:

- Each simulated student has a hidden "true ability" for each topic.
- When they answer a question, the chance of getting it right goes up with ability and down with question difficulty. This is the idea behind **item response theory** (IRT), which exam boards use to analyse test questions.
- Their simulated history (gaps between practice, confidence, time spent, self-ratings) is generated too, with some values left blank on purpose.
- The exact formulas are in the simulator code under `backend/ml/`.

Because we created the students, we know the ground truth. That lets us check the models properly. But it also means the models can only learn patterns we put into the simulator. That's the biggest limitation of the project (see [the model card](03-model-card.md#limitations)).

**Real data (optional).** Only from classmates who signed a consent slip, de-identified before use, and marked `source = real`. See [logbook step 7](01-project-logbook.md#step-7-identify-and-collect-data).

**Dataset size:**

| | Value |
|---|---|
| Total rows (graded answers) | {{DATASET_ROWS}} |
| Students | {{DATASET_STUDENTS}} |
| Synthetic rows | {{SYNTHETIC_ROWS}} |
| Real rows | {{REAL_ROWS}} |
| Students in training set | {{TRAIN_STUDENTS}} |
| Students in test set | {{TEST_STUDENTS}} |
| Share of answers that were correct | {{POSITIVE_RATE}} |

## 5. Data understanding

*What does the data look like?*

We explored the dataset in our notebooks (`notebooks/`) with pandas and Matplotlib:

- `df.head()`, `df.info()`, `df.describe()` to see the columns, types and ranges;
- `df.isnull().sum()` to count missing values per column (`self_rating`, `confidence`, `days_since_last_practice` and `prior_accuracy_topic` have blanks);
- histograms of each feature, and the share of correct answers by question difficulty;
- a correlation table between the features and `correct`.

**Class balance:** {{POSITIVE_RATE}} of answers are correct. If this is far from 50%, accuracy alone can be misleading (see stage 8), so we look at precision, recall and F1 too.

> ✍️ TEAM TO FILL: After running the exploration notebook, write 3–4 findings in plain words, with one chart pasted in. For example: which feature is most strongly related to getting the answer right, whether harder questions really are answered wrong more often, and how many self-ratings are missing.

## 6. Data preparation

*Getting the data ready for the models.*

- **Leakage check:** features use only answers *before* the current one. `student_id`, `topic`, `attempt_index`, `source` and `true_ability` are dropped from the model's inputs.
- **Missing values:** blanks are filled before training (for example with the median of the training set, plus, where used, a yes/no column saying the value was missing). The fill values come from the **training** data only, so the test set stays unseen.
- **Scaling:** logistic regression and the neural network work better when features are on similar scales, so those models standardise the features (subtract the mean, divide by the standard deviation). The decision tree doesn't need it.
- **Splitting by student:** we split the data **by student**, not by row: 80% of the students go into training and 20% into testing. If rows from the same student were in both sets, the model could learn that particular student instead of general patterns, and the test score would look better than it really is.

The exact steps are in the training code under `backend/ml/`.

> ✍️ TEAM TO FILL (Student A): Open the training code and check that stages 6 and 7 here match it: how missing values are filled, which models are scaled, the tree's `max_depth`, and the neural network's settings. Correct this text wherever it differs. In the viva you must describe what the code really does.

## 7. Modelling

*Training the models.*

We used **scikit-learn** for all three trained models:

- `LogisticRegression`: learns one weight per feature. It adds up the weighted features and squashes the total into a probability between 0 and 1 with the **sigmoid** function, σ(z) = 1 / (1 + e^(−z)).
- `DecisionTreeClassifier`: repeatedly splits the data with the yes/no question that best separates right from wrong answers. A tree with no depth limit can grow a branch for almost every row, which is overfitting, so the tree's depth is controlled with the `max_depth` setting.
- `MLPClassifier`: a **multi-layer perceptron**, a small neural network. It has an input layer (one neuron per feature), hidden layer(s), and an output neuron that gives the probability. Each neuron computes a weighted sum of its inputs plus a bias, then applies an **activation function** (such as ReLU, which outputs max(0, z)). It learns its weights by **backpropagation**: it measures the error on the training data and adjusts the weights a little in the direction that reduces it, over many rounds (epochs). Our network: {{MLP_ARCHITECTURE}}.
- **Baseline:** the existing `beta-recency-v2` mastery formula. It isn't trained. We treat its mastery estimate as the probability of a correct answer and predict "correct" when it is at least {{DECISION_THRESHOLD}}.

All four are evaluated on exactly the same test students.

## 8. Evaluation

*How good are the models?*

### Model validation

We used two validation techniques:

1. **Train-test split (by student).** The models never see the test students while training. The final scores below are on those unseen students. This tells us how the model would do on a *new* student.
2. **K-fold cross-validation (k = 5, grouped by student) on the training set.** The training students are split into 5 groups. The model is trained 5 times, each time on 4 groups and tested on the 5th, so every training student is used for testing once. We report the mean and the standard deviation of the 5 F1 scores. A small standard deviation means the model is stable, not just lucky with one split.

We also drew **learning curves**: the F1 score on the training data and on validation data as the training set grows. If the training score is much higher than the validation score, the model is **overfitting** (memorising instead of learning).

### Evaluation metrics

"Positive" means the model predicts **correct**. From the confusion matrix:

| | Predicted wrong (0) | Predicted correct (1) |
|---|---|---|
| **Actually wrong (0)** | True negative (TN) | False positive (FP) |
| **Actually correct (1)** | False negative (FN) | True positive (TP) |

| Metric | Formula | What it means for us |
|---|---|---|
| **Accuracy** | (TP + TN) / (TP + TN + FP + FN) | Share of all predictions that were right |
| **Precision** | TP / (TP + FP) | When the model says "you'll get it right", how often is that true? |
| **Recall** | TP / (TP + FN) | Of the answers that really were right, how many did the model catch? |
| **F1 score** | 2 × Precision × Recall / (Precision + Recall) | One number balancing precision and recall (their harmonic mean) |
| **ROC-AUC** | Area under the ROC curve (true positive rate against false positive rate at every threshold) | Chance that the model gives a random correct answer a higher probability than a random wrong one; 0.5 is guessing, 1.0 is perfect |

For a regression model (our practical file program on linear regression), the metrics are different:

| Metric | Formula |
|---|---|
| **MSE** (mean squared error) | (1/n) × Σ (actual − predicted)² |
| **RMSE** (root mean squared error) | √MSE, in the same units as the thing being predicted |

**Why we use F1 as the main metric:** if most answers are correct ({{POSITIVE_RATE}} in our data), a lazy model that always says "correct" gets high accuracy without learning anything. F1 punishes that, because it needs both precision and recall to be good.

**Why precision and recall both matter here:** a false positive means we tell a student "you'll get this right" when they won't, so they skip a topic they need. A false negative means we send them to revise something they already know, which wastes time. The first is worse for the student, so we keep an eye on precision.

### Results on the test students

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | 5-fold CV F1 (mean ± std) |
|---|---|---|---|---|---|---|
| Baseline formula | {{BASELINE_ACCURACY}} | {{BASELINE_PRECISION}} | {{BASELINE_RECALL}} | {{BASELINE_F1}} | {{BASELINE_ROC_AUC}} | {{BASELINE_CV_F1_MEAN}} ± {{BASELINE_CV_F1_STD}} |
| Logistic regression | {{LOGREG_ACCURACY}} | {{LOGREG_PRECISION}} | {{LOGREG_RECALL}} | {{LOGREG_F1}} | {{LOGREG_ROC_AUC}} | {{LOGREG_CV_F1_MEAN}} ± {{LOGREG_CV_F1_STD}} |
| Decision tree | {{TREE_ACCURACY}} | {{TREE_PRECISION}} | {{TREE_RECALL}} | {{TREE_F1}} | {{TREE_ROC_AUC}} | {{TREE_CV_F1_MEAN}} ± {{TREE_CV_F1_STD}} |
| MLP neural network | {{MLP_ACCURACY}} | {{MLP_PRECISION}} | {{MLP_RECALL}} | {{MLP_F1}} | {{MLP_ROC_AUC}} | {{MLP_CV_F1_MEAN}} ± {{MLP_CV_F1_STD}} |

**Best model: {{BEST_MODEL_NAME}}**, F1 = {{BEST_F1}} against the baseline's {{BASELINE_F1}} (a difference of {{F1_GAIN}}).

### Confusion matrix of the best model

| | Predicted wrong | Predicted correct |
|---|---|---|
| **Actually wrong** | TN = {{BEST_TN}} | FP = {{BEST_FP}} |
| **Actually correct** | FN = {{BEST_FN}} | TP = {{BEST_TP}} |

### Which features mattered most

The top features for the best model were **{{TOP_FEATURE_1}}** and **{{TOP_FEATURE_2}}** (full chart on the Model Lab page).

### Overfitting check

At the largest training size, the best model's training F1 was {{BEST_TRAIN_F1}} and its validation F1 was {{BEST_VAL_F1}}.

> ✍️ TEAM TO FILL: After the numbers are in, write 4–6 sentences in your own words:
> - Did the trained model beat the baseline? By how much? Is that a big difference or a small one?
> - Did the neural network beat the simpler models? If not, why might that be? (Hint: on a small table of numbers, simple models often do as well.)
> - Is there a big gap between training and validation F1 (overfitting)? What did the learning curve look like?
> - Are the cross-validation scores close to the test scores?
> - Does the top feature make sense to you as a student?
>
> If the baseline won, **say so honestly**. A fair comparison is worth more marks than a fake win.

### Fairness check

| Student group | n | Accuracy | F1 |
|---|---|---|---|
| Weak students | {{FAIR_WEAK_N}} | {{FAIR_WEAK_ACCURACY}} | {{FAIR_WEAK_F1}} |
| Average | {{FAIR_AVERAGE_N}} | {{FAIR_AVERAGE_ACCURACY}} | {{FAIR_AVERAGE_F1}} |
| Strong students | {{FAIR_STRONG_N}} | {{FAIR_STRONG_ACCURACY}} | {{FAIR_STRONG_F1}} |

See the [model card](03-model-card.md#fairness-by-student-group) for what this means.

## 9. Deployment

*Putting the model to use.*

- The best model is saved as `backend/ml/artifacts/model.joblib`.
- The website loads it through `backend/app/ml/predict.py`. When a student looks at a topic, the backend builds the same features from their real history (`features_for_topic`) and gets a probability (`predict_next_correct`).
- The topic card shows **"chance you'll get the next question right"** with the main factors behind the number, so the student can see why.
- The **Model Lab** page shows the metrics, confusion matrices, feature importance, learning curves and the fairness check from `metrics.json`, labelled as synthetic data.
- **Advisory only:** the model advises; the deterministic planner stays in charge. If there is no trained model file, the app falls back to the baseline formula and labels the result as a fallback. So the app keeps working even if the model is missing.

This covers the Unit 3 activity "creating a website containing an ML model".

## 10. Feedback

*Learning from use and improving.*

- **From users:** we tested the app with classmates and changed it based on what they said ([logbook step 9](01-project-logbook.md#step-9-test-your-prototype)).
- **From the model:** every new graded answer is new data. With consented real data, the model can be retrained and re-evaluated by running the same training script, and the Model Lab page would show the new comparison.
- **Watching for problems:** if the fairness check shows a group doing worse after retraining, or the model stops beating the baseline, we keep the baseline in charge.

> ✍️ TEAM TO FILL: Write 2–3 sentences on what feedback from testing led you to change, and whether you went back to an earlier stage (for example, adding a feature or changing how the reasons are worded).
