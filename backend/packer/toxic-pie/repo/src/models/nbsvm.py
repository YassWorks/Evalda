"""NB-SVM: per-label (Naive-Bayes reweight) + logistic regression.

One binary model per toxicity label. Each model carries its own NB ratio vector `r`;
inference reweights the shared tf-idf matrix by `r` before calling the classifier. The
classifier is a linear logreg, "SVM" in the paper, near-identical with liblinear.
"""
import numpy as np

from src import config
from src.features import nb_ratio


def fit_label(x, y):
    """Fit one label on the tf-idf matrix `x`. Returns (clf, r)."""
    from sklearn.linear_model import LogisticRegression

    r = nb_ratio(x, y)
    # dual=True needs solver=liblinear. newer sklearn defaults to lbfgs, which rejects
    # dual, so pin it explicitly or this stops fitting on a fresh env.
    clf = LogisticRegression(C=config.LR_C, dual=True, solver="liblinear")
    clf.fit(x.multiply(r), np.asarray(y))
    return clf, r


def predict_label(clf, r, x):
    """P(label=1) for each row of `x`, using that label's fitted clf + ratio."""
    return clf.predict_proba(x.multiply(r))[:, 1]
