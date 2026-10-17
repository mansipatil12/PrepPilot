# Orange program O1: Visualising the quiz data step by step

**Aim:** To load the quiz-responses dataset into Orange and explore it with a Data Table, Distributions, a Scatter Plot and a Box Plot.

**Syllabus unit:** Unit 4: AI with Orange Data Mining Tool (data visualisation).

**Data:** `notebooks/data/responses_orange.csv`. Make it first by running `python prepare_orange_csv.py` in the `notebooks/` folder (see the main README). The data is **synthetic** (from the project's student simulator), and the `source` column says so.

**Widget chain**

```
File ──► Data Table
  ├───► Distributions
  ├───► Scatter Plot
  └───► Box Plot
```

A ready-made workflow is in `O1_visualisation.ows` (open it with **File → Open** in Orange). You only need to choose the CSV in the File widget. Building it yourself is better practice for the lab test.

---

## Step 1: Load the data with the File widget

1. Open Orange. From the **Data** group on the left, drag a **File** widget onto the canvas.
2. Double-click it. Click the folder icon and choose `responses_orange.csv`.
3. Look at the column list in the widget. Orange read the header hints we added:
   - `correct` has the role **target** (the class to predict);
   - `student_id`, `source` and `true_ability` are **meta** (shown, but not used for learning);
   - every other column is a **feature**.

📸 **Take a screenshot here:** the File widget showing the column names, types and roles.

## Step 2: Look at the rows in a Data Table

1. Drag a **Data Table** widget (Data group) onto the canvas.
2. Draw a line from the right side of **File** to the left side of **Data Table**.
3. Open Data Table. Look at the number of instances (rows) and features, and how missing values show as `?`.
4. Tick **Color by instance classes** to colour rows by `correct`.

📸 **Take a screenshot here:** the Data Table with the summary on the left (instances, features, missing values).

## Step 3: Distributions of single columns

1. Add a **Distributions** widget (Visualize group) and connect **File → Distributions**.
2. Choose `question_difficulty` as the variable. Under *Columns*, choose `correct` to split each bar by right and wrong answers.
3. Then choose `time_spent_seconds` to see a histogram of how long answers take.

📸 **Take a screenshot here:** the distribution of `question_difficulty` split by `correct`.

📸 **Take a screenshot here:** the histogram of `time_spent_seconds`.

**What to notice:** harder questions have a larger share of wrong answers.

## Step 4: A Scatter Plot of two numeric columns

1. Add a **Scatter Plot** (Visualize group) and connect **File → Scatter Plot**.
2. Set **Axis x** to `baseline_mastery` and **Axis y** to `prior_accuracy_topic`.
3. Set **Color** to `correct`. Increase **Jittering** a little so overlapping points are visible.
4. Try the **Find Informative Projections** button, which ranks pairs of features by how well they separate the classes.

📸 **Take a screenshot here:** the scatter plot coloured by `correct`.

**What to notice:** points with higher mastery and higher prior accuracy are more often correct.

## Step 5: A Box Plot to compare groups

1. Add a **Box Plot** (Visualize group) and connect **File → Box Plot**.
2. Choose `time_spent_seconds` as the variable and **Subgroups** `question_difficulty`. (Box Plot can only group by a categorical column, which is why `prepare_orange_csv.py` marks difficulty as discrete: levels 1, 2 and 3.)
3. Then choose `baseline_mastery` and group by `correct`.

📸 **Take a screenshot here:** the box plot of `time_spent_seconds` grouped by `question_difficulty`.

📸 **Take a screenshot here:** the box plot of `baseline_mastery` grouped by `correct`.

**How to read a box plot:** the box covers the middle 50% of values, the line inside is the median, and the whiskers show the spread.

---

## Result / what I learned

- The File widget reads the column types and roles; the target (`correct`) and meta columns are set by the header hints.
- Different charts suit different data: a Distributions bar chart for categories, a histogram for a numeric column, a scatter plot for the relationship between two numeric columns, and a box plot to compare a numeric column across groups.
- Visualising the data before modelling shows which features are likely to be useful.
