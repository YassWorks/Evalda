"""LightGBM regressor branch: predicts a within-group normalized rank of efs_time.

`efs` is fed in as an extra categorical feature; at inference we pin it to 1
(see reg_predict) the same way the notebook did.
"""
import pickle

import numpy as np
from lightgbm import LGBMRegressor
from sklearn.model_selection import StratifiedKFold

from src import config
from src.metrics import fast_concordance_index

CATEGORIES_PATH = config.MODEL_DIR / "categories_lgb_reg.pkl"


def lgb_reg_seconde_process(data):
    data = dict(data)
    data["X"] = data["X"].copy()
    for col in data["feature_cat"] + data["feature_onehot"]:
        data["X"][col] = data["X"][col].astype("category")
    input_columns = data["feature_cat"] + data["feature_value"] + data["feature_onehot"]
    data["X"] = data["X"][input_columns]
    data["X"] = data["X"].drop(config.LGB_DROP_COLS, axis=1)
    categories = {}
    for col in data["X"].columns:
        if data["X"][col].dtype == "category":
            categories[col] = data["X"][col].cat.categories
    return data, categories


def lgb_reg_train(data_train, seed=config.SEED_CV, fold_n=config.N_FOLDS):
    data, categories = lgb_reg_seconde_process(data_train)
    with open(CATEGORIES_PATH, "wb") as f:
        pickle.dump(categories, f)

    model_param = {
        "objective": "regression",
        "min_child_samples": 20,
        "num_iterations": 300 if config.FAST_TRAIN else 10000,
        "learning_rate": 0.02,
        "extra_trees": True,
        "reg_lambda": 0,
        "reg_alpha": 0,
        "num_leaves": 128,
        "metric": "mae",
        "max_depth": 6,
        "device": "cpu",
        "max_bin": 128,
        "verbose": -1,
        "seed": config.SEED_LGB,
        "num_threads": 11,
    }
    model = LGBMRegressor(**model_param)

    # target: rank of efs_time, normalized within each efs group
    efs_time_norm = data["efs_time"].copy()
    efs_time_norm[data["efs"] == 1] = data["efs_time"][data["efs"] == 1].rank() / sum(data["efs"] == 1)
    efs_time_norm[data["efs"] == 0] = data["efs_time"][data["efs"] == 0].rank() / sum(data["efs"] == 0)
    data["efs_time_norm"] = efs_time_norm

    sample_weight = np.zeros(len(data["efs"]))
    sample_weight[data["efs"] == 1] = 0.6
    sample_weight[data["efs"] == 0] = 0.4

    reg_prediction = np.zeros(len(data["X"]))
    skf = StratifiedKFold(n_splits=fold_n, shuffle=True, random_state=seed)
    y_combine = data["efs"].astype("str") + "|" + data["X"]["race_group"].astype("str")

    for i, (train_index, eval_index) in enumerate(skf.split(data["X"], y_combine)):
        print("############ reg fold", i)
        efs_eval = data["efs"].iloc[eval_index]

        X_tr = data["X"].iloc[train_index, :].copy()
        X_ev = data["X"].iloc[eval_index, :].copy()
        X_tr["efs"] = data["efs"].iloc[train_index].astype("int")
        X_ev["efs"] = data["efs"].iloc[eval_index].astype("int")
        X_tr["efs"] = X_tr["efs"].astype("category").cat.set_categories([0, 1])
        X_ev["efs"] = X_ev["efs"].astype("category").cat.set_categories([0, 1])

        y_tr = data["efs_time_norm"].iloc[train_index]
        y_ev = data["efs_time_norm"].iloc[eval_index]

        model.fit(
            X_tr, y_tr,
            eval_set=[(X_ev[efs_eval == 1], y_ev[efs_eval == 1])],  # only score efs==1
            sample_weight=sample_weight[train_index],
        )
        reg_prediction[eval_index] = model.predict(X_ev)

        info = {"train_index": train_index, "eval_index": eval_index, "model": model}
        with open(config.MODEL_DIR / f"lightgbm_reg_fold{i}.pkl", "wb") as f:
            pickle.dump(info, f)

    m = data["efs"] == 1
    print("OOF reg C-index (efs==1):",
          fast_concordance_index(np.array(data["efs_time"][m]),
                                 np.array(reg_prediction[m]),
                                 np.array(data["efs"][m])))


def reg_predict(data, fold_n=config.N_FOLDS, test=True):
    data, _ = lgb_reg_seconde_process(data)
    with open(CATEGORIES_PATH, "rb") as f:
        categories = pickle.load(f)
    for col in data["X"].columns:
        if data["X"][col].dtype == "category":
            data["X"][col] = data["X"][col].cat.set_categories(categories[col])

    data["X"]["efs"] = 1
    data["X"]["efs"] = data["X"]["efs"].astype("category").cat.set_categories([0, 1])

    output = np.zeros(len(data["X"]))
    for i in range(fold_n):
        with open(config.MODEL_DIR / f"lightgbm_reg_fold{i}.pkl", "rb") as f:
            info = pickle.load(f)
        model = info["model"]
        if test:
            output += model.predict(data["X"]) / fold_n
        else:
            ev = info["eval_index"]
            output[ev] = model.predict(data["X"].loc[ev])
    return output
