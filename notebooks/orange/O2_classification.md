# Orange program O2: Classification with four models

**Aim:** To train four classification models in Orange (Logistic Regression, Tree, kNN and Neural Network) that predict whether a student will answer the next question correctly, and to use them to make predictions on rows they have not seen.

**Syllabus unit:** Unit 4: AI with Orange Data Mining Tool (classification). Links to Unit 6 (Neural Networks).

**Data:** `notebooks/data/responses_orange.csv` (synthetic, made by `prepare_orange_csv.py`). The target is `correct` (1 = right, 0 = wrong).

**Widget chain**

```
File ──► Data Sampler ──(Data Sample: 70%)──► Logistic Regression ──► Predictions
                     │                    ├─► Tree ───────────────► Predictions, Tree Viewer
                     │                    ├─► kNN ────────────────► Predictions
                     │                    └─► Neural Network ─────► Predictions
                     └──(Remaining Data: 30%)───────────────────────► Predictions
Logistic Regression ──(Coefficients)──► Data Table
```

A ready-made workflow is in `O2_classification.ows`. Open it, then choose the CSV in the File widget.

---

## Step 1: Load the data

1. Drag a **File** widget onto the canvas and choose `responses_orange.csv`.
2. Check that `correct` is the **target** and `student_id`, `source`, `true_ability` are **meta**.

> `true_ability` is the simulator's hidden "truth". It is kept as meta because using it to predict would be cheating: a real app never knows it.

## Step 2: Split the data into training and testing parts

1. Add a **Data Sampler** (Transform group) and connect **File → Data Sampler**.
2. Choose **Fixed proportion of data: 70%**. Tick **Replicable (deterministic) sampling** so you get the same split every time.

📸 **Take a screenshot here:** the Data Sampler settings.

> Note: Data Sampler splits by **row**, so the same student can appear in both parts. The Python program P4 splits by **student**, which is stricter. Mention this difference in your viva.

## Step 3: Add the four learners

From the **Model** group, drag in **Logistic Regression**, **Tree**, **kNN** and **Neural Network**.
Connect **Data Sampler → each learner**. Orange connects the *Data Sample* output by default; double-click a link to check.

Open each learner and note its main settings:

| Widget | Setting to look at | What it means |
|---|---|---|
| Logistic Regression | Regularisation (C) | Smaller C = simpler model |
| Tree | Limit maximal tree depth | A shallow tree is easier to read and overfits less |
| kNN | Number of neighbours (k) | How many similar rows vote on the answer |
| Neural Network | Neurons in hidden layers, Activation, Max iterations | Like `MLPClassifier` in Python program P6 |

📸 **Take a screenshot here:** the Neural Network widget settings (hidden layers and activation).

## Step 4: Look inside two of the models

1. Add a **Tree Viewer** (Visualize group) and connect **Tree → Tree Viewer**. Each split shows the rule the tree learnt, for example "baseline_mastery ≤ 0.5".
2. Add a **Data Table** and connect **Logistic Regression → Data Table**, choosing the **Coefficients** output. Positive coefficients make a correct answer more likely.

📸 **Take a screenshot here:** the Tree Viewer (set the depth so it fits on screen).

📸 **Take a screenshot here:** the logistic regression coefficients.

## Step 5: Predict on unseen rows

1. Add a **Predictions** widget (Evaluate group).
2. Connect **each learner → Predictions** (Model output).
3. Connect **Data Sampler → Predictions** and choose the **Remaining Data** output (the 30% the models never saw).
4. Open Predictions. Each model has a column of predicted classes and probabilities. Tick **Show performance scores** at the bottom to see accuracy, F1 and so on for each model.

📸 **Take a screenshot here:** the Predictions widget with the performance scores visible.

---

## Result / what I learned

- Classification predicts a category (here right or wrong). Orange can train several models on the same data side by side.
- Logistic regression gives a coefficient per feature; a decision tree gives readable if-then rules; kNN uses the most similar rows; a neural network learns weights in hidden layers.
- Testing on the remaining 30% shows how each model does on data it has not seen. Program O3 does this more carefully with cross-validation.
