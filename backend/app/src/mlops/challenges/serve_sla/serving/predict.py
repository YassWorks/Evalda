"""The reference scoring path. Same numbers the participant must reproduce."""
import json

import numpy as np
import pandas as pd

from . import config
from .features import feature_engineering
from .catboost_cls import cls_predict
from .lgbm_reg import reg_predict
from .merge import merge_fun

MERGE_PARAMS_PATH = config.MODEL_DIR / "merge_params.json"


def _load_merge_params():
    with open(MERGE_PARAMS_PATH) as f:
        return json.load(f)


def predict_frame(df):
    """df -> np.ndarray of per-row risk scores, aligned to df's row order."""
    if not isinstance(df, pd.DataFrame):
        df = pd.DataFrame(df)

    data = feature_engineering(df)
    y_hat_cls = cls_predict(data, fold_n=config.N_FOLDS)
    y_hat_reg = reg_predict(data, fold_n=config.N_FOLDS)

    params = _load_merge_params()
    merged = np.mean([merge_fun(y_hat_reg, y_hat_cls, **p) for p in params], axis=0)
    return 1 - merged
