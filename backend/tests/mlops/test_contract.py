import pytest

from app.src.mlops.challenges.serve_sla import contract


def test_build_payload_wraps_instances():
    inst = [{"ID": 1, "x": 2}]
    assert contract.build_payload(inst) == {"instances": inst}


def test_parse_predictions_happy():
    payload = {"predictions": [{"ID": 1, "prediction": 0.5}, {"ID": 2, "prediction": "0.25"}]}
    out = contract.parse_predictions(payload, [1, 2])
    assert out == {1: 0.5, 2: 0.25}  # strings coerced to float


@pytest.mark.parametrize(
    "payload",
    [
        ["not", "a", "dict"],
        {"no_predictions_key": []},
        {"predictions": "not-a-list"},
        {"predictions": [{"ID": 1}]},                     # missing 'prediction'
        {"predictions": [{"prediction": 0.1}]},           # missing 'ID'
        {"predictions": [{"ID": 1, "prediction": "x"}]},  # non-numeric
    ],
)
def test_parse_predictions_rejects_malformed(payload):
    with pytest.raises(ValueError):
        contract.parse_predictions(payload, [1])


def test_parse_predictions_rejects_incomplete():
    payload = {"predictions": [{"ID": 1, "prediction": 0.5}]}
    with pytest.raises(ValueError):
        contract.parse_predictions(payload, [1, 2])  # ID 2 missing
