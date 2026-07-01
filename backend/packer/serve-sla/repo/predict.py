"""Inference. Loads the bundle in models/ and returns a per-row risk score.

This is the single source of truth for scoring — point a serving layer at
`predict_frame` and you get the same numbers the model was built to produce.

    from predict import predict_frame
    scores = predict_frame(df)        # df: same columns as train.csv (targets optional)

A higher score == higher predicted risk (lower event-free survival).
"""
import json

import numpy as np
import pandas as pd

from src import config
from src.features import feature_engineering
from src.models.catboost_cls import cls_predict
from src.models.lgbm_reg import reg_predict
from src.models.merge import merge_fun


def _load_merge_params():
    with open(config.MODEL_DIR / "merge_params.json") as f:
        return json.load(f)


def predict_frame(df):
    """df -> np.ndarray of per-row scores, aligned to df's row order."""
    if not isinstance(df, pd.DataFrame):
        df = pd.DataFrame(df)

    data = feature_engineering(df, train=False)
    y_hat_cls = cls_predict(data, fold_n=config.N_FOLDS, test=True)
    y_hat_reg = reg_predict(data, fold_n=config.N_FOLDS, test=True)

    params = _load_merge_params()
    merged = np.mean([merge_fun(y_hat_reg, y_hat_cls, **p) for p in params], axis=0)
    return 1 - merged


if __name__ == "__main__":
    # quick self-check: score the first rows of train, no file written
    sample = pd.read_csv(config.TRAIN_CSV).head(8)
    scores = predict_frame(sample)
    for i, s in zip(sample["ID"].tolist(), scores):
        print(f"ID={i}  score={s:.6f}")
