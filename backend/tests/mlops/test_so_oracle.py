"""scale-out oracle logic, with the xgboost serving layer mocked out.

We stub `scale_out.serving` in sys.modules before importing the oracle, so no ML deps
are needed: predict_frame becomes a cheap deterministic function of the row.
"""
import sys
import types
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[2]
_HOLDOUT = _BACKEND / "app/src/mlops/holdout_sets/scale_out/holdout.csv"
_DATA_DICT = _BACKEND / "app/src/mlops/challenges/scale_out/serving/data_dictionary.csv"

_PKG = "app.src.mlops.challenges.scale_out.serving"
_fake = types.ModuleType(_PKG)
_calls = {"last_len": None}


def _fake_predict_frame(df):
    _calls["last_len"] = len(df)
    # depends on row content (jittered per seed) so different seeds -> different truth
    return df["LapTime (s)"].fillna(0).to_numpy(dtype=float) * 0.001


_fake.predict_frame = _fake_predict_frame
_fake_cfg = types.ModuleType(_PKG + ".config")
_fake_cfg.DATA_DICT = _DATA_DICT
_fake.config = _fake_cfg
sys.modules[_PKG] = _fake
sys.modules[_PKG + ".config"] = _fake_cfg

from app.src.mlops.challenges.scale_out.oracle import ScaleOutOracle  # noqa: E402


def _oracle():
    return ScaleOutOracle(holdout_path=str(_HOLDOUT))


def test_shapes_and_synthetic_ids():
    inst, truth = _oracle().generate(seed=123, n=32)
    assert len(inst) == 32
    assert [i["ID"] for i in inst] == list(range(32))      # fresh synthetic ids
    assert set(truth) == set(range(32))
    assert _calls["last_len"] == 32                          # truth computed on wire frame


def test_target_dropped_features_kept():
    inst, _ = _oracle().generate(seed=1, n=4)
    row = inst[0]
    assert "PitNextLap" not in row and "id" not in row       # target + raw id dropped
    assert "Compound" in row and "LapTime (s)" in row        # features kept


def test_no_ledger_fields_from_oracle():
    # eid/k/v are stamped by the harness, never by the oracle
    inst, _ = _oracle().generate(seed=1, n=4)
    assert not any(key in inst[0] for key in ("eid", "k", "v"))


def test_deterministic_same_seed():
    a_inst, a_truth = _oracle().generate(seed=7, n=16)
    b_inst, b_truth = _oracle().generate(seed=7, n=16)
    assert a_inst == b_inst and a_truth == b_truth


def test_seed_changes_truth():
    _, t1 = _oracle().generate(seed=10, n=16)
    _, t2 = _oracle().generate(seed=11, n=16)
    assert t1 != t2


def test_schema_numeric_only():
    schema = _oracle().schema
    assert schema["LapTime (s)"].kind == "continuous"
    assert schema["Cumulative_Degradation"].kind == "continuous"
    assert schema["id"].kind == "keep"
    assert schema["PitNextLap"].kind == "keep"
    assert schema["Compound"].kind == "keep"                 # categorical never perturbed
    assert any(s.kind == "int" for s in schema.values())     # discrete numerics jittered
