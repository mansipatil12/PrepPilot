# Placeholders

Values written as `{{NAME}}` in these documents must be replaced with real values before submission. Most come from **`backend/ml/artifacts/metrics.json`**, which the training script writes (its format is in `docs/AI_CONCEPTS_PLAN.md` §5.2).

To find any left over: `grep -rn "{{" docs/capstone/`

**Formatting:** write metrics to 2 decimal places (0.81) or as percentages (81%). Pick one style and use it everywhere, matching the Model Lab page. Write `POSITIVE_RATE` as a percentage ("72%"), because the sentences around it read that way.

In the paths below, `models[id=X]` means "the entry in the `models` list whose `id` is X", and `best` means `models[id=<best_model_id>]`. Confusion matrices are stored as `[[TN, FP], [FN, TP]]`.

## Dataset

| Placeholder | Source in `metrics.json` | Used in |
|---|---|---|
| `{{DATASET_ROWS}}` | `dataset.rows` | 01, 02, 03, 04, 06 |
| `{{DATASET_STUDENTS}}` | `dataset.students` | 01, 02, 03, 05, 06 |
| `{{SYNTHETIC_ROWS}}` | `dataset.synthetic_rows` | 01, 02, 03 |
| `{{REAL_ROWS}}` | `dataset.real_rows` (write 0 if none) | 01, 02, 03 |
| `{{TRAIN_STUDENTS}}` | `dataset.train_students` | 02, 03, 06 |
| `{{TEST_STUDENTS}}` | `dataset.test_students` | 02, 03, 06 |
| `{{POSITIVE_RATE}}` | `dataset.positive_rate` (share of rows with `correct = 1`) | 02, 03, 06 |
| `{{METRICS_GENERATED_AT}}` | `generated_at` | 03 |

## Best model

| Placeholder | Source in `metrics.json` | Used in |
|---|---|---|
| `{{BEST_MODEL_ID}}` | `best_model_id` | 03 |
| `{{BEST_MODEL_NAME}}` | `best.name` | 01, 02, 03, 04, 05, 06 |
| `{{BEST_ACCURACY}}` | `best.metrics.accuracy` | 03 |
| `{{BEST_PRECISION}}` | `best.metrics.precision` | 03 |
| `{{BEST_RECALL}}` | `best.metrics.recall` | 03 |
| `{{BEST_F1}}` | `best.metrics.f1` | 01, 02, 03, 04, 05, 06 |
| `{{BEST_ROC_AUC}}` | `best.metrics.roc_auc` | 03 |
| `{{BEST_CV_F1_MEAN}}` | `best.cv.f1_mean` | 03, 06 |
| `{{BEST_CV_F1_STD}}` | `best.cv.f1_std` | 03, 06 |
| `{{BEST_TN}}` | `best.confusion_matrix[0][0]` | 02, 03, 06 |
| `{{BEST_FP}}` | `best.confusion_matrix[0][1]` | 02, 03, 06 |
| `{{BEST_FN}}` | `best.confusion_matrix[1][0]` | 02, 03, 06 |
| `{{BEST_TP}}` | `best.confusion_matrix[1][1]` | 02, 03, 06 |
| `{{BEST_TRAIN_F1}}` | `best.learning_curve[-1].train_f1` (the last point, largest training size) | 02, 03, 06 |
| `{{BEST_VAL_F1}}` | `best.learning_curve[-1].val_f1` | 02, 03, 06 |
| `{{TOP_FEATURE_1}}` | `best.feature_importance`: the feature with the largest absolute `value` | 02, 03, 04, 06 |
| `{{TOP_FEATURE_2}}` | `best.feature_importance`: the second largest absolute `value` | 02, 03, 04, 06 |
| `{{F1_GAIN}}` | Calculated: `best.metrics.f1 − models[id=baseline_formula].metrics.f1` (can be negative; then say so honestly) | 02 |

When writing feature names into sentences, use plain words ("accuracy on the topic so far" for `prior_accuracy_topic`).

## Model comparison table

Each placeholder is `{{<MODEL>_<METRIC>}}`.

| Prefix | Model `id` |
|---|---|
| `BASELINE_` | `baseline_formula` |
| `LOGREG_` | `logistic_regression` |
| `TREE_` | `decision_tree` |
| `MLP_` | `mlp` |

| Suffix | Source |
|---|---|
| `ACCURACY` | `models[id=…].metrics.accuracy` |
| `PRECISION` | `models[id=…].metrics.precision` |
| `RECALL` | `models[id=…].metrics.recall` |
| `F1` | `models[id=…].metrics.f1` |
| `ROC_AUC` | `models[id=…].metrics.roc_auc` |
| `CV_F1_MEAN` | `models[id=…].cv.f1_mean` |
| `CV_F1_STD` | `models[id=…].cv.f1_std` |

The full list (28 placeholders, all used in 02; the `BASELINE_` ones also in 03, and `BASELINE_F1` in 01, 04, 05, 06):

`{{BASELINE_ACCURACY}}` `{{BASELINE_PRECISION}}` `{{BASELINE_RECALL}}` `{{BASELINE_F1}}` `{{BASELINE_ROC_AUC}}` `{{BASELINE_CV_F1_MEAN}}` `{{BASELINE_CV_F1_STD}}`
`{{LOGREG_ACCURACY}}` `{{LOGREG_PRECISION}}` `{{LOGREG_RECALL}}` `{{LOGREG_F1}}` `{{LOGREG_ROC_AUC}}` `{{LOGREG_CV_F1_MEAN}}` `{{LOGREG_CV_F1_STD}}`
`{{TREE_ACCURACY}}` `{{TREE_PRECISION}}` `{{TREE_RECALL}}` `{{TREE_F1}}` `{{TREE_ROC_AUC}}` `{{TREE_CV_F1_MEAN}}` `{{TREE_CV_F1_STD}}`
`{{MLP_ACCURACY}}` `{{MLP_PRECISION}}` `{{MLP_RECALL}}` `{{MLP_F1}}` `{{MLP_ROC_AUC}}` `{{MLP_CV_F1_MEAN}}` `{{MLP_CV_F1_STD}}`

If the baseline has no `cv` entry (it isn't trained), write "n/a (not trained)" for `BASELINE_CV_F1_MEAN` and `BASELINE_CV_F1_STD`.

## Fairness check

Each group is an entry in the `fairness` list, matched by its `group` value.

| Placeholder | Source in `metrics.json` | Used in |
|---|---|---|
| `{{FAIR_WEAK_N}}` | `fairness[group="weak students"].n` | 01, 02, 03 |
| `{{FAIR_WEAK_ACCURACY}}` | `fairness[group="weak students"].accuracy` | 01, 02, 03 |
| `{{FAIR_WEAK_F1}}` | `fairness[group="weak students"].f1` | 01, 02, 03, 06 |
| `{{FAIR_AVERAGE_N}}` | `fairness[group="average"].n` | 01, 02, 03 |
| `{{FAIR_AVERAGE_ACCURACY}}` | `fairness[group="average"].accuracy` | 01, 02, 03 |
| `{{FAIR_AVERAGE_F1}}` | `fairness[group="average"].f1` | 01, 02, 03, 06 |
| `{{FAIR_STRONG_N}}` | `fairness[group="strong students"].n` | 01, 02, 03 |
| `{{FAIR_STRONG_ACCURACY}}` | `fairness[group="strong students"].accuracy` | 01, 02, 03 |
| `{{FAIR_STRONG_F1}}` | `fairness[group="strong students"].f1` | 01, 02, 03, 06 |

## Not in `metrics.json`

| Placeholder | Where to get it | Used in |
|---|---|---|
| `{{MLP_ARCHITECTURE}}` | The MLP settings in the training code under `backend/ml/` (or `models[id=mlp].description`): hidden layer sizes, activation function, for example "one hidden layer of 16 neurons with ReLU activation" | 02, 06 |
| `{{DECISION_THRESHOLD}}` | The cut-off the training code uses to turn the baseline's mastery estimate into a yes/no prediction (often 0.5), in `backend/ml/` | 02 |
| `{{DEMO_PROBABILITY}}` | The percentage shown on the prediction card in the topic you use for the video demo; write it down when you record | 05 |
| `{{TEACHER_NAME}}` | Your AI teacher's name, as you'd address them (for example "Ms Rao") | 05 |

## Not a placeholder

`{{PLACEHOLDER}}` in `00-index.md` is just an example of the format; leave it.
