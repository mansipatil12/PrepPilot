# Unit 7: Generative AI (class revision notes)

These are our class revision notes for the Generative AI unit. Upload this file on the
Materials page, then try it on the "Ask my notes" page.

## What is generative AI?

Generative AI refers to models that create new content, such as text, images, audio or code,
that looks like the data they were trained on. A large language model (LLM) is a generative
model trained on a huge amount of text to predict the next word (token) in a sequence. By
repeating that prediction many times it can write whole paragraphs. Examples include chatbots
that answer questions, tools that summarise documents and tools that draft code.

## Generative vs discriminative models

A discriminative model learns the boundary between classes. It answers "which label fits this
input?", for example whether an email is spam or not, or whether a student will get the next
question right. Logistic regression and decision trees used as classifiers are discriminative.
A generative model learns what the data itself looks like, so it can produce new examples. An
LLM writing an answer is generative. In our project, the Model Lab classifier that predicts
right or wrong answers is discriminative, while "Ask my notes" uses a generative model to write
the answer.

## Hallucination

A hallucination is when a generative model produces text that sounds fluent and confident but
is false or unsupported. It happens because the model is predicting likely-sounding words, not
looking facts up. Hallucinations are most likely when the question is about something the
model never saw in training, such as a teacher's own rules, a local event or very recent news.
The model rarely says "I don't know" unless it is told to.

## Retrieval-augmented generation (RAG)

RAG reduces hallucination by grounding the model in trusted sources. The steps are: split the
documents into chunks, retrieve the chunks most relevant to the question (for example with
TF-IDF or BM25 keyword scoring), and give only those chunks to the model with an instruction to
answer from them and cite them. If the chunks don't contain the answer, the model should say
so. Citations let the reader check every claim against the original page.

## Ms. Iyer's TRACE checklist

Ms. Iyer's TRACE checklist is the five-step test our class uses before trusting any answer
from an AI tool. T stands for Trace the source: find where the claim came from. R stands for
Re-read the question: check the answer addresses what was actually asked. A stands for Ask
for the page: a good answer can point to a page or passage. C stands for Compare with a
second source. E stands for Explain it back: if you can't explain the answer in your own
words, you haven't checked it. Ms. Iyer awards 2 bonus marks in the practical file for every
AI answer that is checked with TRACE and logged with its page numbers.

## Ethics of generative AI

Key concerns are bias (the model repeats unfair patterns from its training data), privacy (do
not paste personal data into AI tools), copyright and plagiarism (AI-written work must be
declared), misinformation (hallucinated facts can spread), and environmental cost (training
large models uses a lot of energy). Responsible use means a human checks the output, the use
of AI is disclosed, and sources are cited.

## Prompt engineering

Prompt engineering is writing instructions that make a model's output more useful. Good
prompts give the model a role, clear context, the exact task, the format wanted and any
limits, for example "answer only from the sources below and cite them". Giving examples in the
prompt is called few-shot prompting.
