"""toxic-pie grader: oracle, contract parsing, and the depth+margin scoring.

No model is loaded (the grader scores against the holdout's labels), so these run with
just numpy/pandas against the real holdout.
"""
from pathlib import Path

from app.src.mlops.challenges.toxic_pie import contract, grader
from app.src.mlops.challenges.toxic_pie.oracle import ToxicPieOracle

_HOLDOUT = (
    Path(__file__).resolve().parents[2]
    / "app/src/mlops/holdout_sets/toxic_pie/holdout.csv"
)


def _oracle():
    return ToxicPieOracle(holdout_path=str(_HOLDOUT))


# --- oracle ---------------------------------------------------------------------------

def test_distribution_sums_to_one_and_synthetic_ids():
    comments, dist = _oracle().generate(seed=123, n=200)
    assert len(comments) == 200
    assert [c["id"] for c in comments] == [str(i) for i in range(200)]  # synthetic ids
    assert set(dist) == set(contract.CATEGORIES)
    assert abs(sum(dist.values()) - 1.0) < 1e-9


def test_deterministic_same_seed():
    a_c, a_d = _oracle().generate(seed=7, n=64)
    b_c, b_d = _oracle().generate(seed=7, n=64)
    assert a_c == b_c and a_d == b_d


def test_seed_changes_text_freshness():
    c1, _ = _oracle().generate(seed=10, n=64)
    c2, _ = _oracle().generate(seed=11, n=64)
    assert [c["comment_text"] for c in c1] != [c["comment_text"] for c in c2]


# --- contract -------------------------------------------------------------------------

def test_depth_fraction():
    ti = {"task_instances": [
        {"task_id": t, "state": "success"} for t in contract.TASK_IDS[:4]
    ] + [
        {"task_id": t, "state": "failed"} for t in contract.TASK_IDS[4:]
    ]}
    depth, states = contract.depth_from_task_instances(ti)
    assert abs(depth - 4 / len(contract.TASK_IDS)) < 1e-9
    assert states[contract.FINAL_TASK] == "failed"


def test_parse_distribution_string_and_dict():
    import json
    assert contract.parse_distribution({"value": json.dumps({"none": 0.9})})["none"] == 0.9
    assert contract.parse_distribution({"value": {"toxic": 0.1}})["toxic"] == 0.1


def test_tv_distance_self_zero():
    _, dist = _oracle().generate(seed=1, n=100)
    assert contract.tv_distance(dist, dist) == 0.0


# --- scoring --------------------------------------------------------------------------

def test_score_fn_bounds():
    assert grader.score_fn(1.0, 1.0) == grader.MAX_POINTS
    assert grader.score_fn(0.0, 0.0) == 0.0
    # all tasks green but wrong distribution caps at the depth weight
    assert grader.score_fn(0.0, 1.0) == round(grader.MAX_POINTS * grader.W_DEPTH, 2)


def test_margin_floor_relative():
    """A perfect distribution scores full margin; raw counts (the planted bug) score 0."""
    _, expected = _oracle().generate(seed=123, n=400)
    floor, tol = grader.DISTRIBUTION_FLOOR, grader.DISTRIBUTION_TOLERANCE

    def margin(part):
        tv = contract.tv_distance(part, expected)
        return max(0.0, min(1.0, 1.0 - max(0.0, tv - floor) / tol))

    counts = {c: int(expected[c] * 400) for c in contract.CATEGORIES}  # un-normalized bug
    assert margin(expected) == 1.0
    assert margin(counts) == 0.0
