# Practical-file programs: CBSE Class 12 AI (843), session 2026-27

This folder holds the practical-file programs for the Adaptive Study OS capstone: Jupyter notebooks (Python), step-by-step Orange Data Mining guides, Excel activities and a data story.

The official practical file needs **at least 6 Python programs, at least 3 Orange programs and at least 1 data story** that uses all the steps of data storytelling, with screenshots of the steps and outputs. This folder has 8 Python programs (including the data story), 6 Orange programs and 3 optional extras.

> **All data here is synthetic.** It comes from the project's student simulator, not from real students. Every row carries `source = synthetic`. The mistake notes for the word cloud are synthetic too.

## Install

**Option 1: Anaconda** (the CBSE lab list specifies it). Install [Anaconda](https://www.anaconda.com/download). It already includes NumPy, Pandas, Matplotlib, scikit-learn and Jupyter.

**Option 2: pip**

```
pip install numpy pandas matplotlib scikit-learn jupyter
```

Extras, only if you need them:

| For | Install |
|---|---|
| P7 (TensorFlow) | `pip install tensorflow`, or run P7 in **Google Colab** (colab.research.google.com), which already has TensorFlow. Upload the notebook with **File → Upload notebook**. |
| Excel workbook script | `pip install openpyxl` |
| Orange programs | [Orange Data Mining](https://orangedatamining.com/download/) (or `conda install -c conda-forge orange3`). O4 needs the **Text** add-on and O5 the **Image Analytics** add-on (**Options → Add-ons…**). |

## Run

1. Open a terminal **in this `notebooks/` folder**. The notebooks use paths relative to it.
2. Start Jupyter: `jupyter notebook` (or open the folder in JupyterLab or VS Code).
3. Open a notebook and choose **Run → Run All Cells** (or Kernel → Restart & Run All).

**Which data is used?** Each notebook loads `../backend/ml/data/responses.csv` (the full project dataset made by the simulator) if it exists, and otherwise the small `data/sample_responses.csv` that ships with this folder. The first output line says which one was used. For the final practical file, generate the project dataset first, so your outputs show the real numbers.

**Prepare the Orange files:**

```
python prepare_orange_csv.py         # writes data/responses_orange.csv with Orange header hints
python excel/make_u2_metrics.py      # optional: rebuilds excel/U2_metrics.xlsx from the data
```

`responses_orange.csv` uses Orange's one-line header: `cD#correct` makes `correct` the discrete **target (class)**, and `mS#student_id`, `mD#source` and `mC#true_ability` are **meta** columns (shown but not used for learning). `true_ability` is the simulator's hidden truth, so using it as a feature would be cheating.

The notebooks are saved **without outputs**. Run them yourself so that the outputs in your practical file are your own.

## Practical-file index

| # | Program | File | Official requirement it meets | Syllabus unit |
|---|---|---|---|---|
| P1 | Create a DataFrame from a sequence; display it, first 5 and last 10 records, count missing values | `P1_dataframe_basics.ipynb` | Python program (official sample 1) | U1 Python Programming-II |
| P2 | Read a CSV, statistical functions, check and fill missing values, export a cleaned CSV | `P2_csv_and_missing_values.ipynb` | Python program (official sample 2) | U1 Python-II; U2 Data Science Methodology (data preparation) |
| P3 | NumPy operations on topic-accuracy arrays | `P3_numpy_operations.ipynb` | Python program | U1 Python-II (NumPy) |
| P4 | Evaluate a model: logistic regression, confusion matrix, accuracy / precision / recall / F1 by hand vs sklearn, MSE / RMSE | `P4_evaluate_a_model.ipynb` | Python program (official sample 3: evaluate a model) | U2 Data Science Methodology (model evaluation) |
| P5 | Linear regression with a train-test split; MSE, RMSE, R² and a plot | `P5_linear_regression_train_test_split.ipynb` | Python program (optional sample: train-test split in linear regression) | U2 Data Science Methodology |
| P6 | Neural network (`MLPClassifier`): layers, weights, bias, activation, 1 vs 2 hidden layers, learning curve and overfitting | `P6_neural_network_mlp.ipynb` | Python program | U6 Neural Networks |
| P7 | TensorFlow model that converts Celsius to Fahrenheit: loss plot, prediction for 100 °C, learnt weight ≈ 1.8 and bias ≈ 32 | `P7_tensorflow_celsius_to_fahrenheit.ipynb` | Python program (Unit 6 activity, evaluated in practicals) | U6 Neural Networks |
| P8 | **Data story:** "Why do some students' study plans keep changing?" (Freytag's pyramid, chart choice by data type, ethics) | `P8_data_story.ipynb` | **Data story** using all the steps of data storytelling | U8 Data Storytelling |
| O1 | Data visualisation step by step: Data Table, Distributions, Scatter Plot, Box Plot | `orange/O1_visualisation.md` + `.ows` | Orange program (official sample: data visualisation) | U4 AI with Orange |
| O2 | Classification: Logistic Regression, Tree, kNN, Neural Network, Predictions | `orange/O2_classification.md` + `.ows` | Orange program (official sample: classification) | U4 AI with Orange; U6 |
| O3 | Evaluating a classification model: Test and Score, Confusion Matrix, ROC Analysis | `orange/O3_evaluation.md` + `.ows` | Orange program (official sample: evaluating a classification model) | U4 AI with Orange; U2 |
| O4 | Word frequencies with a Word Cloud of mistake notes | `orange/O4_word_cloud.md` | Orange program (official sample: word cloud) | U4 AI with Orange (NLP) |
| O5 | Image analytics: Import Images → Image Embedding → Distances → Hierarchical Clustering | `orange/O5_image_analytics.md` | Orange program (official sample: image analytics) | U4 AI with Orange; U3 Making Machines See |
| O6 | Data analytics on the full dataset: descriptive, diagnostic, predictive, prescriptive | `orange/O6_big_data_analytics.md` | Orange program (Unit 5 practical) | U5 Big Data and Data Analytics |
| E1 | *Optional:* MSE and RMSE from actual vs predicted, with Excel formulas | `excel/U2_metrics.xlsx` (sheet `MSE_RMSE`), guide `excel/README.md` | Unit 2 activity | U2 Data Science Methodology |
| E2 | *Optional:* accuracy, precision, recall and F1 from a confusion matrix, with Excel formulas | `excel/U2_metrics.xlsx` (sheet `Confusion_Matrix`) | Unit 2 activity | U2 Data Science Methodology |
| T1 | *Optional:* classification and regression in TensorFlow Playground | `tensorflow_playground.md` | Unit 6 activity | U6 Neural Networks |

Minimum met: Python **P1–P7** (7 ≥ 6), Orange **O1–O6** (6 ≥ 3), data story **P8** (1).

The `.ows` files for O1–O3 open directly in Orange (**File → Open**); you only need to choose the CSV in the File widget. They were saved with Orange 3.40. Build the workflows yourself as well: the lab test checks your own skill.

## Automated checks (for developers)

`tests/` holds a separate test suite, with its own `pyproject.toml` so the backend test run stays fast. It needs [uv](https://docs.astral.sh/uv/) and the project dataset `backend/ml/data/responses.csv`. From the repo root:

```
cd notebooks/tests && uv run pytest
```

It works in a temporary copy of this folder, so no committed file is changed, and checks that:

- every notebook P1–P8 runs top to bottom without a cell error on the full project dataset (each cell may take up to 15 minutes; set `NOTEBOOK_CELL_TIMEOUT` in seconds to change that);
- P7 still runs to the end when TensorFlow is missing (the test hides it even if it is installed). To run P7's Keras cells as well, use `uv run --group tensorflow pytest`;
- `prepare_orange_csv.py` writes the Orange header row and one row per dataset row, and the committed `data/responses_orange.csv` is up to date;
- `excel/make_u2_metrics.py` writes **formulas**, not values, for MSE, RMSE, accuracy, precision, recall and F1;
- each `orange/*.ows` file is valid XML with nodes and links that point at real nodes.

The whole suite takes about 5 minutes. Almost all of that is P6's learning-curve cell, which trains five large networks on the full dataset; the other notebooks take a few seconds each.

## Put screenshots in your practical file

For every program, paste into the practical file:

1. the **aim** and the **steps** (from the notebook's first cell or the guide);
2. screenshots of the **code and its output** (for notebooks), or of each widget where a guide says **📸 Take a screenshot here**;
3. the **result / what I learned** in your own words.

Take the screenshots after running on the full project dataset, and make sure the output that says which data file was used is visible at least once.

## Folder contents

```
notebooks/
├── P1_…P8_*.ipynb             Python programs (saved without outputs)
├── prepare_orange_csv.py      makes data/responses_orange.csv for Orange
├── tensorflow_playground.md   optional Unit 6 guide
├── data/
│   ├── sample_responses.csv   small synthetic fallback dataset (same columns as the project dataset)
│   ├── responses_orange.csv   Orange version (regenerate with prepare_orange_csv.py)
│   └── mistake_notes.csv      160 synthetic mistake notes for the word cloud
├── orange/                    O1–O6 guides, O1–O3 .ows workflows
├── excel/                     U2_metrics.xlsx, the script that builds it, and a guide
└── tests/                     automated checks for developers (not part of the practical file)
```
