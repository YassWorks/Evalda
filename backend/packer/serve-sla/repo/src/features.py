"""Feature engineering.

Three blocks of features end up concatenated:
  - categorical (incl. the *_trans2cat twins of most numeric cols), NaN -> '-1', as str
  - the raw numeric columns
  - one-hot of the original categoricals

The one-hot encoder is fit once on train and pickled so inference reuses the exact
same columns. fit_encoder() MUST run before feature_engineering().
"""
import pickle

import numpy as np
import pandas as pd

from src import config

ENCODER_PATH = config.MODEL_DIR / "one_hot_encoder.pkl"


def _feature_lists(data_dict):
    feature_cat = list(data_dict.loc[data_dict.type == "Categorical", "variable"])
    feature_cat = [x for x in feature_cat if x not in (config.TARGET_EVENT, config.TARGET_TIME)]
    feature_value = list(data_dict.loc[data_dict.type == "Numerical", "variable"])
    feature_value = [x for x in feature_value if x not in (config.TARGET_EVENT, config.TARGET_TIME)]
    return feature_cat, feature_value


def fit_encoder(train_df=None):
    """Fit + persist the one-hot encoder on the categorical columns."""
    from sklearn.preprocessing import OneHotEncoder

    if train_df is None:
        train_df = pd.read_csv(config.TRAIN_CSV)
    data_dict = pd.read_csv(config.DATA_DICT)

    one_hot_features = list(data_dict.loc[data_dict.type == "Categorical", "variable"])
    one_hot_features = [x for x in one_hot_features if x not in (config.TARGET_EVENT, config.TARGET_TIME)]

    # handle_unknown='ignore': categories not seen in train encode as all-zeros
    # instead of raising. The synthetic holdout has a few unseen levels.
    enc = OneHotEncoder(sparse_output=False, handle_unknown="ignore")
    enc.fit(train_df[one_hot_features])

    info = {"features": one_hot_features, "model": enc}
    with open(ENCODER_PATH, "wb") as f:
        pickle.dump(info, f)
    return info


def feature_engineering(data, train):
    """`data` is a DataFrame (or a csv path). Returns the dict the model trainers expect."""
    if isinstance(data, (str, bytes)) or hasattr(data, "__fspath__"):
        data = pd.read_csv(data)
    else:
        data = data.copy()

    # one-hot block below builds a fresh RangeIndex; align everything to it so a
    # concat(axis=1) doesn't misalign when the caller passes an arbitrary index.
    data = data.reset_index(drop=True)

    # JSON null arrives as None; the encoder learned NaN as the missing category,
    # so normalise None -> NaN in object columns (e.g. when serving from a request
    # body). No-op for CSV-loaded data, which is already NaN.
    obj_cols = data.columns[data.dtypes == object]
    if len(obj_cols):
        data[obj_cols] = data[obj_cols].where(data[obj_cols].notna(), np.nan)

    data_dict = pd.read_csv(config.DATA_DICT)
    feature_cat, feature_value = _feature_lists(data_dict)

    # numeric -> categorical twins (except the genuinely continuous ones)
    for col in feature_value:
        if col not in config.KEEP_NUMERIC:
            data[col + "_trans2cat"] = data[col].copy().astype("str")
            feature_cat.append(col + "_trans2cat")

    features = data[feature_cat].fillna("-1")
    for col in features.columns:
        features[col] = features[col].astype("str")

    features = pd.concat([features, data[feature_value]], axis=1)

    # one-hot block
    with open(ENCODER_PATH, "rb") as f:
        one_hot_encoder = pickle.load(f)
    tmp = one_hot_encoder["features"]
    oh = one_hot_encoder["model"].transform(data[tmp])
    oh = pd.DataFrame(oh)
    oh.columns = ["onehot_" + str(x) for x in range(len(oh.columns))]
    features = pd.concat([features, oh], axis=1)
    feature_onehot = list(oh.columns)

    out = {
        "X": features,
        "feature_cat": feature_cat,
        "feature_value": feature_value,
        "feature_onehot": feature_onehot,
        "ID": data.ID,
        "race_group": data.race_group,
    }
    if train:
        out["efs"] = data.efs
        out["efs_time"] = data.efs_time
    return out
