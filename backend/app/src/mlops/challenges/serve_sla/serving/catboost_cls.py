"""CatBoost classifier branch — inference only."""
import pickle

import numpy as np

from . import config

CATEGORIES_PATH = config.MODEL_DIR / "categories_cat_cls.pkl"


def cat_cls_seconde_process(data):
    data = dict(data)
    data["X"] = data["X"].copy()
    for col in data["feature_cat"]:
        data["X"][col] = data["X"][col].astype("category")
    input_columns = data["feature_cat"] + data["feature_value"] + data["feature_onehot"]
    data["X"] = data["X"][input_columns]
    return data


def cls_predict(data, fold_n=config.N_FOLDS):
    data = cat_cls_seconde_process(data)
    with open(CATEGORIES_PATH, "rb") as f:
        categories = pickle.load(f)
    for col in data["X"].columns:
        if data["X"][col].dtype == "category":
            data["X"][col] = data["X"][col].cat.set_categories(categories[col])

    # unseen levels became NaN above; catboost rejects NaN categoricals, map to '-1'
    for col in data["X"].columns:
        s = data["X"][col]
        if s.dtype.name == "category" and s.isna().any():
            if "-1" not in s.cat.categories:
                s = s.cat.add_categories(["-1"])
            data["X"][col] = s.fillna("-1")

    output = np.zeros(len(data["X"]))
    for i in range(fold_n):
        with open(config.MODEL_DIR / f"catboost_cls_fold{i}.pkl", "rb") as f:
            info = pickle.load(f)
        output += info["model"].predict_proba(data["X"])[:, 1] / fold_n
    return output
