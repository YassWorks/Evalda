"""Wire contract for serve-sla. Mirrors contracts/example_{request,response}.json.

request : {"instances":   [ {"ID": int, <features...>}, ... ]}
response: {"predictions": [ {"ID": int, "prediction": float}, ... ]}
"""


def build_payload(instances: list[dict]) -> dict:
    return {"instances": instances}


def parse_predictions(payload, expected_ids) -> dict:
    """Return {ID: prediction}. Raises if the response is malformed or incomplete."""
    if not isinstance(payload, dict):
        raise ValueError("response is not a JSON object")
    preds = payload.get("predictions")
    if not isinstance(preds, list):
        raise ValueError("missing or non-list 'predictions'")

    out = {}
    for item in preds:
        if not isinstance(item, dict) or "ID" not in item or "prediction" not in item:
            raise ValueError("each prediction needs 'ID' and 'prediction'")
        out[item["ID"]] = float(item["prediction"])  # raises on non-numeric

    missing = [i for i in expected_ids if i not in out]
    if missing:
        raise ValueError(f"{len(missing)} requested ID(s) missing from response")
    return out
