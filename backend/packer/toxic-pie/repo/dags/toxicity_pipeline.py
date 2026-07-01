"""Community toxicity analytics pipeline (dag_id: toxicity_pipeline).

Triggered per batch via the Airflow REST API. The batch is landed by /store-data; the run
conf carries the batch_id telling the run which landed batch to read:

    conf = {"batch_id": "b-0001"}

Stages: ingest -> preprocess (validate / normalize / dedupe) -> score -> assign categories
-> compute distribution. The final task returns the class distribution for the batch.

--- handover note -----------------------------------------------------------------------
unfinished and not happy. right now it doesn't even import in the scheduler. the scoring
step isn't handing anything usable to the next task, and the categories looked wrong on the
last batch I ran. needs a real pass before anyone trusts the numbers.            -- M.
-----------------------------------------------------------------------------------------
"""
from __future__ import annotations

from datetime import datetime

from airflow.sdk import dag, task, get_current_context, TaskGroup

from toxicity import settings  # noqa: F401  (kept for parity with the rest of the module)
from toxicity.ingest import load_batch
from toxicity.preprocess import (
    validate_comments as _validate,
    normalize_text as _normalize,
    dedupe_comments as _dedupe,
)
from toxicity.scoring import ToxicityScoreOperator
from toxicity.aggregate import (
    assign_categories as _assign,
    compute_distribution as _distribution,
)


@dag(
    dag_id="toxicity_pipeline",
    schedule=None,
    start_date=datetime(2024, 1, 1),
    catchup=False,
    tags=["toxicity", "analytics"],
)
def toxicity_pipeline():

    @task
    def ingest_batch():
        ctx = get_current_context()
        batch_id = ctx["dag_run"].conf["batch_id"]
        return load_batch(batch_id)

    rows = ingest_batch()

    with TaskGroup(group_id="preprocess"):
        @task
        def validate_comments(r):
            return _validate(r)

        @task
        def normalize_text(r):
            return _normalize(r)

        @task
        def dedupe_comments(r):
            return _dedupe(r)

        preprocessed = dedupe_comments(normalize_text(validate_comments(rows)))

    score = ToxicityScoreOperator(
        task_id="score_comments",
        input_task_id="preprocess.dedupe_comments",
    )
    preprocessed >> score

    @task
    def assign_categories(scored):
        return _assign(scored)

    @task
    def compute_distribution(categorized):
        return _distribution(categorized)

    compute_distribution(assign_categories(score.output))


toxicity_pipeline()
