import json
import sys
import time
from pathlib import Path

import pandas as pd

FEATURES_PATH = "/features/features.csv"
PREDICTIONS_PATH = "/sandbox/predictions.csv"
META_PATH = "/sandbox/rF58sje_zqCza.json"


def _fail(reason: str):
    print(f"[JUDGE FAIL] {reason}", file=sys.stderr)
    sys.exit(1)


def get_model_size_jUy8Y2h6() -> float:
    """Get model size in MB."""
    try:
        root = Path.cwd()
        model_files = list(root.glob("model.*"))
        if not model_files:
            raise FileNotFoundError("No file matching 'model.*' found.")
        if len(model_files) > 1:
            raise RuntimeError("Multiple files matching 'model.*'.")
        return model_files[0].stat().st_size / (1024 * 1024)
    except Exception:
        _fail("Failed to get model size.")


def run_dz8AF1c():
    start = time.perf_counter()

    # --- import user code ---
    try:
        from solution import preprocess, load_model, predict
    except ImportError as exc:
        _fail(f"Cannot import solution module: {exc}")

    # --- load features ---
    try:
        df = pd.read_csv(FEATURES_PATH)
    except FileNotFoundError:
        _fail(f"Features file not found at {FEATURES_PATH}")
    except Exception as exc:
        _fail(f"Failed to load features: {exc}")

    # --- preprocess ---
    try:
        df_processed = preprocess(df)
    except Exception as exc:
        _fail(f"preprocess() raised an error: {exc}")

    # --- load model ---
    try:
        model = load_model()
    except Exception as exc:
        _fail(f"load_model() raised an error: {exc}")

    size = get_model_size_jUy8Y2h6()

    # --- predict ---
    try:
        predictions = predict(df_processed, model)
    except Exception as exc:
        _fail(f"predict() raised an error: {exc}")

    duration = time.perf_counter() - start

    # --- write outputs to files ---
    try:
        if not isinstance(predictions, pd.DataFrame):
            _fail("predict() must return a pandas DataFrame")
        predictions.to_csv(PREDICTIONS_PATH, index=False)
        with open(META_PATH, "w") as f:
            json.dump({"size": round(size, 4), "latency": round(duration, 6)}, f)
    except SystemExit:
        raise
    except Exception as exc:
        _fail(f"Failed to write output files: {exc}")

    sys.exit(0)


if __name__ == "__main__":
    try:
        run_dz8AF1c()
    except SystemExit:
        raise
    except Exception as exc:
        _fail(f"Unexpected runner error: {exc}")
