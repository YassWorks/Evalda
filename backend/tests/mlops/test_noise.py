import numpy as np
import pandas as pd

from app.src.mlops.shared.grader.noise import ColSpec, perturb


def _df():
    return pd.DataFrame(
        {
            "cont": [1.0, 2.0, np.nan, 4.0],
            "disc": [3, 5, 7, np.nan],
            "cat": ["a", "b", None, "d"],
            "ID": [10, 11, 12, 13],
        }
    )


def test_continuous_jitters_nonnull_only():
    schema = {"cont": ColSpec("continuous", scale=1.0), "cat": ColSpec("keep")}
    out = perturb(_df(), schema, np.random.default_rng(0))
    # the nan stays nan, the rest moved
    assert pd.isna(out["cont"].iloc[2])
    moved = [out["cont"].iloc[i] != v for i, v in zip((0, 1, 3), (1.0, 2.0, 4.0))]
    assert all(moved)


def test_int_rounds_and_clips_and_keeps_nan():
    schema = {"disc": ColSpec("int", scale=2.0, low=0, high=6)}
    out = perturb(_df(), schema, np.random.default_rng(1))
    vals = out["disc"].dropna()
    assert (vals == vals.round()).all()           # integral
    assert vals.min() >= 0 and vals.max() <= 6     # clipped
    assert pd.isna(out["disc"].iloc[3])            # nan preserved


def test_keep_and_categorical_left_untouched():
    schema = {"cat": ColSpec("keep"), "ID": ColSpec("keep")}
    df = _df()
    out = perturb(df, schema, np.random.default_rng(2))
    assert out["cat"].tolist()[:2] == ["a", "b"]
    assert out["ID"].tolist() == [10, 11, 12, 13]


def test_deterministic_for_same_seed():
    schema = {"cont": ColSpec("continuous", scale=1.0)}
    a = perturb(_df(), schema, np.random.default_rng(7))
    b = perturb(_df(), schema, np.random.default_rng(7))
    assert a["cont"].equals(b["cont"])


def test_missing_column_in_schema_is_ignored():
    out = perturb(_df(), {"does_not_exist": ColSpec("continuous", scale=1.0)}, np.random.default_rng(0))
    assert out["cont"].iloc[0] == 1.0  # nothing changed
