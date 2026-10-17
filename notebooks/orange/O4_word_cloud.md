# Orange program O4: Word frequencies and a Word Cloud of mistake notes

**Aim:** To load short notes that students wrote about their quiz mistakes, clean the text, and show the most frequent words in a Word Cloud.

**Syllabus unit:** Unit 4: AI with Orange Data Mining Tool (word frequencies with a Word Cloud). This is how Class 12 covers natural language processing.

**Data:** `notebooks/data/mistake_notes.csv`: 160 short, **synthetic** mistake notes (written by a generator, not by real students). Columns:

| Column | Meaning |
|---|---|
| `note_id` | N001, N002, … |
| `source` | always `synthetic` |
| `category` | formula, concept, calculation, careless, or misread question |
| `note` | the text, for example "mixed up sin and cos in integrals" |

**Widget chain**

```
Corpus ──► Corpus Viewer
   └────► Preprocess Text ──► Word Cloud
                         └──► Select Rows (category = careless) ──► Word Cloud
```

---

## Step 0: Install the Text add-on (once)

Word Cloud is part of the **Text** add-on.

1. In Orange, open **Options → Add-ons…**
2. Tick **Text** and click **OK**. Restart Orange when asked.
3. A new **Text Mining** group appears on the left.

## Step 1: Load the notes as a Corpus

1. Drag a **Corpus** widget (Text Mining group) onto the canvas.
2. Open it, click the folder icon and choose `mistake_notes.csv`.
3. Under **Used text features**, keep only `note`. Move `note_id`, `source` and `category` to **Ignored text features** if they are there.
4. Connect **Corpus → Corpus Viewer** and read a few notes.

📸 **Take a screenshot here:** the Corpus widget with `note` as the used text feature.

## Step 2: Clean the text with Preprocess Text

1. Add **Preprocess Text** and connect **Corpus → Preprocess Text**.
2. Keep or add these steps, in this order:
   - **Transformation:** Lowercase.
   - **Tokenization:** Word Punctuation (splits the note into words).
   - **Filtering:** Stopwords (English), to remove "the", "in", "a", "to"…
3. Optionally add **Normalization → Lemmatizer**, so "mistakes" and "mistake" count as one word.

📸 **Take a screenshot here:** the Preprocess Text steps.

## Step 3: The Word Cloud

1. Add **Word Cloud** and connect **Preprocess Text → Word Cloud**.
2. Bigger words appear more often. The table on the left lists each word with its **frequency (weight)**.
3. Adjust **Color words** and **Word tilt** if you like.

📸 **Take a screenshot here:** the Word Cloud and the word-frequency table.

## Step 4: A word cloud for one category

1. Add **Select Rows** (Data group) between **Preprocess Text** and a second **Word Cloud**.
2. Set the condition `category` **is** `careless`.
3. Compare this cloud with the full one. Try `formula` and `misread question` too.

📸 **Take a screenshot here:** the word cloud for one category.

---

## Result / what I learned

- Text must be turned into tokens (words) and cleaned before a computer can count it: lowercasing, tokenisation and stopword removal.
- A word cloud shows word frequency visually: the most common words are the biggest.
- Different mistake categories use different words ("formula", "wrong", "misread", "rushed"), which is why a text classifier could later *suggest* a category. In the app, the student always confirms the category; it is never assigned automatically.
- The notes are synthetic, so the cloud shows the patterns of the generator, not real students' words.
