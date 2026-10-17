# AI concepts map: syllabus units → our project

This table maps every Part B unit of the 2026-27 curriculum (843, Class XII) to where it shows up in our project, and who explains it in the viva. Some units fit the project naturally and some only partly; where a fit is partial, we say so.

**Owners:** A = Student A (data, models, metrics, neural networks), B = Student B (generative AI, RAG, LLM ethics, the app), C = Student C (Python and Orange practicals, data story, methodology).

## Unit by unit

| Unit | Sub-topics (from the curriculum) | Where it appears in our project | How strongly | Explains |
|---|---|---|---|---|
| **U1 Python Programming-II** (practicals only) | NumPy and Pandas recap; importing and exporting CSV ↔ DataFrame; handling missing values; linear regression (advanced learners) | `notebooks/`: reading `backend/ml/data/responses.csv` into a DataFrame and writing results back to CSV, counting and filling the deliberately missing `self_rating` / `confidence` values, linear regression with a train-test split. The training code under `backend/ml/` is also Python with pandas and NumPy. | Strong | C (A for the training code) |
| **U2 Data Science Methodology** | The 10 steps; model validation techniques; evaluation metrics (accuracy, precision, recall, F1, MSE, RMSE) | [02-data-science-methodology.md](02-data-science-methodology.md) follows all 10 steps. Validation: train-test split by student and grouped 5-fold cross-validation. Metrics and confusion matrices in `backend/ml/artifacts/metrics.json`, shown on the **Model Lab** page. MSE / RMSE in the linear regression notebook. | Strong (the core of the project) | C (methodology), A (validation and metrics) |
| **U3 Making Machines See** | How machines see; the CV process (acquisition, preprocessing, feature extraction, analysis); applications; challenges; OpenCV (advanced learners); activity: **creating a website containing an ML model** | The website-with-an-ML-model activity: our Next.js site serves a trained scikit-learn model through the FastAPI backend (`backend/app/ml/predict.py`), shown on the topic card and the Model Lab page. **Handwritten notes page** (`/handwritten`, `backend/app/vision/ocr.py`): a photo of handwritten notes goes through all four CV stages with OpenCV and Tesseract OCR, and each stage's image is shown. | Yes | A (website with ML model); handwritten notes and CV theory: B |
| **U4 AI with Orange Data Mining** (practicals only) | Data mining; Orange interface and widgets; classification; evaluating a classifier; CV and NLP with Orange | Orange workflows and step-by-step guides from W4: load our `responses.csv`, visualise it, train classifiers, evaluate them with Test and Score and a Confusion Matrix, and a Word Cloud of mistake-note text. | Strong (in the practical file) | C |
| **U5 Big Data and Data Analytics** | What big data is; types; advantages and disadvantages; characteristics (the Vs); big data analytics; mining data streams; future trends | Our data is **not** big data (see the note below). We cover the unit through Orange data analytics in the practical file, and by framing the app's features as the four types of analytics. | Partial, covered honestly | C |
| **U6 Understanding Neural Networks** | Parts and components of a neural network; how it works; types; future and impact; TensorFlow / Keras activities | The MLP neural network (`MLPClassifier`) in our model comparison: input, hidden and output layers, weights and biases, activation function, backpropagation, learning curves for overfitting. Optional TensorFlow notebook (Celsius to Fahrenheit) in `notebooks/`. | Strong | A |
| **U7 Generative AI** | How generative AI works; generative vs discriminative models; applications; LLMs; future; ethical and social implications | **Ask my notes**: retrieval-augmented generation (BM25 retrieval + Claude) with page citations, and the side-by-side "without notes" demo of hallucination. The existing app also uses Claude to generate revision packs and practice questions from uploaded material, always labelled AI-generated. | Strong | B |
| **U8 Data Storytelling** | Elements of a story; why data stories work; Freytag's pyramid; types of data and charts; steps to create a data story; ethics in data storytelling | The data story notebook in `notebooks/`, structured with Freytag's pyramid. The Model Lab page's charts (baseline vs model, confusion matrix, fairness) tell the project's story visually. | Strong | C |

The capstone itself is documented with the cookbook's 12 steps in [01-project-logbook.md](01-project-logbook.md).

## Generative vs discriminative AI in our project

Our project has both kinds, which makes it a good example for Unit 7.

| | **Discriminative** | **Generative** |
|---|---|---|
| **Where** | The next-question classifier (Logistic regression) | Claude in Ask my notes, revision packs and practice questions |
| **What it learns** | The boundary between two classes: given these features, is the answer right (1) or wrong (0)? In maths terms, P(label given features). | Patterns in huge amounts of text, so it can produce new text one token at a time |
| **Output** | A probability and a yes/no label | New text: an answer, a question, a summary |
| **Trained by** | Us, on our dataset, in seconds | Anthropic, on a huge text corpus; we only use it through the API |
| **How we check it** | Metrics on test data: accuracy, precision, recall, F1, confusion matrix | Citations back to the student's own pages; the "without notes" comparison; labelling as AI-generated; validating generated questions before saving them |
| **Main risk** | Wrong predictions, unfairness between groups | Hallucination: confident text that isn't true |

In one sentence for the viva: **our classifier tells right answers from wrong ones; Claude writes new text.**

## Unit 3: how we cover it honestly

Our next-question model works on a table of numbers, not on images, so it isn't computer vision. Our computer vision is the handwritten-notes page.

What we do cover:

- **The curriculum activity "creating a website containing an ML model"** is a direct match. We trained a model, saved it with joblib, and our website calls it for live predictions. This is also what the unit's learning outcome "deploying machine learning models online" asks for.
- **The theory:** we can explain the four stages of the computer vision process (acquisition, preprocessing, feature extraction, analysis) and its challenges (privacy, bias, lighting and quality) in the viva.
- **Handwritten notes page:** the student photographs a handwritten summary, and the page shows each stage of the computer vision process:
  1. **Acquisition:** the photo is uploaded and checked to be a real JPEG or PNG.
  2. **Preprocessing:** OpenCV converts it to greyscale, resizes and denoises it, turns it into black and white (adaptive threshold) and straightens it (deskew).
  3. **Feature extraction:** Tesseract OCR finds the words, with a confidence score for each.
  4. **Analysis:** the words are compared with the topic's key terms (fuzzy matching tolerates OCR mistakes), showing which terms the notes cover and which are missing.
- **Scanned PDFs:** the same OCR now reads uploaded PDFs that have no text layer, and labels that text as possibly containing errors.
- **Honest limits:** we tested on computer-generated handwriting-style images (about 96% of words correct). Real handwriting will do worse. The photo isn't stored unless the student chooses to save it.

> ✍️ TEAM TO FILL: Test the page on 3–5 real handwritten pages from the team and record the accuracy here. Use the sample photo `backend/app/seed/handwritten_notes_sample.jpg` for the video if real photos read badly.

## Unit 5: how we cover it honestly

**Our app is not big data.** Big data means data so large, fast-moving or varied (volume, velocity, variety, and also veracity and value) that ordinary tools can't handle it. Our dataset is a single CSV file of 45,945 rows that fits on any laptop and opens in pandas or Orange in seconds.

How we cover the unit:

1. **Orange data analytics** in the practical file: the curriculum's practical for this unit is "performing big data analytics with Orange", and we do the analytics steps on our dataset in Orange.
2. **The four types of analytics, using our own app:**

   | Type | Question it answers | In our app |
   |---|---|---|
   | Descriptive | What happened? | Dashboard and weekly review: study time, tasks done, quiz scores |
   | Diagnostic | Why did it happen? | Analytics page: rule-based SWOT and behaviour observations, each with its evidence; calibration (over/underconfident topics) |
   | Predictive | What will happen? | The trained classifier: chance you'll get the next question right |
   | Prescriptive | What should we do? | The planner: what to study on which day |

3. **Mining data streams, as an analogy:** every graded answer arrives one at a time and updates the student's mastery estimate and, if it changes a lot, the plan. That's the idea of processing data as it streams in, at a tiny scale. We'd say "it's like a stream", not "it's a big data stream".
4. **What would make it big data:** if the app had millions of students answering every second, we'd need distributed storage and processing. We can discuss that as a future trend.

## Practical file links

| Practical file requirement | From our project |
|---|---|
| At least 6 Python programs | Notebooks in `notebooks/` (DataFrame basics, CSV import/export, missing values, statistics, model evaluation, linear regression with a train-test split) |
| At least 3 Orange programs | Orange workflows: data visualisation, classification, evaluating the classifier, word cloud |
| At least 1 data story | The data story notebook (Freytag's pyramid) |

> ✍️ TEAM TO FILL (Student C): Once the notebooks and Orange workflows are final, list the exact file names here, with one line each on what they show, and tick which ones are in the printed practical file.
