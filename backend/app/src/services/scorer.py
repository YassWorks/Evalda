import json
from pathlib import Path

import pandas as pd
from sklearn.metrics import roc_auc_score

from app.utils.logger import get_logger

logger = get_logger(__name__)


def score_submission(job_dir: str, valid_csv_path: str) -> dict:
    """Score a submission by comparing runner predictions against ground truth.

    Args:
        job_dir: Path to the job's sandbox directory (contains predictions.csv
                 and a metadata JSON file).
        valid_csv_path: Path to the ground-truth labels CSV
                        (with ``id`` and ``Heart Disease`` columns).

    Returns:
        Verdict dict: {size, accuracy, latency, final_score}.
        ``accuracy`` is the AUC-ROC score for this binary task.
    """
    job_path = Path(job_dir)

    predictions_path = job_path / "predictions.csv"
    meta_path = job_path / "rF58sje_zqCza.json"

    if not predictions_path.exists():
        raise FileNotFoundError(f"predictions.csv not found in {job_dir}")
    if not meta_path.exists():
        raise FileNotFoundError(f"metadata file not found in {job_dir}")

    # --- read metadata ---
    with open(meta_path, "r") as f:
        meta = json.load(f)

    size = meta.get("size", 0.0)
    latency = meta.get("latency", 0.0)

    # --- read labels and predictions ---
    labels_df = pd.read_csv(valid_csv_path)
    preds_df = pd.read_csv(predictions_path)

    # Validate that all label ids are present in predictions
    missing_ids = set(labels_df["id"]) - set(preds_df["id"])
    if missing_ids:
        raise ValueError(
            f"Predictions are missing {len(missing_ids)} id(s) "
            f"that are present in labels: {sorted(missing_ids)[:10]}..."
        )

    # Join on id so rows are properly aligned
    merged = labels_df.merge(preds_df, on="id", suffixes=("_true", "_pred"))

    # Encode target: Presence = 1, Absence = 0
    y_true = merged["Heart Disease_true"].map({"Presence": 1, "Absence": 0})
    y_score = merged["Heart Disease_pred"]

    # --- AUC-ROC score ---
    auc_roc = roc_auc_score(y_true, y_score)

    # --- final score with size & latency penalties ---
    size_penalty = max(0.5, 1 - size / 200)
    duration_penalty = max(0.5, 1 - latency / 10)
    final_score = round(auc_roc * size_penalty * duration_penalty, 6)

    return {
        "size": round(size, 4),
        "accuracy": round(auc_roc, 6),
        "latency": round(latency, 6),
        "final_score": final_score,
    }
