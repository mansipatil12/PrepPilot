# Orange program O3: Evaluating classification models

**Aim:** To evaluate and compare four classification models with Test and Score (cross-validation), a Confusion Matrix and ROC Analysis.

**Syllabus unit:** Unit 4: AI with Orange Data Mining Tool (evaluating a classification model). Links to Unit 2 (evaluation metrics).

**Data:** `notebooks/data/responses_orange.csv` (synthetic). Target: `correct`.

**Widget chain**

```
File ──────────────────────► Test and Score ──► Confusion Matrix
Logistic Regression ──────►       │
Tree ─────────────────────►       └──────────► ROC Analysis
kNN ──────────────────────►
Neural Network ───────────►
```

The learners connect with their **Learner** output (not Model): Test and Score trains them itself, again and again. A ready-made workflow is in `O3_evaluation.ows`.

---

## Step 1: Set up the widgets

1. **File** → choose `responses_orange.csv`.
2. Add **Test and Score** (Evaluate group). Connect **File → Test and Score**.
3. Add **Logistic Regression**, **Tree**, **kNN** and **Neural Network**, and connect each one to **Test and Score**.

## Step 2: Cross-validation in Test and Score

1. In Test and Score, choose **Cross validation**, **Number of folds: 5**, and tick **Stratified**.
2. Five-fold cross-validation splits the data into 5 parts. Each model is trained 5 times, each time tested on a different part, and the scores are averaged.
3. Under **Target class**, choose `1` (correct answer), so precision and recall are about predicting correct answers.
4. Read the table: **AUC, CA (classification accuracy), F1, Precision, Recall**, and more.

📸 **Take a screenshot here:** the Test and Score table for all four models.

5. Try **Random sampling** (for example 70% training, 10 repeats) and compare.

**Which model is best?** Pick the highest F1 or AUC, and say whether the differences are large or tiny.

## Step 3: Confusion Matrix

1. Add a **Confusion Matrix** (Evaluate group) and connect **Test and Score → Confusion Matrix**.
2. On the left, pick one model at a time.
3. Switch the display between **Number of instances** and **Proportion of actual**.

| | Predicted 0 | Predicted 1 |
|---|---|---|
| **Actual 0** | TN (true negative) | FP (false positive) |
| **Actual 1** | FN (false negative) | TP (true positive) |

📸 **Take a screenshot here:** the confusion matrix of the best model (number of instances).

4. Check one metric by hand, for example accuracy = (TP + TN) / total, and compare it with CA in Test and Score. The Python program P4 and the Excel sheet `excel/U2_metrics.xlsx` do the same calculation.

## Step 4: ROC Analysis

1. Add **ROC Analysis** (Evaluate group) and connect **Test and Score → ROC Analysis**.
2. Set **Target** to `1`.
3. Each model is a curve. The closer the curve is to the top-left corner, the better. The diagonal line is random guessing.
4. The **AUC** (area under the curve) in Test and Score summarises each curve: 0.5 = guessing, 1.0 = perfect.

📸 **Take a screenshot here:** the ROC curves of the four models.

---

## Result / what I learned

- Cross-validation gives a fairer score than a single split, because every row is used for testing once.
- The confusion matrix shows *which kind* of mistakes a model makes; accuracy, precision, recall and F1 are all worked out from it.
- The ROC curve shows the trade-off between catching correct answers (true positive rate) and false alarms (false positive rate) at every threshold; AUC sums it up in one number.
- Orange's cross-validation splits by row, so a student's answers can be in training and testing at once. This can make scores look slightly better than the Python program P4, which splits by student.
