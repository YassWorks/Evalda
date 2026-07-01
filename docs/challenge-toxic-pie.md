# Challenge: The Toxicity Pipeline (Toxic-Pie)

Full participant brief: [backend/packer/toxic-pie](../backend/packer/toxic-pie/README.md)

## Premise

The participant inherits a data-science handover: a frozen toxicity model and a **broken, unfinished Airflow pipeline** that is supposed to score batches of comments and roll them up into a per-community "health pie" — the share of clean vs. each kind of toxic comment. The scoring step isn't even wired to the model, and nothing stands in front of the pipeline that a dashboard backend could call.

This is an operations task, not a modeling one. The model is done and frozen; the work is repairing the DAG, completing the pipeline, and standing up the service surface — everything behind one door.

## What the participant receives

- A VM with **Airflow already running** as systemd services, the model dependencies pre-installed in a venv, and the handover repo in place.
- The frozen NB-SVM model bundle and `predict_frame()`, the reference scoring path.
- The **wire contract**: a batch lands at `/store-data`, the pipeline processes it, and the resulting class distribution is read back from `/result`.
- Open internet — they install and run whatever they need on top.

## How grading works

The grader treats the VM as a black box, with one twist unique to this challenge: besides calling the participant's public endpoints, it also logs into **Airflow's REST API** (with a fixed admin account baked into the AMI) to trigger and poll the DAG run — so a pipeline that only *looks* finished but never actually executes in Airflow scores nothing.

1. The grader generates a fresh, seeded batch of comments (with realistic text noise mixed in) and computes the reference class distribution by running the frozen model itself — the generator is the oracle.
2. It POSTs the batch to the participant's `/store-data`, triggers the DAG, and polls the run to completion.
3. It reads the final distribution from the participant's `/result` and compares it to the reference within a tolerance.

## Scoring

```
score = w_final × final_distribution_margin + w_depth × pipeline_depth
```

- **Final margin** — how close the reported distribution is to the reference, with a floor calibrated to what a perfectly wired pipeline achieves (text noise means even perfection isn't exactly zero distance).
- **Pipeline depth** — partial credit for how far through the pipeline stages a batch makes it, so a team that fixed the ingest but not the aggregation still scores above zero.

A pipeline that produces the right number the wrong way (bypassing Airflow) fails the DAG-run check; a pipeline that runs but computes garbage loses the margin. Both halves have to be real.

## Why it holds up

- **Fresh batch per grade.** Inputs are generated and seeded per run, so hardcoding a previously observed answer fails on the next batch.
- **The DAG must actually run.** Grading is anchored on Airflow's own run state via its API, not on the participant's word.
- **Depth scoring smooths the cliff.** An all-or-nothing pipeline challenge punishes near-misses brutally; partial credit keeps mid-field teams differentiated.
- **AI-resistant.** An AI can explain Airflow; the participant still has to debug a real scheduler, a real import error, and a real service on a real box.
