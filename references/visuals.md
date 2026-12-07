# Visual teaching (dual coding)

Words and pictures together beat words alone. **Every structural idea gets a picture.** Use the cheapest visual that shows the structure. Pictures are part of teaching, not decoration.

## The three levels
| Level | When | How |
|---|---|---|
| **1. Terminal diagram** | Inline, any time, quick | Draw it straight in your reply: ASCII boxes, aligned shape tables, arrows. Or use `python viz.py shape 2,3,4` / `python viz.py broadcast 3,1 1,4`. |
| **2. Figure** (opens on the learner's screen) | Every new structural concept, and every mismatch between prediction and output | `viz.py` presets (below), or a short matplotlib script saved to `visuals/` and opened with `open <file>`. |
| **3. Concept card** (one-page infographic) | Once per concept, in the wrap phase, and again whenever it's reviewed | Copy `visuals/card-template.html` to `visuals/<concept>-card.html`, fill it in (embed the concept's figure), and run `open` on it. It's the visual summary to revisit before reviews and exams. |

## `viz.py` presets (PyTorch foundations)
```
python viz.py shape 2,3,4                          # what a shape means (ASCII)
python viz.py broadcast 5,1,4 3,1                  # alignment table, stretched dims or error (ASCII)
python viz.py broadcast-fig 3,1 1,4                # operands stretched to the result, virtual repeats in grey
python viz.py memory 3,4 --view "t[:, 1:3]"        # storage vs view: shares memory or copies?
python viz.py graph "a=2;b=-3;c=a*b;d=c+a;L=d*d"   # computation graph, values forward, gradients backward
```
From Python: `viz.tensor_fig(x, "x")` (a grid of values, with 3-D tensors drawn as slices) and `viz.curves_fig({"train": tr, "val": va})` (training curves).

For anything else (attention maps, loss landscapes, decision boundaries, embeddings), write a short matplotlib script in `visuals/` and keep the code next to the image.

## Rules
- **New concept → a picture during the teach phase.** Shapes and broadcasting get a grid. Views vs copies get a memory diagram. Autograd gets a graph. Training gets curves. Architectures get a block diagram.
- **Prediction before the picture**: ask the learner to predict, *then* show the figure, so it confirms or corrects their mental model. Never show a figure that gives away the answer to a pending or assessed question.
- **Learner-made visuals are worth more than shown ones**: often ask the learner to sketch the diagram first (in ASCII, in chat, or on paper and describe it), then compare it with the generated one.
- **When a prediction is wrong, draw it.** A mismatch is the best moment for a picture: draw what actually happened next to what they expected.
- **Concept card in every wrap phase** for the concept taught that day. In reviews, open the card only *after* the retrieval attempt.
- **No visuals inside quizzes or exams** unless they're part of the question itself.
- Keep figures simple: one idea per figure, labelled axes and dims, and a title that states the takeaway ("VIEW: shares memory") rather than the topic.
- If matplotlib is missing, fall back to level 1 and tell the learner: `pip install matplotlib`.
