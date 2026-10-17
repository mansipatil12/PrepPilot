# Excel activities for Unit 2 (model evaluation)

`U2_metrics.xlsx` has two sheets. Every result is a **live Excel formula**, so if you change a yellow input cell, the blue result cells update.

| Sheet | Activity |
|---|---|
| `MSE_RMSE` | MSE and RMSE from 20 rows of actual vs predicted values |
| `Confusion_Matrix` | Accuracy, precision, recall and F1 from a 2×2 confusion matrix |

The numbers come from the project's **synthetic** dataset. To rebuild the file from the data (for example after the real dataset is generated), run this from the `notebooks/` folder:

```
pip install openpyxl pandas
python excel/make_u2_metrics.py
```

For the practical file, build the sheets **yourself in Excel** with the steps below, and paste screenshots that show the formulas (**Formulas → Show Formulas**, or Ctrl + `) and the results.

---

## Sheet 1: MSE and RMSE

1. In row 4 type the headings: `Row`, `Difficulty`, `Actual time (s)`, `Predicted time (s)`, `Error`, `Squared error` (columns A to F).
2. In rows 5 to 24 type 20 pairs of actual and predicted values in columns C and D (copy them from `U2_metrics.xlsx` or from the dataset).
3. In **E5** type `=C5-D5` (the error). In **F5** type `=E5^2` (the squared error).
4. Select E5:F5 and drag the fill handle down to row 24.
5. Below the table, type the results:

| Label (column A) | Formula (column B) |
|---|---|
| Number of rows (n) | `=COUNT(C5:C24)` |
| Sum of squared errors | `=SUM(F5:F24)` |
| MSE | `=AVERAGE(F5:F24)` |
| RMSE | `=SQRT(B29)` (the cell holding the MSE) |
| Check: MSE with SUMXMY2 | `=SUMXMY2(C5:C24,D5:D24)/COUNT(C5:C24)` |

📸 **Take a screenshot here:** the sheet with formulas shown, and again with the values.

**Remember:** MSE = average of (actual − predicted)², and RMSE = √MSE. RMSE is in the same unit as the data (seconds), so it is easier to explain: "a typical prediction is off by about this many seconds".

## Sheet 2: Metrics from a confusion matrix

1. Lay out the matrix:

| | B | C |
|---|---|---|
| **4** | Predicted: wrong (0) | Predicted: right (1) |
| **5** (Actual: wrong) | TN | FP |
| **6** (Actual: right) | FN | TP |

2. Type the four counts into B5, C5, B6 and C6.
3. Type the formulas:

| Cell | Metric | Formula |
|---|---|---|
| B8 | Total | `=SUM(B5:C6)` |
| B9 | Accuracy | `=(C6+B5)/B8` |
| B10 | Precision | `=C6/(C6+C5)` |
| B11 | Recall | `=C6/(C6+B6)` |
| B12 | F1 score | `=2*B10*B11/(B10+B11)` |

📸 **Take a screenshot here:** the sheet with formulas shown, and again with the values.

**Check:** the counts in `U2_metrics.xlsx` come from the app's baseline formula. Python program P4 calculates the same four metrics by hand for the trained model, and Orange program O3 shows them in Test and Score.
