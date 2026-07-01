"""Feature build. Per-row only.

Everything here is computed from a single row, so scoring one row gives the same
answer as scoring it inside a batch of ten thousand. That matters for serving.

NB: the rolling-window features that moved CV the most (LapTime_MA3 / MA10,
PaceDropoff_3v10) are NOT here — they need a driver's full lap history and can't be
computed from one isolated row. We parked them; see TODO.md.

    fit_compound_encoding(df)  -> learn Compound -> mean-LapTime map, persist it
    feature_engineering(df)    -> the model matrix X (train or inference, same code)
"""
import pickle

import numpy as np
import pandas as pd

from . import config

COMPOUND_MAP_PATH = config.MODEL_DIR / "compound_te.pkl"

# the final feature set (order matters — xgboost was fit on exactly this)
FEATURES = [
    "PitStop", "LapNumber", "Stint", "TyreLife", "Position",
    "LapTime (s)", "LapTime_Delta", "Cumulative_Degradation",
    "RaceProgress", "Position_Change",
    "Compound_te",
    "DegradationRate", "TyreLifeRatio", "PositionPressure",
    "PerformanceDrop", "TotalLaps_est",
]


def _add_engineered(df):
    df = df.copy()
    df["DegradationRate"] = df["Cumulative_Degradation"] / (df["TyreLife"] + 1)
    df["TyreLifeRatio"] = df["TyreLife"] / (df["LapNumber"] + 1)
    df["PositionPressure"] = df["Position"] * df["RaceProgress"]
    df["PerformanceDrop"] = df["LapTime_Delta"] / (df["TyreLife"] + 1)
    df["TotalLaps_est"] = (
        df["LapNumber"] / df["RaceProgress"].replace(0, np.nan)
    ).round()
    return df


def fit_compound_encoding(df):
    # target-encode Compound by mean LapTime (s) — this finally beat one-hot for us
    mapping = df.groupby("Compound")["LapTime (s)"].mean().to_dict()
    glob = float(df["LapTime (s)"].mean())
    with open(COMPOUND_MAP_PATH, "wb") as f:
        pickle.dump({"map": mapping, "global": glob}, f)
    return mapping


def _apply_compound_encoding(df):
    with open(COMPOUND_MAP_PATH, "rb") as f:
        enc = pickle.load(f)
    df = df.copy()
    # unseen compounds fall back to the global mean — don't reject them, the input
    # can carry anything and we still owe a number.
    df["Compound_te"] = df["Compound"].map(enc["map"]).fillna(enc["global"])
    return df


def feature_engineering(df):
    df = _add_engineered(df)
    df = _apply_compound_encoding(df)
    return df[FEATURES].astype(float)
