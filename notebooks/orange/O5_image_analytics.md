# Orange program O5: Image analytics (grouping similar images)

**Aim:** To load a folder of images into Orange, turn each image into numbers with an image embedder, measure how similar the images are, and group them with hierarchical clustering.

**Syllabus unit:** Unit 4: AI with Orange Data Mining Tool (image analytics). Links to Unit 3 (Making Machines See).

**Data:** a small folder of images **that you supply**, for example 15–30 photos of 3 kinds of things (pens, books, bottles), or photos of handwritten notes vs printed pages vs diagrams. Put each kind in its own sub-folder (`images/pens`, `images/books`, …) so Orange can label them. Only use photos you took yourself or are free to use, and **no photos of people** without their permission.

**Widget chain**

```
Import Images ──► Image Embedding ──► Distances ──► Hierarchical Clustering ──► Image Viewer
```

---

## Step 0: Install the Image Analytics add-on (once)

1. **Options → Add-ons…**, tick **Image Analytics**, click **OK** and restart Orange.
2. A new **Image Analytics** group appears.

## Step 1: Import the images

1. Drag **Import Images** onto the canvas and choose your `images` folder.
2. Orange lists every image. Sub-folder names become a **category** column.
3. Connect it to an **Image Viewer** to check the images loaded.

📸 **Take a screenshot here:** Import Images showing the number of images found.

## Step 2: Turn images into numbers with Image Embedding

1. Add **Image Embedding** and connect **Import Images → Image Embedding**.
2. Choose an **Embedder**:
   - **SqueezeNet (local)** works offline;
   - the others (for example Inception v3) send the images to a server and need the internet.
3. Each image becomes a row of numbers (features) taken from a deep neural network that was already trained on millions of images.

📸 **Take a screenshot here:** the Image Embedding widget with the chosen embedder.

## Step 3: Measure similarity with Distances

1. Add **Distances** (Unsupervised group) and connect **Image Embedding → Distances**.
2. Choose **Cosine** distance, which works well for embeddings. Small distance = similar images.

## Step 4: Group the images with Hierarchical Clustering

1. Add **Hierarchical Clustering** (Unsupervised group) and connect **Distances → Hierarchical Clustering**.
2. A **dendrogram** (tree diagram) appears. Images that join low down are the most similar.
3. Under **Annotations**, choose the image name or category so you can read the labels.
4. Drag the cut-off line, or choose **Top N: 3**, to make 3 clusters.

📸 **Take a screenshot here:** the dendrogram with clusters marked.

## Step 5: Look at the clusters

1. Connect **Hierarchical Clustering → Image Viewer**. It shows the images in the selected cluster.
2. Click different clusters in the dendrogram and check whether each cluster holds one kind of object.

📸 **Take a screenshot here:** the Image Viewer showing one cluster.

---

## Result / what I learned

- A computer sees an image as numbers. An embedder (a pre-trained neural network) turns each image into a list of useful features.
- Distances measure how alike two images are, and hierarchical clustering groups the most alike images together without being told the labels (unsupervised learning).
- If the clusters match the sub-folders, the embedder has captured what makes the objects different. Mistakes usually come from similar colours, backgrounds or angles.
- Online embedders send images to a server, which is a privacy point to think about.
