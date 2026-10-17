# Orange program O6: Data analytics on the full dataset (Big Data unit)

**Aim:** To analyse the full quiz-responses dataset in Orange and show the four types of analytics (descriptive, diagnostic, predictive and prescriptive) on it.

**Syllabus unit:** Unit 5: Big Data and Data Analytics (types of analytics, the data analytics process, data analytics with Orange).

**Data:** `notebooks/data/responses_orange.csv` built from the **full** project dataset. First make sure `backend/ml/data/responses.csv` exists (it is produced by the project's simulator), then run `python prepare_orange_csv.py`. It prints which file it used; if it says "sample file", you are on the small sample instead. The data is **synthetic**.

> **Being honest about "big data":** our dataset has thousands of rows, not billions, so it is *not* big data. It is still a good place to practise the same analytics process. In the viva, explain the 5 Vs and how our data compares:
>
> | V | Meaning | Our dataset |
> |---|---|---|
> | Volume | How much data | Thousands of rows (small) |
> | Velocity | How fast it arrives | A new row every time a student answers |
> | Variety | Different kinds of data | Numbers, categories, missing values; text notes in O4 |
> | Veracity | How trustworthy | Synthetic, clearly labelled; some ratings missing |
> | Value | How useful | Helps students choose what to study next |

**Widget chain**

```
File ──► Feature Statistics                                   (descriptive)
  ├───► Pivot Table (topic × question_difficulty, mean of correct)  (diagnostic)
  ├───► Sieve Diagram (subject vs correct)                    (diagnostic)
  ├───► Test and Score ◄── Logistic Regression, Tree          (predictive)
  │          └──► Confusion Matrix
  └───► Select Rows (baseline_mastery < 0.4) ──► Data Table   (prescriptive)
```

---

## Step 1: Load the full dataset

1. **File** → choose `responses_orange.csv`.
2. Note the number of rows and students in the widget's info box.

📸 **Take a screenshot here:** the File widget showing the number of instances.

## Step 2: Descriptive analytics: what happened?

1. Add **Feature Statistics** (Data group) and connect **File → Feature Statistics**.
2. Read the mean, spread and **missing** percentage of every column. `self_rating` and `confidence` are often missing on purpose.
3. Set **Color** to `correct` to see each column's distribution split by right and wrong.

📸 **Take a screenshot here:** Feature Statistics.

## Step 3: Diagnostic analytics: why did it happen?

1. Add **Pivot Table** (Data group) and connect **File → Pivot Table**.
2. Set **Rows** to `topic`, **Columns** to `question_difficulty`, **Values** to `correct`, and aggregation to **Mean**. Each cell is the accuracy for that topic at that difficulty.
3. Look for the weakest topic–difficulty combinations.

📸 **Take a screenshot here:** the Pivot Table.

4. Add a **Sieve Diagram** (Visualize group) with `subject` and `correct`. Boxes coloured blue have more answers than expected; red, fewer.

📸 **Take a screenshot here:** the Sieve Diagram.

## Step 4: Predictive analytics: what will happen?

1. Add **Logistic Regression** and **Tree**, connect both to **Test and Score**, and connect **File → Test and Score**.
2. Use 5-fold cross-validation, target class `1`.
3. Connect **Test and Score → Confusion Matrix**.

📸 **Take a screenshot here:** Test and Score on the full dataset.

## Step 5: Prescriptive analytics: what should we do?

1. Add **Select Rows** (Data group). Condition: `baseline_mastery` **is below** `0.4`.
2. Connect **Select Rows → Data Table** and sort by `topic`. These are answers given while the app thought the student was weak on the topic.
3. In Adaptive Study OS, the **planner** is the prescriptive part: it puts low-mastery topics first in the study plan.

📸 **Take a screenshot here:** Select Rows and the filtered Data Table.

---

## Result / what I learned

| Type of analytics | Question it answers | Where it appears here |
|---|---|---|
| Descriptive | What happened? | Feature Statistics; the app's dashboard |
| Diagnostic | Why did it happen? | Pivot Table, Sieve Diagram; the app's SWOT view |
| Predictive | What is likely to happen? | Test and Score; the app's "chance you'll get the next question right" |
| Prescriptive | What should we do? | Select Rows of weak topics; the app's study planner |

- The same steps (collect, clean, analyse, visualise, act) apply to real big data; only the tools for storing and processing it change.
- Our dataset is small and synthetic, so we call it data analytics, not big data.
