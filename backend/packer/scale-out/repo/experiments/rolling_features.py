# Parked. The rolling-window pace features (LapTime_MA3 / MA10 and the 3-vs-10
# drop-off) were our single biggest CV bump in the notebook — XGBoost went from
# ~0.9365 to ~0.9406 stratified. BUT they need a driver's full lap sequence within a
# race (groupby Driver/Year/Race + shift + rolling), so they CANNOT be computed from a
# single isolated lap row. The serving side only ever sees one row at a time.
#
# Options we punted on:
#   - precompute MAs into a feature store keyed by (driver, race, lap) -> infra we don't have
#   - have the caller send the last N lap times -> changes the request contract, not our call
# For now the shipped model uses per-row features only. Re-open if someone owns the
# feature-store work.   - A.

import numpy as np


def add_lap_time_ma(df, window):
    out = df.copy()
    out[f"LapTime_MA{window}"] = (
        out.groupby(["Driver", "Year", "Race"])["LapTime (s)"]
        .transform(lambda x: x.shift(1).rolling(window, min_periods=1).mean())
        .fillna(0)
    )
    return out


def add_pace_dropoff_3v10(df):
    out = df.copy()
    out["PaceDropoff_3v10"] = out["LapTime_MA3"] - out["LapTime_MA10"]
    return out
