"""Feature engineering (inference only) — mirrors the shipped repo exactly."""
import pickle

import numpy as np
import pandas as pd

from . import config

ENCODER_PATH = config.MODEL_DIR / "one_hot_encoder.pkl"


def _feature_lists(data_dict):
    feature_cat = list(data_dict.loc[data_dict.type == "Categorical", "variable"])
    feature_cat = [x for x in feature_cat if x not in (config.TARGET_EVENT, config.TARGET_TIME)]
    feature_value = list(data_dict.loc[data_dict.type == "Numerical", "variable"])
    feature_value = [x for x in feature_value if x not in (config.TARGET_EVENT, config.TARGET_TIME)]
    return feature_cat, feature_value


def feature_engineering(data):
    data = data.copy()
    # align everything to a fresh RangeIndex so the one-hot concat can't misalign
    data = data.reset_index(drop=True)

    # JSON null arrives as None; the encoder learned NaN as the missing category,
    # so normalise None -> NaN in object columns. Keeps any caller in agreement
    # regardless of how they spell "missing".
    obj_cols = data.columns[data.dtypes == object]
    if len(obj_cols):
        data[obj_cols] = data[obj_cols].where(data[obj_cols].notna(), np.nan)

    data_dict = pd.read_csv(config.DATA_DICT)
    feature_cat, feature_value = _feature_lists(data_dict)

    for col in feature_value:
        if col not in config.KEEP_NUMERIC:
            data[col + "_trans2cat"] = data[col].copy().astype("str")
            feature_cat.append(col + "_trans2cat")

    features = data[feature_cat].fillna("-1")
    for col in features.columns:
        features[col] = features[col].astype("str")

    features = pd.concat([features, data[feature_value]], axis=1)

    with open(ENCODER_PATH, "rb") as f:
        one_hot_encoder = pickle.load(f)
    tmp = one_hot_encoder["features"]
    oh = one_hot_encoder["model"].transform(data[tmp])
    oh = pd.DataFrame(oh)
    oh.columns = ["onehot_" + str(x) for x in range(len(oh.columns))]
    features = pd.concat([features, oh], axis=1)
    feature_onehot = list(oh.columns)

    return {
        "X": features,
        "feature_cat": feature_cat,
        "feature_value": feature_value,
        "feature_onehot": feature_onehot,
        "ID": data.ID,
        "race_group": data.race_group,
    }
