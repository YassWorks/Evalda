"""CatBoost classifier branch: predicts P(efs == 0)."""
import pickle

import numpy as np
from catboost import CatBoostClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold

from src import config

CATEGORIES_PATH = config.MODEL_DIR / "categories_cat_cls.pkl"


def cat_cls_seconde_process(data):
    """Cast categoricals, lock column order. (yes, 'seconde' — old typo, kept so paths match)"""
    data = dict(data)
    data["X"] = data["X"].copy()
    for col in data["feature_cat"]:
        data["X"][col] = data["X"][col].astype("category")
    input_columns = data["feature_cat"] + data["feature_value"] + data["feature_onehot"]
    data["X"] = data["X"][input_columns]
    categories = {}
    for col in data["X"].columns:
        if data["X"][col].dtype == "category":
            categories[col] = data["X"][col].cat.categories
    return data, categories


def cat_cls_train(data_train, seed=config.SEED_CV, fold_n=config.N_FOLDS):
    data, categories = cat_cls_seconde_process(data_train)
    with open(CATEGORIES_PATH, "wb") as f:
        pickle.dump(categories, f)

    data["cls_target"] = (data["efs"] == 0).astype("int")

    params = {
        "loss_function": "Logloss",
        "eval_metric": "AUC",
        "cat_features": data["feature_cat"],
        "verbose": 1000,
        "random_seed": config.SEED_CAT,
        "depth": 6,
        "learning_rate": 0.02,
        "n_estimators": 200 if config.FAST_TRAIN else 2000,
        "l2_leaf_reg": 1,
        "subsample": 0.66,
        "colsample_bylevel": 0.8,
    }
    model = CatBoostClassifier(**params)

    cls_prediction = np.zeros(len(data["X"]))
    skf = StratifiedKFold(n_splits=fold_n, shuffle=True, random_state=seed)
    y_combine = data["efs"].astype("str") + "|" + data["X"]["race_group"].astype("str")

    for i, (train_index, eval_index) in enumerate(skf.split(data["X"], y_combine)):
        print("############ cls fold", i)
        X_tr, y_tr = data["X"].iloc[train_index], data["cls_target"][train_index]
        X_ev, y_ev = data["X"].iloc[eval_index], data["cls_target"][eval_index]

        model.fit(X_tr, y_tr, eval_set=[(X_ev, y_ev)], use_best_model=False)
        cls_prediction[eval_index] = model.predict_proba(X_ev)[:, 1]

        info = {"train_index": train_index, "eval_index": eval_index, "model": model}
        with open(config.MODEL_DIR / f"catboost_cls_fold{i}.pkl", "wb") as f:
            pickle.dump(info, f)

    print("OOF cls AUC:", roc_auc_score(data["cls_target"], cls_prediction))


def cls_predict(data, fold_n=config.N_FOLDS, test=True):
    data, _ = cat_cls_seconde_process(data)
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
        model = info["model"]
        if test:
            output += model.predict_proba(data["X"])[:, 1] / fold_n
        else:
            ev = info["eval_index"]
            output[ev] = model.predict_proba(data["X"].loc[ev])[:, 1]
    return output
