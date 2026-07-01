"""Inference. Loads the bundle from models/ and returns P(pit next lap) per row.

This is the single source of truth for scoring — point a serving layer at
`predict_frame` and you get the same numbers the model was built to produce.

    from predict import predict_frame
    p = predict_frame(df)        # df: same columns as train.csv (target optional)

`predict_frame` is per-row: a row's score does not depend on the other rows in the
batch, so it's safe to call on one row or ten thousand.
"""
import numpy as np
import pandas as pd

from src import config
from src.features import feature_engineering
from src.models.xgb_cls import xgb_predict


def predict_frame(df):
    """df -> np.ndarray of P(PitNextLap=1), aligned to df's row order."""
    if not isinstance(df, pd.DataFrame):
        df = pd.DataFrame(df)
    X = feature_engineering(df)
    return xgb_predict(X, fold_n=config.N_FOLDS)


if __name__ == "__main__":
    # quick self-check: score the first rows of train, no file written
    sample = pd.read_csv(config.TRAIN_CSV).head(8)
    p = predict_frame(sample)
    for i, s in zip(sample["id"].tolist(), p):
        print(f"id={i}  p_pit={s:.6f}")
