"""Blend the classifier and regressor branches.

merge_fun returns a *per-row* score. The original notebook tacked a
`rank()/len()` on the end for the submission file; we dropped it on purpose so a
single row's score never depends on the rest of the batch. The C-index is
rank-invariant, so the tuned params are unchanged.
"""
import json

import numpy as np
import optuna
import pandas as pd
from sklearn.model_selection import StratifiedKFold

from src import config
from src.metrics import CIBMTR_score
from src.models.catboost_cls import cls_predict
from src.models.lgbm_reg import reg_predict

optuna.logging.set_verbosity(optuna.logging.WARNING)

MERGE_PARAMS_PATH = config.MODEL_DIR / "merge_params.json"


def merge_fun(Y_HAT_REG, Y_HAT_CLS, a=2.96, b=1, c=0.52):
    y_fun = (Y_HAT_REG > 0) * c * np.abs(Y_HAT_REG) ** b
    x_fun = (Y_HAT_CLS > 0) * np.abs(Y_HAT_CLS) ** a
    res = (1 - y_fun) * x_fun + y_fun
    return res  # NB: no rank() here — keep it per-row


def combine_objective(trial, y_hat_reg, y_hat_cls, efs_time, efs, race_group):
    params = {
        "Y_HAT_REG": y_hat_reg,
        "Y_HAT_CLS": y_hat_cls,
        "a": trial.suggest_float("a", 2, 3.5),
        "b": trial.suggest_float("b", 0.5, 1.5),
        "c": trial.suggest_float("c", 0, 1),
    }
    score, _, _ = CIBMTR_score(efs_time, merge_fun(**params), efs, race_group)
    return score


def merge_param_fit(efs, efs_time, race_group, y_hat_reg, y_hat_cls, fold_n, seed):
    n_trials = 15 if config.FAST_TRAIN else 200
    y_combine = pd.Series(efs).astype("str") + "|" + pd.Series(race_group).astype("str")
    skf = StratifiedKFold(n_splits=fold_n, shuffle=True, random_state=seed)

    result_combine = np.zeros(len(efs))
    best_params = []
    for i, (train_index, eval_index) in enumerate(skf.split(efs, y_combine)):
        study = optuna.create_study(direction="maximize")
        study.optimize(
            lambda trial: combine_objective(
                trial,
                y_hat_reg[train_index], y_hat_cls[train_index],
                efs_time[train_index], efs[train_index], race_group[train_index],
            ),
            n_trials=n_trials,
        )
        result_combine[eval_index] = merge_fun(y_hat_reg[eval_index], y_hat_cls[eval_index], **study.best_params)
        best_params.append(study.best_params)
        print(f"best merge param fold{i}:", study.best_params)
    return result_combine, best_params


def search_best_merge_params(data_train):
    efs = np.array(data_train["efs"])
    efs_time = np.array(data_train["efs_time"])
    race_group = np.array(data_train["race_group"])

    y_hat_cls = cls_predict(data_train, fold_n=config.N_FOLDS, test=False)
    y_hat_reg = reg_predict(data_train, fold_n=config.N_FOLDS, test=False)

    y_hat_merge, best_params = merge_param_fit(
        efs=efs, efs_time=efs_time, race_group=race_group,
        y_hat_reg=y_hat_reg, y_hat_cls=y_hat_cls,
        fold_n=config.N_FOLDS, seed=config.SEED_CV,
    )
    overall, _, _ = CIBMTR_score(efs_time, y_hat_merge, efs, race_group)
    print("OOF stratified C-index:", overall)

    with open(MERGE_PARAMS_PATH, "w") as f:
        json.dump(best_params, f, indent=2)
    return best_params
