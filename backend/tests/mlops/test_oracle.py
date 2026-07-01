"""Oracle logic, with the catboost/lightgbm serving layer mocked out.

We stub `serve_sla.serving` in sys.modules before importing the oracle, so no ML
deps are needed: predict_frame becomes a cheap deterministic function of the row.
"""
import sys
import types
from pathlib import Path

import numpy as np

_BACKEND = Path(__file__).resolve().parents[2]
_HOLDOUT = _BACKEND / "app/src/mlops/holdout_sets/serve_sla/holdout.csv"
_DATA_DICT = _BACKEND / "app/src/mlops/challenges/serve_sla/serving/data_dictionary.csv"

# --- stub the serving package before importing the oracle ---
_PKG = "app.src.mlops.challenges.serve_sla.serving"
_fake = types.ModuleType(_PKG)
_calls = {"last_len": None}


def _fake_predict_frame(df):
    _calls["last_len"] = len(df)
    # depends on row content (jittered per seed) so different seeds -> different truth
    a = df["donor_age"].fillna(0).to_numpy(dtype=float)
    b = df["age_at_hct"].fillna(0).to_numpy(dtype=float)
    return (a + b) * 0.001


_fake.predict_frame = _fake_predict_frame
_fake_cfg = types.ModuleType(_PKG + ".config")
_fake_cfg.DATA_DICT = _DATA_DICT
_fake.config = _fake_cfg
sys.modules[_PKG] = _fake
sys.modules[_PKG + ".config"] = _fake_cfg

from app.src.mlops.challenges.serve_sla.oracle import ServeSlaOracle  # noqa: E402


def _oracle():
    return ServeSlaOracle(holdout_path=str(_HOLDOUT))


def test_shapes_and_synthetic_ids():
    inst, truth = _oracle().generate(seed=123, n=32)
    assert len(inst) == 32
    assert [i["ID"] for i in inst] == list(range(32))      # fresh synthetic ids
    assert set(truth) == set(range(32))
    assert _calls["last_len"] == 32                          # truth computed on wire frame


def test_targets_dropped_features_kept():
    inst, _ = _oracle().generate(seed=1, n=4)
    row = inst[0]
    assert "efs" not in row and "efs_time" not in row
    assert "race_group" in row and "donor_age" in row


def test_deterministic_same_seed():
    a_inst, a_truth = _oracle().generate(seed=7, n=16)
    b_inst, b_truth = _oracle().generate(seed=7, n=16)
    assert a_inst == b_inst
    assert a_truth == b_truth


def test_seed_changes_inputs_and_truth():
    _, t1 = _oracle().generate(seed=10, n=16)
    _, t2 = _oracle().generate(seed=11, n=16)
    assert t1 != t2


def test_nulls_serialized_as_none():
    inst, _ = _oracle().generate(seed=3, n=64)
    assert any(v is None for row in inst for v in row.values())


def test_schema_numeric_only():
    schema = _oracle().schema
    assert schema["donor_age"].kind == "continuous"
    assert schema["age_at_hct"].kind == "continuous"
    assert schema["ID"].kind == "keep"
    assert schema["efs"].kind == "keep"
    assert any(s.kind == "int" for s in schema.values())   # discrete numerics jittered
    # categorical/string columns are never perturbed
    assert schema["race_group"].kind == "keep"
