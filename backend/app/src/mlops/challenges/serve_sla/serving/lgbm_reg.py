"""LightGBM regressor branch — inference only."""
import pickle

import numpy as np

from . import config

CATEGORIES_PATH = config.MODEL_DIR / "categories_lgb_reg.pkl"


def lgb_reg_seconde_process(data):
    data = dict(data)
    data["X"] = data["X"].copy()
    for col in data["feature_cat"] + data["feature_onehot"]:
        data["X"][col] = data["X"][col].astype("category")
    input_columns = data["feature_cat"] + data["feature_value"] + data["feature_onehot"]
    data["X"] = data["X"][input_columns]
    data["X"] = data["X"].drop(config.LGB_DROP_COLS, axis=1)
    return data


def reg_predict(data, fold_n=config.N_FOLDS):
    data = lgb_reg_seconde_process(data)
    with open(CATEGORIES_PATH, "rb") as f:
        categories = pickle.load(f)
    for col in data["X"].columns:
        if data["X"][col].dtype == "category":
            data["X"][col] = data["X"][col].cat.set_categories(categories[col])

    # efs is fed as a category feature, pinned to 1 at inference (as in training)
    data["X"]["efs"] = 1
    data["X"]["efs"] = data["X"]["efs"].astype("category").cat.set_categories([0, 1])

    output = np.zeros(len(data["X"]))
    for i in range(fold_n):
        with open(config.MODEL_DIR / f"lightgbm_reg_fold{i}.pkl", "rb") as f:
            info = pickle.load(f)
        output += info["model"].predict(data["X"]) / fold_n
    return output
