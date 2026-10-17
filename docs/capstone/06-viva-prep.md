# Viva preparation

The viva (5 marks) is based on the **capstone project and the practical file**, and every one of us must be able to explain our own part. Below are about 40 questions we think are likely, with short answers in our own words. They're grouped by who should answer, but **everyone should read all of them**, because the examiner can ask anyone anything.

How to use this:

- Don't memorise the answers word for word. Understand them and say them your way.
- Practise in pairs: one asks, one answers without looking, then swap.
- If you don't know something, say what you do know and be honest. "I'm not sure, but I think…" is better than bluffing.
- Have the app, the Model Lab page and the notebooks open during the viva, if allowed, so you can *show* things.

Numbers like `0.78` come from `metrics.json` (see [PLACEHOLDERS.md](PLACEHOLDERS.md)). Learn the real ones.

---

## Whole team (anyone may be asked)

**1. What problem does your project solve?**
Students preparing for boards often spend their limited time re-studying what they already know. Our app measures what a student can actually answer, predicts where they're likely to slip up, and plans their days around that.

**2. Which SDG is it aligned to, and why?**
SDG 4, Quality Education. Target 4.1 is about effective learning outcomes in school, and our app helps students get more learning out of the same hours. Target 4.4 is about relevant skills. It also helps with equity: tutors give personal guidance to students who can afford them, and our app gives some of that for free.

**3. Where is the AI in your project? Isn't a planner just rules?**
The planner itself is rules, on purpose, so it's predictable and safe. The AI is in two places: a trained classifier that predicts whether a student will get the next question on a topic right, and Ask my notes, which uses a large language model (Claude) with retrieval to answer questions from the student's own notes.

**4. Why does AI fit this problem?**
The cookbook says AI fits when you need to find patterns in data to make decisions, like a recommender. Whether someone gets the next question right depends on several things at once: difficulty, past accuracy, time since practice, confidence. A model can learn how those combine from data, which is hard to do with a hand-written rule.

**5. How did you protect privacy?**
Our main data is synthetic, so it's about pretend students. For any real data, we take written consent first, and we remove names, emails and account IDs. Real students get a salted hash instead of an ID, which can't be turned back into who they are. We don't train on free text. Only the team sees it, and we delete it after marking. In the app, nobody can see another student's records.

**6. What did each of you do?**
Student A built the data simulator, trained and evaluated the models, and the Model Lab page. Student B built Ask my notes and handled the generative AI side and the app demo. Student C did the notebooks, the Orange workflows, the data story, the documentation and the video. We all did user testing.

> ✍️ TEAM TO FILL: Each of you, add one sentence about the part you're proudest of, in your own words.

---

## Student A: data, models, metrics, neural networks

**7. What data did you use, and why synthetic?**
We built a simulator of 300 pretend students, giving 45,945 graded answers. Each pretend student has a hidden "true ability" per topic, and their answers are generated from it. We used synthetic data because we didn't have thousands of real answers, and collecting them from classmates needs consent and time. A bonus is that we know the ground truth, so we can check whether the model learned something real.

**8. What are the limits of synthetic data?**
The model can only learn patterns we put into the simulator. Real students guess, get tired, have bad days, and learn differently. So our numbers show the method works, but the real-world accuracy would probably be lower and we'd need real data to know. That's why we label everything "synthetic".

**9. What are your features and your label?**
The label is `correct`: 1 if the answer was right, 0 if wrong. The features are question difficulty, number of earlier answers on the topic, accuracy on the topic so far, the old formula's mastery estimate, days since last practice, self-rating, confidence, and time spent.

**10. What is data leakage, and how did you avoid it?**
Leakage is when the model sees information it wouldn't have in real life, like the answer itself. We compute every feature only from answers *before* the one being predicted, and we never give the model `true_ability`, because a real app can't know it.

**11. How did you split the data?**
By student: 80% of the students for training and 20% for testing. If one student's answers were in both, the model could learn that student instead of general patterns, and the test score would look too good.

**12. What is cross-validation, and why did you use it?**
We split the training students into 5 groups, train on 4 and test on the 5th, and repeat 5 times so each group is tested once. Then we average the F1 scores. It shows whether the model is consistently good or just got lucky with one split. Our best model's CV F1 was 0.79 ± 0.005.

**13. What is a baseline, and why do you need one?**
A baseline is the simple method you compare against. Ours is the app's original hand-written mastery formula. Without a baseline, an F1 of 0.78 means nothing: is that good or bad? Comparing against the formula's 0.73 tells us whether training a model was actually worth it.

**14. What is a confusion matrix?**
A 2×2 table of what the model predicted against what really happened. True positives: predicted right, was right. True negatives: predicted wrong, was wrong. False positives: predicted right, but was wrong. False negatives: predicted wrong, but was right. For our best model: TN 1,549, FP 1,751, FN 981, TP 4,859.

**15. Why can accuracy be misleading?**
If most answers are correct, say 80%, a model that always says "correct" gets 80% accuracy without learning anything. In our data 64% of answers are correct. So we also look at precision, recall and F1.

**16. What's the difference between precision and recall?**
Precision: when the model says "you'll get it right", how often is it actually right? TP / (TP + FP). Recall: out of all the answers that really were right, how many did the model catch? TP / (TP + FN). F1 combines them: 2 × P × R / (P + R).

**17. Which matters more for you, precision or recall?**
A false positive tells a student "you'll be fine" on a topic they'd get wrong, so they might skip it. That's worse than a false negative, which only makes them revise something they already know. So precision matters a bit more for us, but we use F1 so neither gets ignored.

**18. What is overfitting, and how did you check for it?**
Overfitting is when a model memorises the training data instead of learning general patterns, so it does well on training data and badly on new data. We checked it three ways: learning curves (training F1 0.79 vs validation F1 0.79: a big gap means overfitting), cross-validation, and testing on students the model never saw. The decision tree's depth is also controlled (`max_depth`) so it can't grow a branch for every row.

**19. What is a neural network? Explain yours.**
It's layers of connected neurons. Each neuron multiplies its inputs by weights, adds a bias, and passes the result through an activation function. Ours is an MLP (multi-layer perceptron): an input layer with one neuron per feature, hidden layer(s), and one output neuron giving the probability of a correct answer. Ours: one hidden layer of 16 neurons with ReLU activation.

**20. What is an activation function, and why is it needed?**
It decides how strongly a neuron "fires". Examples: ReLU, which outputs max(0, x), and sigmoid, which squashes any number to between 0 and 1. Without activation functions, stacking layers would still just give a straight-line (linear) model, so the network couldn't learn curved patterns.

**21. How does a neural network learn?**
It makes predictions, measures how wrong they are with a loss function, and then uses backpropagation to work out how much each weight contributed to the error. It nudges each weight to reduce the error, and repeats this over many passes through the data (epochs).

**22. Which model won, and why do you think so?**
Logistic regression, with F1 0.78 vs the baseline's 0.73.

> ✍️ TEAM TO FILL (Student A): Add your own one-sentence reason why this model won. For example, if logistic regression beat the neural network: "our data is a small table with a fairly simple pattern, so a simpler model was enough and the neural network didn't have much extra to learn."

**23. How do you explain a prediction to a student?**
The card shows the main factors behind each prediction, like "low accuracy on this topic so far" or "not practised for a while". On the Model Lab page there's a feature-importance chart for the whole model. Our top features were the formula's mastery estimate and question difficulty.

> ✍️ TEAM TO FILL (Student A): Check how our code calculates feature importance and contributions for the best model (for example, the weights of logistic regression, the tree's split importance, or permutation importance, which shuffles one feature and sees how much the score drops) and write it here in one sentence.

**24. How did you check for bias?**
We measured accuracy and F1 separately for weak, average and strong students. If the model were much worse for weak students, it would give the worst advice to the students who need help most. Weak: F1 0.56; average: 0.77; strong: 0.89.

**25. Where is the ML model in the website? (Unit 3)**
We saved the trained model with joblib. The FastAPI backend loads it, builds the same features from the student's live history, and returns a probability, which the Next.js site shows on the topic card. If the model file is missing, it falls back to the formula and says so. This is the "website containing an ML model" activity in Unit 3.

---

## Student B: generative AI, RAG, LLM ethics, the app

**26. What is generative AI? How is it different from discriminative AI?**
Generative AI creates new content, like text or images. Discriminative AI tells classes apart. In our project, the classifier is discriminative: given the features, it decides right or wrong. Claude is generative: it writes new answers, questions and summaries.

**27. What is an LLM?**
A large language model is a neural network trained on a huge amount of text to predict the next word (token). Doing that very well lets it answer questions, summarise and write. We use Claude, made by Anthropic, through its API. We didn't train it.

**28. What is hallucination?**
When an LLM gives an answer that sounds confident and fluent but is false or made up. It happens because the model predicts likely-sounding text; it doesn't look facts up.

**29. What is RAG, and how does it reduce hallucination?**
Retrieval-augmented generation. Before asking the LLM, we search the student's notes for the most relevant passages and give only those to the model, with instructions to answer only from them and cite the page. So the answer is grounded in the student's own material, and they can check the page. If the notes don't cover it, it should say so instead of guessing. It reduces hallucination but doesn't make it impossible, which is why we show citations.

**30. How does your retrieval work?**
We split the notes into small chunks and rank them with BM25. BM25 scores a chunk higher when it contains the question's words, especially rare words, and it adjusts for chunk length so long chunks don't win just by being long. The top chunks go to Claude. Embeddings (meaning-based search) would be a possible upgrade.

**31. What does your "without notes" comparison show?**
We ask the same question with and without retrieval. Without notes, the model may give a generic or wrong answer with no source. With notes, it answers from the student's own pages and cites them. It's a live demo of why grounding matters.

> ✍️ TEAM TO FILL (Student B): Write down the exact question you use in the demo and what each side answered, so you can describe it in the viva.

**32. What is prompt engineering? Give an example from your project.**
Writing the instructions to an LLM carefully to get the output you want. Ours tells Claude to answer only from the given passages, cite the page for each point, and say clearly when the notes don't contain the answer.

> ✍️ TEAM TO FILL (Student B): Copy the key lines of the real prompt from the Ask my notes code here, so you can quote it.

**33. What are the ethical concerns with generative AI, and how did you handle them?**
Hallucination (we use retrieval and citations), over-trusting AI (we label all AI-generated text), privacy (see the next question), bias in what the model learned, and copyright. In the app, generated practice questions are saved as "generated" and can never be labelled as past-paper questions; the database itself blocks that. AI never decides the study plan.

**34. Does the student's data go to Anthropic?**
Yes, when Ask my notes or revision-pack generation is used with a real API key, the relevant parts of the uploaded notes are sent to the Anthropic API to get an answer. That's why students should only upload their own study notes, not personal information. Without an API key, the app runs in demo mode with mock or rule-based providers and shows a notice saying so.

**35. Why did you use Claude and not Gemini, like the syllabus activity?**
The syllabus uses Gemini as an example of an LLM API. The idea is the same: send a prompt, get generated text back. Our app was already built around Claude through Anthropic's official SDK, so we kept it.

**36. What are the main parts of the app?**
A Next.js website, a FastAPI backend in Python, and a PostgreSQL database. The backend has the rule-based planner, the trained model, and the providers for the LLM and video search. Students set up their syllabus, exams and study hours, take diagnostics, get a day-wise plan, study, and the plan adapts when their results change.

**37. What does "advisory only" mean?**
The trained model gives advice, but the deterministic rule-based planner makes the final plan and stays as a fallback. So if the model is wrong or missing, the app still works and a student's plan isn't broken by one bad prediction.

**37a. How does your handwritten-notes page follow the computer vision process?**
It follows the four stages. **Acquisition:** the student uploads a photo, and we check it really is a JPEG or PNG. **Preprocessing:** OpenCV makes it greyscale, resizes and denoises it, turns it black and white with an adaptive threshold, and straightens it. **Feature extraction:** Tesseract OCR finds the words and gives each a confidence score. **Analysis:** we compare the words with the topic's key terms and show which ones the notes cover and which are missing. The page shows the image after each stage.

**37b. Why convert to greyscale and black and white first?**
Colour doesn't help to read text, and it triples the data. A black-and-white image separates ink from paper clearly, so the OCR makes fewer mistakes. We use an *adaptive* threshold because phone photos have uneven lighting; one fixed cut-off would turn shadows black.

**37c. What are the limits and ethics of the handwriting reader?**
It was tested on computer-generated handwriting-style images (about 96% of words correct). Real messy handwriting does worse, and words with low confidence are highlighted so students don't trust them blindly. For privacy, the photo is not stored unless the student chooses to save it.

---

## Student C: Python and Pandas, Orange, data story, methodology

**38. How do you read a CSV into Pandas and write it back?**
`df = pd.read_csv("responses.csv")` to read it into a DataFrame, and `df.to_csv("cleaned.csv", index=False)` to write it. `df.head()` shows the first 5 rows, `df.tail(10)` the last 10, `df.info()` the columns and types, and `df.describe()` the statistics.

**39. How do you find and handle missing values?**
`df.isnull().sum()` counts the missing values in each column. Then you can drop rows with `df.dropna()`, or fill them, for example `df["self_rating"].fillna(df["self_rating"].median())`. In our data, `self_rating` and `confidence` are often missing on purpose, so we fill rather than drop, otherwise we'd lose a lot of rows.

**40. What are the steps of the Data Science Methodology?**
Business understanding, analytic approach, data requirements, data collection, data understanding, data preparation, modelling, evaluation, deployment, feedback. For us, for example: the analytic approach was binary classification with supervised learning, and evaluation used a train-test split by student and 5-fold cross-validation with accuracy, precision, recall and F1.

**41. What's the difference between MSE and RMSE?**
Both measure the error of a regression model. MSE is the average of the squared differences between actual and predicted values. RMSE is the square root of MSE, which puts it back into the same units as what you're predicting, so it's easier to understand. We used them in our linear regression program.

**42. Which Orange widgets did you use to build and evaluate a classifier?**
File to load our CSV, Data Table and Scatter Plot or Distributions to look at it, Logistic Regression, Tree and Neural Network as learners, Test and Score to compare them, and Confusion Matrix to see the errors. For text, Corpus, Preprocess Text and Word Cloud.

> ✍️ TEAM TO FILL (Student C): Check this against the workflows you actually built and change it to match. Be ready to build one live in the lab test.

**43. What is Freytag's pyramid, and how did you use it in your data story?**
It's a five-part story structure: exposition (set the scene), rising action (build up), climax (the turning point), falling action (what follows), and resolution (the ending). In our data story: the exposition is students wasting revision time; the rising action is what the data shows about difficulty, practice and accuracy; the climax is the trained model against the formula; the falling action is the fairness check and the limits; the resolution is what a student should do and what we'd do next.

> ✍️ TEAM TO FILL (Student C): Change this to match the data story you actually wrote, with the real chart for each stage.

**44. What makes a good data story? Any ethics?**
It combines data, visuals and narrative. Choose the right chart for the data (bar for comparing groups, line for change over time, histogram for distribution). Ethics: don't cherry-pick results, don't use misleading axes, say where the data came from (ours is synthetic) and what its limits are.

**45. Is your project "big data"?**
No. Big data is defined by volume, velocity and variety, and ours is a single CSV of 45,945 rows that runs on a laptop. We covered the unit with Orange analytics, and by describing our app with the four types of analytics: descriptive (dashboard), diagnostic (SWOT on the analytics page), predictive (our classifier) and prescriptive (the planner).

**46. How did you test the prototype with users?**
We tested with classmates, gave them tasks, let them explore without explaining, and noted where they got stuck and what they asked. Then they filled in a feedback form with the cookbook's questions, and we made changes.

> ✍️ TEAM TO FILL (Student C): Replace this with what really happened: how many testers, the main thing they found confusing, and one change you made because of it.

---

## Quick facts to know by heart

> ✍️ TEAM TO FILL: Once the placeholders are filled, everyone learns these.

| Fact | Value |
|---|---|
| SDG and targets | 4: Quality Education; 4.1 and 4.4 |
| Dataset size | 45,945 answers, 300 students, synthetic |
| Train / test students | 240 / 60 |
| Best model | Logistic regression |
| Best F1 vs baseline F1 | 0.78 vs 0.73 |
| Cross-validation | 5-fold, grouped by student; F1 0.79 ± 0.005 |
| Top features | the formula's mastery estimate, question difficulty |
| Retrieval method | BM25 over note chunks, answers by Claude with page citations |
