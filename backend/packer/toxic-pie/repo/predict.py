"""Inference. Loads the bundle in models/ and returns per-comment toxicity probabilities.

This is the single source of truth for scoring, point a serving layer at `predict_frame`
and you get the same numbers the bundle was built to produce.

    from predict import predict_frame
    probs = predict_frame(df)     # np.ndarray (n_rows, 6), columns in config.LABEL_COLS order

Each column is P(label) for that comment, independent per label (a comment can be several
things at once, or nothing). It's per-row: a comment's scores never depend on the rest of
the batch, so it's safe to call on one row or ten thousand.
"""
import numpy as np
import pandas as pd
import joblib

from src import config
from src.features import clean_text
from src.models.nbsvm import predict_label


def _load():
    # naive: reloads the bundle from disk on every call. fine for a batch script,
    # see TODO before putting this on a hot path.
    vec = joblib.load(config.MODEL_DIR / "tfidf_vectorizer.pkl")
    bundle = joblib.load(config.MODEL_DIR / "nbsvm_bundle.pkl")
    return vec, bundle


def predict_frame(df):
    """df with a `comment_text` column -> np.ndarray (n_rows, n_labels)."""
    if not isinstance(df, pd.DataFrame):
        df = pd.DataFrame(df)

    vec, bundle = _load()
    x = vec.transform(clean_text(df[config.TEXT_COL]))

    out = np.zeros((x.shape[0], len(config.LABEL_COLS)))
    for i, label in enumerate(config.LABEL_COLS):
        out[:, i] = predict_label(bundle[label]["clf"], bundle[label]["r"], x)
    return out


if __name__ == "__main__":
    # quick self-check: score the first rows of train, no file written
    sample = pd.read_csv(config.TRAIN_CSV).head(8)
    probs = predict_frame(sample)
    for cid, row in zip(sample[config.ID_COL].tolist(), probs):
        scores = ", ".join(f"{l}={p:.3f}" for l, p in zip(config.LABEL_COLS, row))
        print(f"id={cid}  {scores}")
