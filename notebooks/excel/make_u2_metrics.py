"""Build U2_metrics.xlsx: two Unit 2 evaluation activities using live Excel formulas.

Run from the notebooks/ folder:

    pip install openpyxl pandas
    python excel/make_u2_metrics.py

Sheet 1 "MSE_RMSE": 20 real rows from the dataset. Actual time spent vs a predicted time
    (the average time for that question's difficulty level). Error, squared error, MSE and RMSE
    are Excel formulas, so changing any number updates the results.
Sheet 2 "Confusion_Matrix": a 2x2 confusion matrix (counts from the baseline formula on the
    dataset). Accuracy, precision, recall and F1 are Excel formulas.

Only the input numbers are typed in; every result is a formula.
"""

import os

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

REAL_PATH = "../backend/ml/data/responses.csv"
SAMPLE_PATH = "data/sample_responses.csv"
OUT_PATH = "excel/U2_metrics.xlsx"

BOLD = Font(bold=True)
TITLE = Font(bold=True, size=14)
INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")    # light yellow: numbers you may change
RESULT_FILL = PatternFill("solid", fgColor="DDEBF7")   # light blue: formulas
THIN = Side(style="thin", color="999999")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def load():
    path = REAL_PATH if os.path.exists(REAL_PATH) else SAMPLE_PATH
    print("Using", path)
    return pd.read_csv(path), path


def mse_sheet(ws, df, path):
    data = df.dropna(subset=["time_spent_seconds"]).copy()
    # Predicted time = average time for the question's difficulty level (a very simple model)
    avg_by_diff = data.groupby("question_difficulty")["time_spent_seconds"].mean().round(1)
    sample = data.sample(n=20, random_state=7).sort_values("question_difficulty")
    sample["predicted"] = sample["question_difficulty"].map(avg_by_diff)

    ws["A1"] = "Unit 2 activity: MSE and RMSE from actual vs predicted values"
    ws["A1"].font = TITLE
    ws["A2"] = (f"Actual = time a student took to answer (seconds), from {os.path.basename(path)} (synthetic data). "
                "Predicted = the average time for that difficulty level.")
    headers = ["Row", "Difficulty", "Actual time (s)", "Predicted time (s)", "Error (Actual - Predicted)",
               "Squared error"]
    for col, h in enumerate(headers, start=1):
        c = ws.cell(row=4, column=col, value=h)
        c.font = BOLD
        c.border = BOX
        c.alignment = Alignment(wrap_text=True, horizontal="center")

    first = 5
    for i, (_, r) in enumerate(sample.iterrows()):
        row = first + i
        ws.cell(row=row, column=1, value=i + 1)
        ws.cell(row=row, column=2, value=int(r["question_difficulty"]))
        ws.cell(row=row, column=3, value=int(r["time_spent_seconds"])).fill = INPUT_FILL
        ws.cell(row=row, column=4, value=float(r["predicted"])).fill = INPUT_FILL
        ws.cell(row=row, column=5, value=f"=C{row}-D{row}").fill = RESULT_FILL
        ws.cell(row=row, column=6, value=f"=E{row}^2").fill = RESULT_FILL
        for col in range(1, 7):
            ws.cell(row=row, column=col).border = BOX
    last = first + len(sample) - 1

    results = [
        ("Number of rows (n)", f"=COUNT(C{first}:C{last})"),
        ("Sum of squared errors", f"=SUM(F{first}:F{last})"),
        ("MSE = sum of squared errors / n", f"=AVERAGE(F{first}:F{last})"),
        ("RMSE = square root of MSE", f"=SQRT(B{last + 5})"),
        ("Check: MSE with SUMXMY2", f"=SUMXMY2(C{first}:C{last},D{first}:D{last})/COUNT(C{first}:C{last})"),
    ]
    for i, (label, formula) in enumerate(results):
        row = last + 3 + i
        ws.cell(row=row, column=1, value=label).font = BOLD
        c = ws.cell(row=row, column=2, value=formula)
        c.fill = RESULT_FILL
        c.number_format = "0.00"
        c.border = BOX
    ws.cell(row=last + 9, column=1,
            value="Yellow cells are inputs you may change; blue cells are formulas and update automatically.")

    ws.column_dimensions["A"].width = 34
    for col in "BCDEF":
        ws.column_dimensions[col].width = 16
    return last


def confusion_sheet(ws, df):
    # Counts from the app's baseline formula: predict "right" when baseline_mastery >= 0.5
    pred = (df["baseline_mastery"] >= 0.5).astype(int)
    actual = df["correct"]
    tn = int(((pred == 0) & (actual == 0)).sum())
    fp = int(((pred == 1) & (actual == 0)).sum())
    fn = int(((pred == 0) & (actual == 1)).sum())
    tp = int(((pred == 1) & (actual == 1)).sum())

    ws["A1"] = "Unit 2 activity: accuracy, precision, recall and F1 from a confusion matrix"
    ws["A1"].font = TITLE
    ws["A2"] = ("Counts come from the app's baseline formula on the synthetic dataset "
                "(predict 'right' when baseline_mastery >= 0.5). Change the yellow counts to try your own.")

    ws["B4"] = "Predicted: wrong (0)"
    ws["C4"] = "Predicted: right (1)"
    ws["A5"] = "Actual: wrong (0)"
    ws["A6"] = "Actual: right (1)"
    for ref in ("B4", "C4", "A5", "A6"):
        ws[ref].font = BOLD
        ws[ref].border = BOX
    cells = {"B5": ("TN", tn), "C5": ("FP", fp), "B6": ("FN", fn), "C6": ("TP", tp)}
    for ref, (_, value) in cells.items():
        ws[ref] = value
        ws[ref].fill = INPUT_FILL
        ws[ref].border = BOX
        ws[ref].alignment = Alignment(horizontal="center")
    ws["D5"] = "TN = B5, FP = C5"
    ws["D6"] = "FN = B6, TP = C6"

    metrics = [
        ("Total", "=SUM(B5:C6)", "TP + TN + FP + FN"),
        ("Accuracy", "=(C6+B5)/B8", "(TP + TN) / Total"),
        ("Precision", "=C6/(C6+C5)", "TP / (TP + FP)"),
        ("Recall", "=C6/(C6+B6)", "TP / (TP + FN)"),
        ("F1 score", "=2*B10*B11/(B10+B11)", "2 x Precision x Recall / (Precision + Recall)"),
    ]
    ws["A7"] = "Metric"
    ws["B7"] = "Value"
    ws["C7"] = "Formula in words"
    for ref in ("A7", "B7", "C7"):
        ws[ref].font = BOLD
    for i, (name, formula, words) in enumerate(metrics):
        row = 8 + i
        ws.cell(row=row, column=1, value=name).font = BOLD
        c = ws.cell(row=row, column=2, value=formula)
        c.fill = RESULT_FILL
        c.border = BOX
        c.number_format = "0" if name == "Total" else "0.000"
        ws.cell(row=row, column=3, value=words)

    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 22
    ws.column_dimensions["C"].width = 44
    ws.column_dimensions["D"].width = 20
    return tn, fp, fn, tp


def main():
    df, path = load()
    wb = Workbook()
    ws1 = wb.active
    ws1.title = "MSE_RMSE"
    mse_sheet(ws1, df, path)
    ws2 = wb.create_sheet("Confusion_Matrix")
    tn, fp, fn, tp = confusion_sheet(ws2, df)
    wb.save(OUT_PATH)
    print(f"Wrote {OUT_PATH}  (confusion matrix TN={tn} FP={fp} FN={fn} TP={tp})")


if __name__ == "__main__":
    main()
