# Adding CBSE Class 12 AI concepts to Adaptive Study OS

The app as it stands uses very little of what a CBSE AI project is marked on. That was deliberate: the spec asked for rule-based scheduling with no model training, so there's no dataset, no trained model and no evaluation metrics. For a Class 12 AI project, examiners will want exactly those. This plan shows how to add them without breaking what already works.

> **Check this against your syllabus.** This is based on an understanding of the CBSE Class 12 AI syllabus (subject code 843). Its units are roughly:
>
> - Python Programming-II
> - Data Science Methodology
> - Making Machines See (computer vision)
> - AI with the Orange data-mining tool
> - Big Data and Data Analytics
> - Neural Networks
> - Generative AI
> - Data Storytelling
>
> There's also the capstone project, built around the AI project cycle and model evaluation. CBSE revises this every year, so compare with your current curriculum document or ask your teacher.

## The big idea: rule-based baseline vs trained models

Keep the current rule-based engine as the **baseline**. Add trained models next to it and **compare them with proper metrics**. "Our ML model predicts quiz results better than the formula: F1 0.81 vs 0.74" makes a strong project. It covers training data, modelling, evaluation and explainability in one story.

## Suggested changes, mapped to syllabus units

| # | Change | What it is | Syllabus link |
|---|---|---|---|
| 1 | **Predict whether a student will get the next question right** | Train a classifier on features: question difficulty, past accuracy on the topic, days since last practice, self-rating, confidence, time spent. It replaces or competes with the current mastery formula. | Supervised learning, train/test split, cross-validation, accuracy / precision / recall / F1, confusion matrix |
| 2 | **Compare models** | Logistic regression vs decision tree vs a small neural network (sklearn `MLPClassifier`) vs the current formula. Show overfitting, learning curves and the effect of hidden layers and activations. | Neural networks, model evaluation |
| 3 | **Predict study time needed** | A regression model predicting how many minutes a topic takes, from difficulty, mastery and past session data. It feeds the planner instead of the fixed estimate. | Regression, MAE / MSE / RMSE / R² |
| 4 | **Training data** | A **synthetic student simulator**: each simulated student has a hidden "true" ability per topic, and answers are generated from it (the item response theory idea). That gives labelled data with known ground truth, so you can measure how well each model recovers it. Optionally add real anonymised data from classmates, with consent. | Data acquisition, data quality, bias, ethics |
| 5 | **Clustering study patterns** | k-means on behaviour data (consistency, session length, skip rate) to find patterns like "steady", "last-minute" or "irregular". It describes habits only, never labels people. | Unsupervised learning, ethics |
| 6 | **NLP pipeline** | (a) Upgrade materials processing to show the classic pipeline visibly: tokenisation, stopword removal, stemming/lemmatisation, bag of words, **TF-IDF** keywords. (b) A **Naive Bayes / TF-IDF text classifier** that *suggests* a mistake category from your note ("I mixed up sin and cos" → "formula/method"). The student confirms it, keeping the "never auto-assign" rule. | NLP, text classification |
| 7 | **RAG: "Ask my notes"** | Split uploaded notes into chunks, retrieve the relevant ones (TF-IDF/BM25 first, embeddings as an extension), and have Claude answer **with citations** to the page. Show retrieval quality and a demo where answering *without* retrieval makes things up. | Generative AI, hallucination, grounding, prompt engineering |
| 8 | **Computer vision: handwritten notes** | Photograph your handwritten summary (already a task in the plan). OpenCV preprocessing (greyscale, thresholding, deskew), then OCR, then check which key terms you covered. It also fixes the current "no OCR for scanned PDFs" gap. | Making machines see, image processing |
| 9 | **Orange export** | A "Download anonymised dataset (CSV)" button, so the same models can be rebuilt and visualised in Orange (confusion matrix, ROC). | AI with Orange |
| 10 | **Notebooks** | A `notebooks/` folder with NumPy/Pandas/Matplotlib exploration of the dataset: cleaning, distributions, correlations. | Python-II, data exploration |
| 11 | **Analytics framing** | Describe the existing features using the four types of analytics: dashboard = descriptive, SWOT = diagnostic, ML = predictive, planner = prescriptive. Little code needed. | Big Data and Data Analytics |
| 12 | **Data storytelling** | Turn the analytics page and the project report into narrative charts ("why my plan changed"). | Data storytelling |
| 13 | **Model card and ethics** | A short document per model: data used, metrics, limitations, bias checks (does it work equally well for weak and strong students?), privacy. | AI ethics |

## Report structure

The report can follow the Data Science Methodology stages one by one, with the AI project cycle as the overall frame:

1. Business understanding
2. Analytic approach
3. Data requirements
4. Data collection
5. Data understanding
6. Data preparation
7. Modelling
8. Evaluation
9. Deployment
10. Feedback

## What to prioritise

If time is limited, these four cover the most units for the effort:

1. **#4 + #1 + #2: simulator data, the next-question classifier and the model comparison.** This is the core ML story with real metrics.
2. **#7 RAG "Ask my notes".** Generative AI and RAG, with a clear demo.
3. **#6 the NLP pipeline and the mistake-category suggester.** Classic NLP that examiners recognise.
4. **#8 handwritten-note OCR.** Computer vision tied to an existing feature.

Then #9 and #10 (Orange export, notebooks) are cheap wins for the practical and the viva.

## Design rules to keep

- **Fallback:** trained models advise, and the rule-based engine stays as a fallback.
- **Explainability:** every prediction is explained, for example by showing feature importance.
- **Honest labelling:** synthetic data is clearly labelled as synthetic.

## Open questions

1. **Which of these to build?** Suggested: the top four plus Orange export and notebooks.
2. **When is the submission or viva?** That decides how deep to go, for example a neural network comparison versus logistic regression only.
