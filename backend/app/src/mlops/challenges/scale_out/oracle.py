"""scale-out oracle: perturb the hidden holdout, recompute truth from the model.

Identical idea to serve_sla's oracle — numeric features get small jitter, everything
else is left as-is, truth is `predict_frame` on the perturbed rows so the answer is
correct by construction, and each row gets a fresh synthetic ID so nothing about the
real holdout leaks.

The eid / k / v ledger fields are NOT assigned here — they are stamped per send by the
grade harness (eid is a session-global monotonic clock). The oracle only supplies the
feature rows and their prediction truth.
"""

import math
import os
from pathlib import Path

import numpy as np
import pandas as pd

from .serving import predict_frame
from .serving import config as serving_config
from ...shared.grader.noise import ColSpec, perturb

TARGETS = ("PitNextLap",)
ID_COL = "id"
# float signals that get gaussian jitter scaled to their spread
CONTINUOUS = (
    "TyreLife", "LapTime (s)", "LapTime_Delta",
    "Cumulative_Degradation", "RaceProgress", "Position_Change",
)

_DEFAULT_HOLDOUT = (
    Path(__file__).resolve().parents[2] / "holdout_sets" / "scale_out" / "holdout.csv"
)


def _clean(v):
    if isinstance(v, float) and math.isnan(v):
        return None
    return v.item() if hasattr(v, "item") else v


class ScaleOutOracle:
    def __init__(self, holdout_path: str | None = None):
        path = holdout_path or os.getenv("MLOPS_HOLDOUT_PATH") or str(_DEFAULT_HOLDOUT)
        self.holdout = pd.read_csv(path)
        self.feature_cols = [
            c for c in self.holdout.columns if c not in TARGETS and c != ID_COL
        ]
        self.schema = self._build_schema()

    def _build_schema(self) -> dict:
        dd = pd.read_csv(serving_config.DATA_DICT)
        numeric = set(dd.loc[dd.type == "Numerical", "variable"]) - set(TARGETS)
        schema = {}
        for col in self.holdout.columns:
            if col in TARGETS or col == ID_COL:
                schema[col] = ColSpec("keep")
            elif col in CONTINUOUS:
                schema[col] = ColSpec(
                    "continuous", scale=float(self.holdout[col].std()) * 0.05
                )
            elif col in numeric:
                schema[col] = ColSpec(
                    "int",
                    scale=0.5,
                    low=float(self.holdout[col].min()),
                    high=float(self.holdout[col].max()),
                )
            else:
                schema[col] = ColSpec("keep")
        return schema

    def generate(self, seed: int, n: int):
        rng = np.random.default_rng(seed)
        idx = rng.integers(0, len(self.holdout), size=n)  # sample with replacement
        sample = self.holdout.iloc[idx].reset_index(drop=True)
        perturbed = perturb(sample, self.schema, rng)  # jitter -> distinct rows

        instances = []
        for i in range(n):
            inst = {"ID": i}  # synthetic id; model ignores it
            for c in self.feature_cols:
                inst[c] = _clean(perturbed.iloc[i][c])
            instances.append(inst)

        # truth = the model on the exact wire representation a faithful endpoint
        # receives, computed per-row (no cross-row dependency).
        truth = predict_frame(pd.DataFrame(instances))
        truth_by_id = {i: float(truth[i]) for i in range(n)}
        return instances, truth_by_id
