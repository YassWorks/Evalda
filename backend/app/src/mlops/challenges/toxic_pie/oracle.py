"""toxic-pie oracle: sample the hidden holdout, noise the text, build the expected class
distribution from the holdout's human labels.

The grader does NOT load the model (unlike the regression challenges). The class label is
treated as robust to the light text noise, so truth comes straight from the holdout's
labels. Each generated row gets a synthetic id so nothing about the real holdout leaks.
"""
import os
from pathlib import Path

import numpy as np
import pandas as pd

from ...shared.grader.noise import perturb_text
from . import contract

_DEFAULT_HOLDOUT = (
    Path(__file__).resolve().parents[2] / "holdout_sets" / "toxic_pie" / "holdout.csv"
)


def _category_from_labels(row) -> str:
    """Reduce a comment's human labels to a single category: none if all zero, else the
    first positive label in canonical order. Same aggregate as the pipeline; multi-label
    / borderline rows are reconciled by the scoring tolerance."""
    for lab in contract.LABEL_COLS:
        v = row[lab]
        if pd.notna(v) and int(v) == 1:
            return lab
    return contract.NONE_CATEGORY


class ToxicPieOracle:
    def __init__(self, holdout_path: str | None = None):
        path = holdout_path or os.getenv("MLOPS_HOLDOUT_PATH") or str(_DEFAULT_HOLDOUT)
        self.holdout = pd.read_csv(path)

    def generate(self, seed: int, n: int, noise_rate: float = 0.05):
        """Return (comments, expected_distribution). comments are noised {id, comment_text}
        with synthetic ids; expected_distribution is proportions over CATEGORIES (sum 1)."""
        rng = np.random.default_rng(seed)
        idx = rng.integers(0, len(self.holdout), size=n)  # sample with replacement
        sample = self.holdout.iloc[idx].reset_index(drop=True)

        comments = []
        counts = {c: 0 for c in contract.CATEGORIES}
        for i in range(n):
            row = sample.iloc[i]
            text = "" if pd.isna(row["comment_text"]) else str(row["comment_text"])
            comments.append({"id": str(i), "comment_text": perturb_text(text, rng, noise_rate)})
            counts[_category_from_labels(row)] += 1

        expected = {c: (counts[c] / n if n else 0.0) for c in contract.CATEGORIES}
        return comments, expected
