"""Feature build for the NB-SVM toxicity models.

Two pieces end up feeding the classifier:
  - a tf-idf term-document matrix over the comment text (word 1- and 2-grams), and
  - per-label Naive-Bayes log-count-ratios (the "r" vectors) that reweight that matrix
    before the logistic regression sees it. That NB reweighting is the "NB" in NB-SVM.
"""
import numpy as np

from src import config
from src.text import tokenize


def build_vectorizer():
    """A fresh (unfitted) tf-idf vectorizer with the tuned knobs from config."""
    from sklearn.feature_extraction.text import TfidfVectorizer

    max_features = config.FAST_FEATURES if config.FAST_TRAIN else config.MAX_FEATURES
    return TfidfVectorizer(
        ngram_range=config.NGRAM_RANGE,
        tokenizer=tokenize,
        token_pattern=None,          # we set a tokenizer, so silence the sklearn warning
        min_df=config.MIN_DF,
        max_df=config.MAX_DF,
        strip_accents="unicode",
        use_idf=True,
        smooth_idf=True,
        sublinear_tf=True,
        max_features=max_features,
    )


def clean_text(series):
    """Comments arrive with NaNs (and the odd None from a json body). The vectorizer
    chokes on non-str, so coerce empties to a placeholder token and everything to str."""
    return series.fillna("unknown").astype(str)


def _pr(x, y, y_i):
    # smoothed per-term probability for one class (the naive-bayes prior)
    p = x[y == y_i].sum(0)
    return (p + 1) / ((y == y_i).sum() + 1)


def nb_ratio(x, y):
    """log count-ratio `r` for one binary label. x: tf-idf matrix, y: 0/1 array.
    Returns a (1, n_features) array, ready for `x.multiply(r)`."""
    y = np.asarray(y)
    r = np.log(_pr(x, y, 1) / _pr(x, y, 0))
    return np.asarray(r)
