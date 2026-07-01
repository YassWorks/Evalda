"""Wire contract for toxic-pie.

The grader speaks to the participant's reverse proxy on one port:
  - POST /store-data        land a batch of comments
  - the Airflow REST API    trigger the DAG, poll task states, read the result XCom
    (reached at /api/v2/... through the proxy)

Categorization reduces each comment to one of 7 categories. The participant's pipeline
builds the distribution from the model; the grader's truth is built from the holdout's
human labels with the same aggregate (see oracle). Both land in this category space.
"""
import json

LABEL_COLS = ["toxic", "severe_toxic", "obscene", "threat", "insult", "identity_hate"]
NONE_CATEGORY = "none"
CATEGORIES = [NONE_CATEGORY] + LABEL_COLS

DAG_ID = "toxicity_pipeline"

# the fixed task skeleton the depth metric scores (success / total). Must match the
# task_ids the starter DAG exposes (TaskGroup members are dotted).
TASK_IDS = (
    "ingest_batch",
    "preprocess.validate_comments",
    "preprocess.normalize_text",
    "preprocess.dedupe_comments",
    "score_comments",
    "assign_categories",
    "compute_distribution",
)
FINAL_TASK = "compute_distribution"


def store_payload(batch_id: str, comments: list[dict]) -> dict:
    return {"batch_id": batch_id, "comments": comments}


def trigger_body(batch_id: str, run_id: str) -> dict:
    # Airflow 3 REST requires `logical_date` (422 without it); null is accepted for a
    # manual run and lets Airflow assign the timing.
    return {"dag_run_id": run_id, "logical_date": None, "conf": {"batch_id": batch_id}}


def parse_run_state(payload) -> str | None:
    if not isinstance(payload, dict):
        raise ValueError("dagRun response is not an object")
    return payload.get("state")


def depth_from_task_instances(payload) -> tuple[float, dict]:
    """Fraction of the fixed skeleton tasks that reached `success`, plus the raw states."""
    if not isinstance(payload, dict):
        raise ValueError("taskInstances response is not an object")
    tis = payload.get("task_instances")
    if not isinstance(tis, list):
        raise ValueError("missing 'task_instances'")
    states = {ti.get("task_id"): ti.get("state") for ti in tis if isinstance(ti, dict)}
    success = sum(1 for tid in TASK_IDS if states.get(tid) == "success")
    return success / len(TASK_IDS), states


def parse_distribution(xcom_payload) -> dict:
    """Pull the distribution dict out of an XCom-entry response. The value may come back
    as a JSON string or already decoded."""
    if not isinstance(xcom_payload, dict):
        raise ValueError("xcom response is not an object")
    value = xcom_payload.get("value")
    if isinstance(value, str):
        value = json.loads(value)
    if not isinstance(value, dict):
        raise ValueError("xcom value is not a distribution object")
    return {str(k): float(v) for k, v in value.items()}


def tv_distance(p: dict, q: dict) -> float:
    """Total-variation distance over CATEGORIES."""
    return 0.5 * sum(abs(p.get(c, 0.0) - q.get(c, 0.0)) for c in CATEGORIES)
