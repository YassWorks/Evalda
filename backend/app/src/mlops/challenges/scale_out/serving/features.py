"""Feature build (inference only) — mirrors the shipped repo exactly. Per-row."""
import pickle

import numpy as np
import pandas as pd

from . import config

COMPOUND_MAP_PATH = config.MODEL_DIR / "compound_te.pkl"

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


def _apply_compound_encoding(df):
    with open(COMPOUND_MAP_PATH, "rb") as f:
        enc = pickle.load(f)
    df = df.copy()
    df["Compound_te"] = df["Compound"].map(enc["map"]).fillna(enc["global"])
    return df


def feature_engineering(df):
    if not isinstance(df, pd.DataFrame):
        df = pd.DataFrame(df)
    df = _add_engineered(df)
    df = _apply_compound_encoding(df)
    return df[FEATURES].astype(float)
