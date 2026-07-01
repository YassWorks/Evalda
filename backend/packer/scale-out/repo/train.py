"""End-to-end training. Produces the full model bundle under models/.

    python train.py               # full run
    FAST_TRAIN=1 python train.py  # quick smoke test (trimmed trees)

Bundle written:
    models/compound_te.pkl
    models/xgb_cls_fold{0..4}.pkl
    models/manifest.json
"""
import json
import time

import pandas as pd

from src import config
from src.features import fit_compound_encoding, feature_engineering
from src.models.xgb_cls import xgb_train


def main():
    t0 = time.time()
    print(f"[train] FAST_TRAIN={config.FAST_TRAIN}")

    df = pd.read_csv(config.TRAIN_CSV)
    y = df[config.TARGET].astype(int)

    print("[train] fitting compound encoding")
    fit_compound_encoding(df)

    print("[train] feature engineering")
    X = feature_engineering(df)
    print("  features:", len(X.columns))

    print("[train] xgboost 5-fold")
    xgb_train(X, y)

    manifest = {
        "n_folds": config.N_FOLDS,
        "fast_train": config.FAST_TRAIN,
        "features": list(X.columns),
        "trained_seconds": round(time.time() - t0, 1),
    }
    with open(config.MODEL_DIR / "manifest.json", "w") as f:
        json.dump(manifest, f, indent=2)

    print(f"[train] done in {manifest['trained_seconds']}s -> {config.MODEL_DIR}")


if __name__ == "__main__":
    main()
