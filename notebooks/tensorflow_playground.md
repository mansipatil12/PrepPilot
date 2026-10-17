# Optional program: Neural networks in TensorFlow Playground

**Aim:** To train small neural networks in the browser on a classification problem and a regression problem, and see how layers, neurons, activation functions and the learning rate change what the network learns.

**Syllabus unit:** Unit 6: Neural Networks.

**Tool:** [playground.tensorflow.org](https://playground.tensorflow.org). It runs in the browser; nothing to install.

---

## The screen

| Part | What it is |
|---|---|
| **DATA** (left) | Choose the dataset, the ratio of training to test data, and the noise |
| **FEATURES** | The inputs: X₁, X₂, and extra ones such as X₁², sin(X₁) |
| **HIDDEN LAYERS** | Add or remove layers (+ / −) and neurons in each layer |
| **OUTPUT** (right) | The picture of what the network predicts, with the training and test loss |
| Top bar | Play/pause, epoch counter, **Learning rate**, **Activation**, **Regularization**, **Problem type** |

The lines between neurons are the **weights**: blue is positive, orange is negative, and thicker means larger.

## Part A: Classification

1. Set **Problem type: Classification**.
2. Choose the **Circle** dataset (the blue circle inside orange points).
3. Use only features **X₁** and **X₂**. Remove all hidden layers. Press **Play**.
   - A network with no hidden layer can only draw a straight line, so it cannot separate a circle. The test loss stays high.

📸 **Take a screenshot here:** no hidden layers, the network failing on the circle.

4. Add **1 hidden layer with 4 neurons**, activation **ReLU**. Press the reset button, then **Play**.
   - The network now bends its boundary around the circle. Watch the test loss fall.

📸 **Take a screenshot here:** 1 hidden layer solving the circle, with the test loss visible.

5. Try the **Spiral** dataset. Add a second hidden layer and more neurons, and try **Tanh**. Note how many epochs it needs.

📸 **Take a screenshot here:** the spiral with your best network and its test loss.

6. **Overfitting:** set **Noise** to 50 and **Ratio of training to test data** to 10%. Use a big network (several layers of 8 neurons). Tick **Show test data**. The training loss goes very low but the test loss stays higher: the network is memorising the noise. Then set **Regularization: L2** with rate 0.01 and compare.

📸 **Take a screenshot here:** training loss vs test loss when overfitting.

## Part B: Regression

1. Set **Problem type: Regression**.
2. Choose the **Plane** dataset (a value that changes smoothly across the square). With no hidden layers the network fits it well, because it is a straight-line (linear) relationship.

📸 **Take a screenshot here:** the plane dataset fitted with no hidden layers.

3. Choose the **Multi Gaussian** dataset. Add hidden layers until the test loss is low.

📸 **Take a screenshot here:** the multi-gaussian dataset with your network and its test loss.

4. Change the **Learning rate** to 3 or 10. Training becomes unstable and the loss jumps around. Then try 0.001: it learns very slowly.

📸 **Take a screenshot here:** the effect of a learning rate that is too large.

---

## Record your results

| Problem | Dataset | Hidden layers × neurons | Activation | Learning rate | Epochs | Test loss |
|---|---|---|---|---|---|---|
| Classification | Circle | 0 | – | 0.03 | | |
| Classification | Circle | 1 × 4 | ReLU | 0.03 | | |
| Classification | Spiral | | | | | |
| Regression | Plane | 0 | – | 0.03 | | |
| Regression | Multi Gaussian | | | | | |

## Result / what I learned

- Without hidden layers a network can only learn straight-line boundaries; hidden layers with non-linear activations (ReLU, Tanh, Sigmoid) let it learn curves.
- More layers and neurons can learn harder patterns but need more epochs and can overfit, especially with noisy data and little training data.
- The learning rate controls the size of each weight update: too large is unstable, too small is slow.
- Classification predicts a class (blue or orange); regression predicts a number. The same network structure can do both.
