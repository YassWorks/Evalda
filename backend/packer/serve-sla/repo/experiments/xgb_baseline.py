# Parked. First thing we tried: single XGBoost regressor straight on efs_time.
# Capped around ~0.64 stratified, the cls+reg blend beat it comfortably, so we moved on.
# Left here so nobody wastes an afternoon re-trying it. Paths are pre-refactor, won't run
# as-is against the current layout.
#
# - K.

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold
# from xgboost import XGBRegressor   # not in requirements anymore

DATA = "./data/train.csv"   # old flat path


def run():
    df = pd.read_csv(DATA)
    y = df["efs_time"].values
    X = pd.get_dummies(df.drop(columns=["ID", "efs", "efs_time"]))

    oof = np.zeros(len(df))
    for tr, ev in KFold(5, shuffle=True, random_state=888).split(X):
        # model = XGBRegressor(n_estimators=4000, learning_rate=0.02, max_depth=6,
        #                      subsample=0.8, colsample_bytree=0.8, tree_method="hist")
        # model.fit(X.iloc[tr], y[tr])
        # oof[ev] = model.predict(X.iloc[ev])
        raise NotImplementedError("xgb dropped — use the blend in src/")
    return oof


if __name__ == "__main__":
    run()
