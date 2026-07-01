"""Landing-zone IO for batches dropped by the /store-data endpoint."""
import json
from pathlib import Path


def batch_path(landing_dir, batch_id: str) -> Path:
    return Path(landing_dir) / f"{batch_id}.json"


def read_batch(landing_dir, batch_id: str) -> list[dict]:
    """Load a landed batch. Expects {"batch_id": ..., "comments": [...]}."""
    with open(batch_path(landing_dir, batch_id)) as f:
        payload = json.load(f)
    return payload["comments"]
