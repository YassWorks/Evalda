"""The reference scoring path. Same numbers the participant must reproduce."""
import numpy as np
import pandas as pd

from . import config
from .features import feature_engineering
from .xgb_cls import xgb_predict


def predict_frame(df):
    """df -> np.ndarray of P(PitNextLap=1), aligned to df's row order."""
    if not isinstance(df, pd.DataFrame):
        df = pd.DataFrame(df)
    X = feature_engineering(df)
    return xgb_predict(X, fold_n=config.N_FOLDS)
