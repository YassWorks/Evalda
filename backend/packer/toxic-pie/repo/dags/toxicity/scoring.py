"""Custom operator that scores a preprocessed batch with the shipped model."""
import sys
from pathlib import Path

import pandas as pd
from airflow.sdk import BaseOperator

# predict_frame lives at the repo root (two levels up from this package). put it on the
# path so the scheduler can import it when it parses this module.
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from predict import predict_frame  # noqa: E402


class ToxicityScoreOperator(BaseOperator):
    """Pull preprocessed rows from `input_task_id`, score them, return per-comment probs."""

    def __init__(self, input_task_id: str, **kwargs):
        super().__init__(**kwargs)
        self.input_task_id = input_task_id

    def execute(self, context):
        rows = context["ti"].xcom_pull(task_ids=self.input_task_id)
        df = pd.DataFrame(rows)
        probs = predict_frame(df)          # numpy array, shape (n_comments, 6)
        return probs
