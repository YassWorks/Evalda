"""XGBoost classifier branch (inference only). Averages the 5 fold models."""
import pickle

import numpy as np

from . import config


def xgb_predict(X, fold_n=config.N_FOLDS):
    preds = []
    for fold in range(fold_n):
        with open(config.MODEL_DIR / f"xgb_cls_fold{fold}.pkl", "rb") as f:
            m = pickle.load(f)
        preds.append(m.predict_proba(X)[:, 1])
    return np.mean(preds, axis=0)
