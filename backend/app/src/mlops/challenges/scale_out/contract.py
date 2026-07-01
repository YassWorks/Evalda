"""Wire contract for scale-out. Mirrors contracts/example_{request,response,query}.json.

request : {"instances": [ {"ID": int, "eid": int, "k": int, "v": int, <features...>}, ... ]}
response: {"predictions": [ {"ID": int, "prediction": float}, ... ]}
query   : {"buckets": {"<k>": int, ...}, "count": int}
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


def parse_query(payload) -> tuple[dict, int]:
    """Return (buckets, count). Buckets keyed by str(k) -> int value (LWW per key).
    Raises if the response is malformed."""
    if not isinstance(payload, dict):
        raise ValueError("query response is not a JSON object")
    buckets = payload.get("buckets")
    count = payload.get("count")
    if not isinstance(buckets, dict):
        raise ValueError("missing or non-object 'buckets'")
    if not isinstance(count, int) or isinstance(count, bool):
        raise ValueError("missing or non-integer 'count'")

    out = {}
    for k, v in buckets.items():
        # keys are JSON object keys (always strings); values must be integers
        if isinstance(v, bool) or not isinstance(v, int):
            raise ValueError("each bucket value must be an integer")
        out[str(k)] = v
    return out, count
