"""End-to-end training. Builds the NB-SVM toxicity bundle and exports it to models/.

    python train.py              # full run
    FAST_TRAIN=1 python train.py # quick smoke test (subsamples rows + vocab)

Bundle written:
    models/tfidf_vectorizer.pkl   the fitted tf-idf vectorizer
    models/nbsvm_bundle.pkl       {label: {"clf": ..., "r": ...}} for the six labels
    models/manifest.json          what produced this bundle
"""
import json
import time

import joblib
import pandas as pd

from src import config
from src.features import build_vectorizer, clean_text
from src.models.nbsvm import fit_label


def main():
    t0 = time.time()
    print(f"[train] FAST_TRAIN={config.FAST_TRAIN}")

    df = pd.read_csv(config.TRAIN_CSV)
    if config.FAST_TRAIN:
        df = df.sample(n=min(config.FAST_ROWS, len(df)), random_state=config.SEED)
    text = clean_text(df[config.TEXT_COL])

    print(f"[train] fitting tf-idf on {len(df)} comments")
    vec = build_vectorizer()
    x = vec.fit_transform(text)
    print(f"[train] term-doc matrix {x.shape}, nnz={x.nnz}")

    bundle = {}
    for label in config.LABEL_COLS:
        print(f"[train] fit {label}  (pos={int(df[label].sum())})")
        clf, r = fit_label(x, df[label].values)
        bundle[label] = {"clf": clf, "r": r}

    joblib.dump(vec, config.MODEL_DIR / "tfidf_vectorizer.pkl")
    joblib.dump(bundle, config.MODEL_DIR / "nbsvm_bundle.pkl")

    manifest = {
        "labels": config.LABEL_COLS,
        "fast_train": config.FAST_TRAIN,
        "n_rows": int(len(df)),
        "n_features": int(x.shape[1]),
        "trained_seconds": round(time.time() - t0, 1),
    }
    with open(config.MODEL_DIR / "manifest.json", "w") as f:
        json.dump(manifest, f, indent=2)

    print(f"[train] done in {manifest['trained_seconds']}s -> {config.MODEL_DIR}")


if __name__ == "__main__":
    main()
