# `toxicity_pipeline` , the analytics pipeline

Turns a batch of comments into the class-distribution pie for the Trust & Safety dashboard.
It is **handed over broken and unfinished**, across several files, getting it to produce the
correct distribution for a batch is the job.

## Layout

```
dags/
  toxicity_pipeline.py     the DAG itself (task wiring)
  toxicity/
    settings.py            paths, categories, the confidence threshold
    ingest.py              read the landed batch
    preprocess.py          validate / normalize / dedupe
    scoring.py             ToxicityScoreOperator (runs the model)
    aggregate.py           categories + distribution
    io_utils.py            landing-zone IO
    scoring_v2.py          parked experiment, not used
```

The logic is spread across `toxicity/`; the DAG file just wires the tasks together. Expect
to read more than one file to track a problem down.

## How a run works (when it works)

Triggered per batch via the Airflow REST API. The comment batch is delivered out-of-band to
your `/store-data` endpoint, which lands it; the run **conf** carries only the pointer:

```json
{ "batch_id": "b-0001" }
```

Stages (these are the task ids the run exposes):

```
ingest_batch
  -> preprocess.validate_comments -> preprocess.normalize_text -> preprocess.dedupe_comments
  -> score_comments
  -> assign_categories
  -> compute_distribution
```

`compute_distribution` is the last task, and its return value is the result that gets read
back out of the run.

## The contract (match it exactly)

Each comment's six label probabilities come from the shipped model. If the largest is
**below 0.5**, the comment is `none`. Otherwise its category is the **single highest-scoring
label** (ties break by the order below). The batch result is the **proportion** of comments
in each category, over the whole batch, summing to **1**:

```
none, toxic, severe_toxic, obscene, threat, insult, identity_hate
```

## Where batches land

`/store-data` writes each batch to the directory the box exports as `TOXIC_LANDING_DIR`, as
`<batch_id>.json`. The pipeline reads from the same place. If the run can't find a batch,
that's the first thing to check.

## Iterate on the VM

Airflow is **already running** as systemd services (see the top-level brief), you don't
start it. Just edit the files under `dags/`; the dag-processor re-parses them within a few
seconds. Drive it with the same venv + `AIRFLOW_HOME` the services use:

```bash
export AIRFLOW_HOME=~/airflow
AF=~/challenge/repo/.venv/bin/airflow

$AF dags list-import-errors      # why the DAG isn't showing up yet
$AF dags reserialize             # force an immediate re-parse

# drop a batch where the pipeline reads it, then trigger a run on it:
cp dags/sample_batch.json ~/challenge/landing/b-0001.json
$AF dags trigger toxicity_pipeline --conf '{"batch_id": "b-0001"}'
```

Watch the run in the UI (`127.0.0.1:8081`, login in the brief; SSH-tunnel it or route it
through your proxy) or follow `journalctl -u airflow-scheduler -f`.
`dags/sample_batch.json` is a tiny mixed batch (clean + toxic) for iteration.

The DAG imports `predict_frame` from the repo root; the running services already have the
model deps and the repo on `PYTHONPATH`, so that resolves out of the box. If the DAG never
appears in the UI, check import errors first, something is stopping it from loading.

## How it's scored

- **How far the run gets:** each task that reaches success earns partial credit.
- **Whether the answer is right:** the final distribution is compared to the reference
  within a tolerance.

Getting every task to run is most of the battle; getting the distribution to *match* is the
rest. A run that finishes but produces the wrong numbers is not done.
