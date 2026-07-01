"""XGBoost classifier, 5-fold bagged.

This is the config that won the bake-off in notebooks/ (XGBoost + Stratified K-Fold,
no SMOTE — the tree ensemble handled the 80/20 imbalance on its own). Each fold model
is trained on its split and we average the per-fold P(PitNextLap=1) at inference.
"""
import pickle

import numpy as np
from sklearn.model_selection import StratifiedKFold
from xgboost import XGBClassifier

from .. import config


def _model():
    n_est = 60 if config.FAST_TRAIN else 600
    return XGBClassifier(
        n_estimators=n_est,
        max_depth=6,
        learning_rate=0.05,
        subsample=0.9,
        colsample_bytree=0.9,
        eval_metric="logloss",
        random_state=config.SEED_XGB,
        n_jobs=-1,
    )


def xgb_train(X, y):
    skf = StratifiedKFold(
        n_splits=config.N_FOLDS, shuffle=True, random_state=config.SEED_CV
    )
    for fold, (tr, _) in enumerate(skf.split(X, y)):
        m = _model()
        m.fit(X.iloc[tr], y.iloc[tr])
        with open(config.MODEL_DIR / f"xgb_cls_fold{fold}.pkl", "wb") as f:
            pickle.dump(m, f)


def xgb_predict(X, fold_n=config.N_FOLDS):
    preds = []
    for fold in range(fold_n):
        with open(config.MODEL_DIR / f"xgb_cls_fold{fold}.pkl", "rb") as f:
            m = pickle.load(f)
        preds.append(m.predict_proba(X)[:, 1])
    return np.mean(preds, axis=0)
