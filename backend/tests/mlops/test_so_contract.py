import pytest

from app.src.mlops.challenges.scale_out import contract


def test_build_payload():
    insts = [{"ID": 0, "eid": 1, "k": 2, "v": 3}]
    assert contract.build_payload(insts) == {"instances": insts}


def test_parse_predictions_ok():
    payload = {"predictions": [{"ID": 0, "prediction": 0.5}, {"ID": 1, "prediction": "0.25"}]}
    out = contract.parse_predictions(payload, [0, 1])
    assert out == {0: 0.5, 1: 0.25}      # string coerces to float


@pytest.mark.parametrize("payload", [
    [], {"predictions": "nope"}, {"predictions": [{"ID": 0}]},
    {"predictions": [{"prediction": 0.1}]},
])
def test_parse_predictions_malformed(payload):
    with pytest.raises(ValueError):
        contract.parse_predictions(payload, [0])


def test_parse_predictions_missing_id():
    with pytest.raises(ValueError):
        contract.parse_predictions({"predictions": [{"ID": 0, "prediction": 0.1}]}, [0, 1])


def test_parse_query_ok():
    buckets, count = contract.parse_query({"buckets": {"1": -5, "88": 12}, "count": 7})
    assert buckets == {"1": -5, "88": 12} and count == 7


@pytest.mark.parametrize("payload", [
    "nope",
    {"buckets": [], "count": 1},
    {"buckets": {}, "count": "1"},
    {"buckets": {"1": 1.5}, "count": 1},      # non-integer value
    {"buckets": {"1": True}, "count": 1},      # bool is not a valid int value
    {"buckets": {"1": 1}, "count": True},      # bool count
    {"buckets": {"1": 1}},                      # missing count
])
def test_parse_query_malformed(payload):
    with pytest.raises(ValueError):
        contract.parse_query(payload)
