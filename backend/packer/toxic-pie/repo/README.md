# Comment Toxicity — NB-SVM baseline

Per-comment toxicity scoring. Given a comment, predict six toxicity flags
(`toxic, severe_toxic, obscene, threat, insult, identity_hate`) as probabilities. A
comment can trip several flags at once (or none), so each label is its own binary model.

The approach is **NB-SVM**, a Naive-Bayes reweighted linear model:

- one shared **tf-idf** term-document matrix over the comment text (word 1- and 2-grams),
- per label, a **Naive-Bayes log-count-ratio** `r` that reweights that matrix, then
- a **logistic regression** (liblinear, dual) on the reweighted features.

Strong, cheap, fully linear. No embeddings, no GPU, trains in minutes on a laptop. It's a
baseline, not the last word, but it's a genuinely hard number to beat for the cost.

## Layout

```
data/            train.csv + data_dictionary.csv
src/
  config.py      paths, labels, tf-idf + model knobs, seeds
  text.py        the tokenizer (gets pickled into the vectorizer, see the note inside)
  features.py    tf-idf build + NB log-ratio
  models/
    nbsvm.py     per-label fit / predict
train.py         build the whole bundle into models/
predict.py       load the bundle, score new comments (predict_frame)
models/          the trained bundle (shipped)
experiments/     dead ends, kept for reference
notebooks/       eda
```

## Train

```
pip install -r requirements.txt
python train.py
```

Smoke test (subsamples rows + shrinks the vocab, runs in ~a minute):

```
FAST_TRAIN=1 python train.py
```

## Predict

```python
import pandas as pd
from predict import predict_frame

df = pd.read_csv("data/train.csv").head(100)   # any frame with a comment_text column
probs = predict_frame(df)                        # (100, 6), columns in config.LABEL_COLS order
```

`predict_frame` is per-row, scoring one comment or ten thousand gives the same per-comment
numbers. Columns come back in `config.LABEL_COLS` order, don't reorder them, downstream
reads them positionally.

## Notes

- Biggest single lift was tf-idf with `sublinear_tf` over raw counts. The per-label NB
  reweight on top of that is most of the rest of the gap.
- `config.MAX_FEATURES` caps the vocab. It's a memory hack (the full bigram vocab pickled
  huge), not a modelling decision, CV barely moved when we capped it. Bump it if you have
  the RAM.
- The vectorizer pickles a reference to `src.text.tokenize`. Move or rename that function
  and old bundles stop unpickling. Keep it where it is.
- `severe_toxic` and `threat` are very positive-starved; treat their probabilities with
  some suspicion, the ranking is fine but the calibration isn't great.
