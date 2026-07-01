# Challenge: The Toxicity Pipeline

> **Your role:** MLOps / Data Engineer @ **Commons** (a community discussion platform)
> **Your job:** the data-science team shipped a toxicity model and a half-built Airflow
> pipeline for the Trust & Safety dashboard. The pipeline is broken and unfinished, and
> there's no service in front of it. Make it run, end to end, behind one door.

---

## The story

Commons runs thousands of communities, and Trust & Safety wants a single number on the
dashboard for each one: **what share of this community's comments are clean, and what
share are each kind of toxic**, the "community health" pie. The data-science team trained a
toxicity model to power it, wired up an Airflow pipeline to score a batch of comments and
roll the results into that distribution, then got pulled onto an incident and never
finished.

What they left you is in [`repo/`](repo/): the trained model, the code that built it, and a
pipeline that does not work. The scoring step isn't even connected to the model. The last
time it ran on a real batch, the numbers were wrong. And it's just a pipeline, there is
nothing standing in front of it that the dashboard's backend can actually call.

This is not a modeling problem. The model is done, frozen, and not yours to improve. Your
problem is **operations**: stand up the service surface, then get the pipeline to produce
the correct analytic for any batch you're handed.

---

## What you're handed

A fresh VM (specs identical for every team, open internet, install whatever you like) and
the team's repo:

| Path | What it is |
|------|------------|
| [`repo/`](repo/) | The data-science handover, exactly as they left it |
| [`repo/predict.py`](repo/predict.py) | `predict_frame(df) -> probs`, **the reference scoring path**, the source of truth |
| [`repo/models/`](repo/models/) | The trained NB-SVM bundle (tf-idf + per-label models) |
| [`repo/dags/`](repo/dags/) | The **broken, unfinished Airflow pipeline** you fix and complete |
| [`repo/requirements.txt`](repo/requirements.txt) | The **exact** versions the bundle was built with |
| [`contracts/`](contracts/) | The wire contract the grader holds you to |

Start by reading [`repo/README.md`](repo/README.md) and [`repo/dags/README.md`](repo/dags/README.md).

> **Use the given model, don't retrain it.** The model is frozen and isn't the point, the
> work is the pipeline around it. The grader compares your batch's class distribution to a
> reference within a tolerance, so a correctly wired pipeline scores full marks on its own;
> retraining buys nothing. Everything in `repo/` *except the model bundle* is yours to tear
> apart. The runtime venv (`~/challenge/repo/.venv`) already has the exact versions, so the
> bundle loads correctly out of the box.

---

## What's already running on the VM

You boot into a ready stack, no Airflow install or setup needed:

- **Airflow 3.0.3** (model deps in the same venv at `~/challenge/repo/.venv`), running as
  systemd services that auto-start on boot:
  - `airflow-apiserver` , REST API + UI on **`127.0.0.1:8081`**
  - `airflow-scheduler` , executes tasks
  - `airflow-dag-processor` , parses `~/challenge/repo/dags`
  - check with `systemctl status 'airflow-*'`, logs via `journalctl -u airflow-scheduler`
- **Airflow login** (UI and REST): `admin` / the password baked at AMI build time
  (default `evalda-grader-pw`, override via the `airflow_admin_password` Ansible var)
  - ⚠️ **The grader logs in with this account.** Keep it working, if you change or remove
    it, or otherwise wall off Airflow, grading can't reach your pipeline and you score 0.
  - To see the UI, SSH-tunnel `127.0.0.1:8081` or route it through your own proxy.
- **Batch landing dir**: `~/challenge/landing` (exported as `$TOXIC_LANDING_DIR`), where
  `/store-data` must drop batches and the pipeline reads them.

The pipeline itself is broken and unfinished, that's the work. (The DAG won't even appear
in the UI until you fix what's stopping it from importing.)

## What you build

### 1. One door: a reverse proxy on port `8080`

The grader reaches your VM on **one port only, `8080`**, and behind it expects to find
three different things. Standing up a reverse proxy that routes them is part of the job:

| Route | Goes to | What it's for |
|-------|---------|---------------|
| `GET /health` | your readiness signal | the grader polls this before grading; green only when the whole stack is up |
| `POST /store-data` | your ingest endpoint | receives `{batch_id, comments}`; persist the batch keyed by `batch_id` where your DAG can read it (the run is triggered with that same `batch_id`) |
| `/auth/*` and `/api/*` | the Airflow API on `127.0.0.1:8081` | so the grader can log in, trigger the pipeline, watch task states, and read results |

How you wire that (nginx, Caddy, a small app, your call) is up to you, but all of it must
answer on `8080`. Note the grader **logs into Airflow** (`POST /auth/token`) before using
the API, so both `/auth` and `/api` must reach Airflow.

### 2. A pipeline that runs and is right

Fix and complete the Airflow pipeline in [`repo/dags/`](repo/dags/) so that, given a batch
of comments, a run scores every comment with the shipped model, reduces each to a single
category, and emits the **class distribution** for the batch.

**The categorization contract (match it exactly, this is how the reference is defined):**
take each comment's six label probabilities. If the largest is **below `0.5`**, the comment
is `none`. Otherwise its category is the **single highest-scoring label** (ties break by the
order below). The batch result is the **proportion** of comments in each category, over the
whole batch, summing to `1`:

```
none, toxic, severe_toxic, obscene, threat, insult, identity_hate
```

The pipeline's final task returns this distribution. See
[`repo/dags/README.md`](repo/dags/README.md) for how the run is triggered and where the
result is read from.

---

## How you're graded

The grader treats your VM as a **black box**. It hands your pipeline a batch and judges two
things: **how far the run gets**, and **whether the final distribution is right**.

```
score  =  0.6 * correctness  +  0.4 * progress
```

- **Progress** rewards how much of the pipeline runs: each stage that reaches success earns
  partial credit. A half-fixed pipeline still scores.
- **Correctness** compares your final distribution to the reference within a tolerance, the
  closer, the more credit. A run that finishes but produces the wrong numbers earns the
  progress credit and little else.

Because correctness is weighted heaviest, building the scaffolding gets you partway, but
only a pipeline that actually produces the right pie approaches full marks.

Every batch the grader sends is **lightly perturbed** (a few harmless characters sprinkled
in) so you can't cache results from a previous run. It doesn't change what a comment is, so
a correct pipeline handles it without noticing.

---

## The grading flow, step by step

1. **Readiness.** The grader polls `GET /health` (through your proxy) until it's green, or
   times out and aborts. Nothing starts until you're up.
2. **Ingest.** It `POST`s a comment batch to `/store-data` (through your proxy). Your
   endpoint lands it where the DAG expects.
3. **Trigger.** It triggers the pipeline via the Airflow REST API (through your proxy),
   passing a `batch_id` so the run knows which batch to read.
4. **Watch.** It polls the run's task states to measure how far the pipeline gets.
5. **Read.** It reads the final class distribution from the last task's output (XCom) and
   compares it to the reference.

---

## Rules

- **The VM is yours.** Open internet, install any stack. Identical hardware for every team,
  so the result measures engineering, not budget.
- **One port.** Everything the grader touches answers on `8080`, behind your reverse proxy.
- **Serve the given model.** Reproduce the shipped bundle's outputs; don't retrain.
- **Limited submissions.** Each grade costs one of a fixed number of tries (per team).
  Don't burn them on what a local run would have caught.

---

## Definition of done

A VM where, behind a reverse proxy on `8080`:

1. `GET /health` reports ready, and
2. `POST /store-data` accepts a batch, and
3. triggering the Airflow pipeline produces, in the final task, the **correct class
   distribution** for that batch.

Get all three and you've done what every real ML team eventually has to: taken a model and
a pile of half-finished pipeline code and turned it into something the rest of the company
can actually call. Good luck.
