# MLOps Challenge 3 — "Fix & Complete the Broken Analytics DAG"

> Status: **design locked** (except model + dataset and everything that pins to it).
> This document is the source of truth. Do not drift. Update it if a decision
> genuinely changes, and re-validate against the checklist at the bottom.

Slug: `toxic-pie`.
Existing siblings to mirror: `serve_sla`, `scale_out`.

---

## 1. Concept

A participant gets a VM running **Apache Airflow** with a DAG that is partly
**broken** (planted bugs) and partly **stubbed** (steps to implement from
scratch). Their job is to debug and complete it until it runs end-to-end and
produces the correct analytic.

Framing: a real-world **analytics pipeline**. Raw text comes in, the DAG runs
ML over it, and the final step computes a small **analytic summary** — a
**class distribution** (proportions per class) suitable for a pie chart.

This is the first **correctness/debugging** challenge. The existing two
(`serve_sla`, `scale_out`) are **performance/scaling** challenges. There is
**no performance axis here** — score comes purely from how much of the pipeline
works correctly.

## 2. Domain (dataset chosen — analytic reconciled)

NLP toxicity detection on the **Jigsaw toxic-comment** dataset. Each comment
carries **six independent binary labels** (`toxic, severe_toxic, obscene,
threat, insult, identity_hate`) — i.e. the underlying model is **multi-label**
(a comment can be several at once, or none).

**Reconciliation to a pie (locked):** the final analytic reduces each comment to
a **single category via `argmax`** over the six label probabilities, then takes
the **distribution over those categories** (sums to 1) → pie chart.
Serving + grading are unaffected by this reduction; it's a final-aggregation
step inside the DAG. `predict_frame` still returns the six per-label
probabilities; the argmax→single-category→distribution step lives in the DAG's
final task.

> Terminology discipline: the **model** is multi-label (six binary labels). The
> **final analytic** is a single-category distribution (argmax) rendered as a
> pie. Don't describe the *analytic* as "multi-label". In the DS repo, describe
> the model honestly as six per-label binary classifiers.

**Open:** the **`none`/normal** category. Most comments trip no label; `argmax`
over all-low probabilities still picks one of the six. Need a `none` category
(comment is `none` when max prob < threshold) or the distribution is garbage for
clean comments. Decide when designing the DAG analytic.

Model: **NB-SVM** (tf-idf + per-label NB-reweighted logistic regression). DS repo
crafted under `backend/packer/toxic-pie/repo/`. Holdout saved backend-side at
`backend/app/src/mlops/holdout_sets/toxic-pie/holdout.csv`.

## 3. Pipeline shape (the DAG) — MULTI-FILE MODULE

Replaces the single-file starter. A deliberately convoluted, hard-to-debug
**multi-file package** `repo/dags/toxicity/`, without drifting from the purpose
(toxicity analytics → class distribution).

**Complexity bundle (confirmed, grader-safe):** multi-file module (#1) + custom
operator/hook (#4) + XCom serialization trap (#6) + Variables/config-precedence
(#7) + parse-time import error (#8) + ingest/proxy path mismatch (#9) + red
herrings (#10).

> ⚠️ **Swap I made (flag): dropped #5 (branch + `trigger_rule`).** Branching
> introduces **skipped** task states, which complicate the depth metric
> (success vs skipped vs failed). To honour "keep the grader straightforward,"
> depth stays trivial = `green / total` over a chain with no by-design skips.
> Replaced #5 with the custom operator (#4) + a parallel **TaskGroup** (fan-out
> /fan-in, all tasks run). Re-add #5 if you want the gotcha and accept the grader
> handling skips.

Invariants regardless of structure:
- Ingest reads the batch the grader landed via `/store-data` (keyed by the
  `batch_id` passed in conf), NOT from conf directly.
- Fixed, grader-known `task_id`s; **no by-design skips** so depth = green/total.
- Public categorization contract (§5): `none` if `max < 0.5` else argmax;
  final task's XCom `return_value` = the class distribution (sums to 1).
- Bug taxonomy that keeps scoring honest: **throwing** bugs/stubs and the
  parse-time error bound depth; **silent** bugs pass green but are caught by the
  final-correctness margin. (Never a swallow-error-to-green bug — fakes depth.)

### Module layout + planted issues

```
repo/dags/
  toxicity_pipeline.py     DAG assembly (@dag, fixed task_ids, TaskGroup)
  toxicity/
    __init__.py
    settings.py            paths, threshold, categories, landing dir, Variables
    ingest.py              read landed batch by batch_id
    preprocess.py          validate + parallel normalize/dedup (TaskGroup)
    scoring.py             ToxicityScoreOperator / hook around predict_frame
    aggregate.py           argmax+none, distribution
    io_utils.py            landing paths, (de)serialization
    scoring_v2.py          RED HERRING (unused alt scorer)
```

| task_id | given | planted issue |
|---------|-------|---------------|
| `ingest_batch` | bug, throws | reads landing path that mismatches where `/store-data` writes (#9) + landing dir resolved via wrong Variable precedence (#7) |
| `validate_comments` | correct | — |
| `normalize_text` / `dedupe_comments` | TaskGroup, parallel | both run (no skips) |
| `merge_preprocessed` | correct fan-in | — |
| `score_comments` | bug, throws | custom `ToxicityScoreOperator` (#4) returns a numpy array via XCom → serialization fails (#6); fix → serializable list |
| `assign_categories` | bug, silent | argmax, no `none` threshold (threshold mis-resolved from settings/Variable, #7) |
| `compute_distribution` | bug, silent | raw counts, not proportions; final task, XCom `return_value` |

Plus a **parse-time import bug** (#8: a `from toxicity.x import` that should be
`from .x import`) so the DAG fails to load until fixed, and **red herrings**
(#10: `scoring_v2.py`, a dead `USE_EXPERIMENTAL` flag).

## 4. Architecture — reuse, don't reinvent

Follows the existing MLOps challenge architecture as closely as possible:

- Per-team VM, provisioned via Packer AMI + Terraform per challenge.
- Black-box grading over the network; grader talks to the VM only.
- Oracle / noise / truth all live **grader-side** (same as today). Nothing
  data-related is computed on the participant VM.
- Seeded per-grade input so results change every grade (anti-hardcode), same
  philosophy as the existing oracle perturbation.
- Reuses the shared grader scaffolding (hardened HTTP client, result writer,
  sandbox, Celery task) where applicable.

Key difference from the other two: the participant's deliverable is an
**Airflow DAG**, and the grader drives it via the **Airflow REST API** rather
than a synchronous `/predict`.

## 5. Wire protocol — ONE PORT (8080), participant-run reverse proxy

> **Single port 8080, intentionally.** The participant must stand up a **reverse
> proxy** on 8080 that fronts three things: `/health`, `/store-data`, and the
> **Airflow REST API**. This is deliberate added complexity — it tests their
> reverse-proxy / routing knowledge. We do NOT open extra ports and do NOT pass
> the batch via conf. (Do not "simplify" this away.)

1. **Health:** grader hits `/health` (proxied → participant's readiness signal
   for the whole stack). Down → `unreachable`, score 0.
2. **Ingest:** grader `POST`s the seeded + noised batch to `/store-data`
   (proxied → participant's app). Participant lands it wherever their DAG reads
   it. Their business; we don't intervene in *where*.
3. **Trigger:** grader triggers the DAG via the Airflow REST API (proxied) —
   `POST /api/v2/dags/{dag_id}/dagRuns`. Conf carries a small pointer (e.g. a
   `batch_id`) telling the DAG which landed batch to read.
4. **Depth:** poll `GET .../dagRuns/{run_id}/taskInstances` (proxied) and read
   per-task states **by the fixed skeleton `task_id`s** for the depth gradient.
5. **Result:** read the final **class distribution** from the last task's XCom
   `return_value` (proxied)
   (`GET .../taskInstances/{final_task}/xcomEntries/return_value`).

Why XCom for output: the result is a 7-number proportion vector, far under any
XCom size limit on a Postgres/SQLite metadata DB. No infra, no object-storage
XCom backend, no fetch endpoint.

### Categorization contract (public — oracle uses the identical rule)

Per comment: take the six label probabilities. If `max < 0.5` → category
`none`; else the single argmax label (ties broken by `LABEL_COLS` order).
Categories: `[none, toxic, severe_toxic, obscene, threat, insult,
identity_hate]`. Batch result = proportion per category, sums to 1. This rule
is documented to participants (it's the spec they implement); the planted bugs
are deviations from it.

### Rejected / deferred alternatives (so we don't relitigate)

- **conf-based ingest (no `/store-data`):** REJECTED. `/store-data` behind the
  reverse proxy is intentional complexity; the batch does NOT ride in conf.
- **`/fetch-results` participant endpoint:** forgeable — bypass the DAG, score
  in the endpoint, return correct results. XCom binds the result to the run.
- **S3 / object-storage XCom backend:** real + unlimited, but needs scoped creds
  on deliberately credential-less VMs. Reserve for a large-data challenge.

> IRL note: Airflow's REST API is a **control plane, not a data plane**. There
> is no streaming-results endpoint by design. Real pipelines write bulk output
> to a sink (S3/warehouse) and pass references via XCom. We sidestep all of
> this by making the final output an aggregate that is intrinsically tiny.

## 6. Editable surface

The **whole VM is the participant's**, consistent with `serve_sla` /
`scale_out`. No locked-down partitions. If they break their own Airflow, that's
on them — `/health` fails → score 0.

The starter DAG ships a **fixed skeleton of named `@task` functions** (known
`task_id`s), some buggy, some stubbed (`raise NotImplementedError`).
Participants fix bodies + wiring. They *may* rewrite the DAG with different
task ids, but then they forfeit the depth bonus and live on the final-
correctness score alone. Non-coercive.

## 7. Scoring (correctness-only)

Two weighted components: **final correctness dominant**.

```
margin       = max(0, 1 - TV_distance(pred_dist, oracle_dist) / tolerance)
depth        = green_stages / total_stages
total_points = (0.6 * margin + 0.4 * depth) * MAX_POINTS
```

- `W_final = 0.6`, `W_depth = 0.4`.
- `margin`: smooth credit as the predicted distribution approaches the oracle
  distribution. **Threshold-based, not exact match.** Natural distance metric:
  **total-variation distance** between the two proportion vectors (pin exact
  tolerance at implementation, depends on class count/data).
- `depth`: fraction of skeleton tasks that reached `success` state.
- Consequence by design: an all-green-but-wrong pipeline caps at ~400 (built
  the scaffolding, doesn't work); a partial build earns proportional depth
  credit; only a working pipeline within tolerance approaches `MAX_POINTS`.

### Why intermediate stages are graded green/not-green only

Participants implement stage bodies from scratch, so intermediate XCom formats
(tokens, embeddings) are participant-defined. The grader has no canonical
intermediate to verify against. Therefore the **only** correctness check is the
final class distribution; intermediate stages contribute "did this task reach
`success`," nothing more. This is why final correctness must dominate the
score (a stubbed-but-green task would otherwise farm depth points).

## 8. Anti-cheese

- **Seeded + noised data per grade** → output changes every grade, no hardcoding.
  **Noise mechanism (locked):** grader-side, before sending the batch, inject
  random *non-intrusive* characters at random positions into each comment —
  punctuation like `. , '` and the occasional stray letter (letters because some
  get filtered/normalised away downstream anyway). Light enough not to change the
  comment's meaning, enough that the exact text differs every grade so prior
  results can't be cached/replayed.
  - Applied **once, grader-side**, to the batch sent to `/store-data`.
  - Lives grader-side only (the `noise` module), never on the VM.
- **Final correctness read from the run's own XCom** → cannot be forged via a
  side endpoint; bound to the triggered run.
- **Depth read from real task states** → bypassing the DAG yields no task
  progression.

### 8a. Grader does NOT load/run the model (DIRECTIVE)

Unlike `serve_sla`/`scale_out` (regression — the grader must re-run the model
because noise shifts the target), here the class **label is treated as robust to
the light noise**. So the grader carries a **precomputed expected category per
holdout comment** and never loads the model at grade time. Grade-time compute =
inject noise + compare distributions. Light.

**Precompute (build time, offline, our side):** run `predict_frame` on the
**clean** holdout once, apply the categorization contract (none if `max < 0.5`
else argmax), store the category per comment alongside the holdout. The grader
ships with `holdout.csv` + these categories; it does not import the model.

**Grade time:** sample holdout rows (with their stored categories) → expected
distribution = distribution of those categories. Noise the sampled text → send to
`/store-data` → run the DAG → read participant distribution → compare. The
participant's model runs on *noised* text; we trust noised category ≈ clean
category, the small fraction that flip is absorbed by the `margin` tolerance.

**DECIDED (user): use the ground-truth labels already in `holdout.csv`** (the six
binary columns), not a model-precomputed category. Grader never runs the model.

> ⚠️ **Caveat to resolve at grader-build (flagged, not blocking):** the
> participant's pipeline emits a *single* category from the *model's
> probabilities* (argmax, none if `<0.5`), while truth here is *multi-hot human
> labels*. Two gaps to close in the grader:
> 1. **Reduction rule** for multi-hot truth → single category (e.g. `none` if all
>    zero; else a fixed priority among the positive labels). Must be defined so
>    the truth distribution lives in the same 7-category space.
> 2. **Tolerance** must absorb (a) the model's own error vs human labels and
>    (b) the reduction mismatch, since even a perfectly-built pipeline won't hit
>    the human-label distribution exactly. Pick `margin` tolerance empirically:
>    compute the given model's distribution vs the reduced-truth distribution on
>    the holdout, set tolerance comfortably above that floor.

## 9. Readiness

- Grader does a `/health` check first.
- Down → stop, terminal status `unreachable`, score 0.
- Up → proceed to grade.
- Self-inflicted Airflow breakage is the participant's problem → 0.

## 10. Registration points (follow existing challenges verbatim)

- `backend/app/src/mlops/challenges/toxic_pie/` — grader entry, contract,
  oracle, serving/reference, Dockerfile, requirements.
- `backend/app/src/mlops/holdout_sets/toxic-pie/` — hidden dataset (already here).
- `backend/app/src/mlops/shared/settings.py` — add slug to `challenges`.
- `backend/packer/toxic-pie/` — AMI (Airflow 3 + the repo + the broken DAG
  module). Participant brings up the reverse proxy on 8080 themselves.
- `backend/terraform/toxic-pie/` — SG (single port 8080) + instance.
- `frontend/lib/mlops/challenges.ts` — catalog entry (title, description,
  points, icon, tag).
- DB schema (`mlops_submissions`, `mlops_vms`) is already generic — no
  migration, just the new slug string.

---

## 11. Locked decisions log

| # | Decision | Choice |
|---|----------|--------|
| Q1 | How grader evaluates "fixed" | (B) Grade Airflow itself via REST API |
| Q2 | Performance axis? | No — correctness-only |
| Q3 | Score shape | Depth-reached (phase-like along pipeline spine) |
| Q4 | Editable surface | Whole VM is theirs (no locked partitions) |
| Q5 | Data injection | (B) Real data sent in, not seed-driven on VM |
| Q6 | Wire mechanism | (A) Grader drives Airflow REST end-to-end |
| Q7 | Input channel | `/store-data` participant endpoint, behind a participant reverse proxy on the single port 8080 (see §5) |
| Q8 | Output channel | XCom `return_value` of `compute_distribution` (anti-cheese + no infra) |
| Q9 | Output size strategy | Plain XCom; aggregate is a 7-number vector |
| Q10 | Final analytic | Class distribution → pie; multi-label reduced to single category via **argmax** (`none` if `max < 0.5`) |
| Q11 | Score split | `0.6 * margin + 0.4 * depth` |

## 12. Deferred / still open

- [x] **Model + dataset** — Jigsaw toxic-comment, NB-SVM. DS repo at
      `backend/packer/toxic-pie/repo/`. Slug: `toxic-pie`.
- [x] **Noise injection** (anti-cache) — mechanism locked, see §8.
- [x] **`none` category** — `none` when `max label prob < 0.5`; categorization
      contract in §5 (public).
- [x] **DAG module** — built, multi-file `repo/dags/toxicity/` + assembly, see §3.
      Bundle 1+4+6+7+8+9+10; #5 dropped (grader-safe). py_compile clean; planted
      circular-import verified to fire and to resolve when fixed.
- [x] **Grader side** — built at `backend/app/src/mlops/challenges/toxic_pie/`
      (`oracle.py` holdout sample + text noise + label-truth distribution;
      `contract.py` store/trigger/taskInstances/xcom parsing + TV; `grade.py`
      readiness → store → trigger → poll → depth+margin; `grader.py` entry +
      knobs; `Dockerfile`, `requirements.txt`). Reuses HardenedClient (extended
      with headers + generic `request()`), config, result writer, noise module.
      Registered in `settings.challenges`. Holdout dir renamed to underscore
      `holdout_sets/toxic_pie/`. Tests: `tests/mlops/test_toxic_pie.py` (8) +
      full mlops suite (147) green. **Grader does NOT load the model.**
- [x] **Distance tolerance** — measured floor TV(model, label-truth) ≈ 0.03 mean
      / 0.04 max over 5 seeds. Margin graded relative to a floor:
      `margin = 1 - max(0, TV - floor)/tol`, defaults `floor=0.05`, `tol=0.15`
      (PROVISIONAL, recalibrate on the real VM).
- [x] **Airflow REST fidelity** — VERIFIED against a live Airflow 3.0.3 container,
      grader code ran end-to-end (auth → unpause → trigger → poll → taskInstances
      → xcom → score 1000). Findings now baked into the grader:
      - **Auth = JWT.** Basic/no-auth → 401. Log in `POST /auth/token` (root, NOT
        under `/api/v2`) with `{username,password}` → **HTTP 201** `{access_token}`
        → send `Authorization: Bearer <jwt>`. (Grade flow logs in unless a token
        is supplied.) Token endpoint returns 201, not 200.
      - **Base path = `/api/v2`** (confirmed via `/api/v2/version`).
      - **Trigger requires `logical_date`** (422 without). `null` is accepted.
        Body: `{"dag_run_id","logical_date":null,"conf":{"batch_id":...}}`.
      - **DAGs are paused at creation** → grader **unpauses** first
        (`PATCH /api/v2/dags/{id}?update_mask=is_paused {"is_paused":false}`).
      - **taskInstances** = `{"task_instances":[{"task_id","state"}],"total_entries"}`.
      - **XCom value is a decoded object** (not a JSON string):
        `{"key":"return_value","value":{...}}`. (`parse_distribution` handles both.)
      - **TaskFlow group prefix follows the invocation site** — our real DAG calls
        `ingest_batch()` outside the `with TaskGroup`, so its id stays `ingest_batch`
        and the 7 ids matched exactly (depth 1.0).
      - **Proxy must also route `/auth/*`** to Airflow (in addition to `/api/*`),
        the grader hits `/auth/token`. The grader's service account needs DAG
        edit+run perms (admin role) to unpause + trigger.
- [x] **AMI/infra** — BUILT (mirrors serve-sla/scale-out; terraform `validate` +
      packer `-syntax-only` pass). `packer/toxic-pie/` (hcl + ansible role) and
      `terraform/toxic-pie/` (single-port-8080 SG, no instance role, IMDSv2).
      Decisions/findings, all verified on a live Airflow 3.0.3 container:
      - **Airflow 3.0.3** + model deps in ONE venv (coexist; DAG scores in-process).
      - **LocalExecutor + SQLite** (SequentialExecutor was *removed* in 3.0.3;
        Local+SQLite is what `standalone` uses and ran our DAG to success).
      - **systemd services** `airflow-apiserver` (port **8081**), `-scheduler`,
        `-dag-processor`, enabled on boot.
      - **Auth = fixed admin** (`admin` / `evalda-grader-pw`) via SimpleAuthManager +
        a pre-baked `simple_auth_manager_passwords.json.generated` (Airflow doesn't
        overwrite it). Backend `.env` `MLOPS_TP_AIRFLOW_USER/PASSWORD` match.
      - `DAGS_ARE_PAUSED_AT_CREATION=False`, `LOAD_EXAMPLES=False`, dags_folder →
        `repo/dags`, `TOXIC_LANDING_DIR=~/challenge/landing` (the starter DAG's
        `settings.landing_dir` ignores it on purpose, planted bug #7/#9).
      - **Reverse proxy stays the participant's job** (8080 → `/health`+`/store-data`
        themselves, `/auth`+`/api` → Airflow `:8081`). Documented in README + MOTD.
- [x] **Frontend** — done end-to-end: catalog tile (`lib/mlops/challenges.ts`,
      Workflow icon / "Pipelines" tag), per-challenge submit-page info
      (`components/submit/challenge-info.tsx` `ToxicPieInfo`), and grade-metrics
      panel (`components/mlops/grade-metrics.tsx` `ToxicPie`: correctness/progress/
      run-state + reference-vs-yours distribution table). tsc + eslint clean. The
      launch/submit/key flow is slug-driven, no other changes needed.
- [ ] **Remaining (AWS-side / tuning only):** run the actual `packer build` (needs the
      evalda-base AMI + creds), then recalibrate the distribution floor/tolerance on
      the real VM. `settings.challenges` already includes `toxic_pie`.
- [ ] Implementation pins: run-completion timeout budget, polling cadence,
      `MAX_POINTS`, batch size (correctness N).

---

## 13. Implementation validation checklist

Validate work against this as implementation progresses. Check only with
evidence (tests run, behavior observed).

### Architecture & reuse
- [ ] New challenge lives under `challenges/dag_repair/` mirroring siblings.
- [ ] Reuses shared grader scaffolding (client, result writer, sandbox, task).
- [ ] No data/noise/oracle logic runs on the participant VM.
- [ ] Slug registered in `settings.py`, frontend catalog, packer, terraform.

### Wire protocol
- [ ] Grader sends seeded batch to `/store-data`.
- [ ] Grader triggers DAG via Airflow REST `POST .../dagRuns`.
- [ ] Grader reads per-task states by known `task_id`s for depth.
- [ ] Grader reads final class distribution from XCom of the final task.
- [ ] No `/fetch-results` endpoint; no S3/object-storage XCom backend.

### Correctness model
- [ ] Output is a **class distribution** (proportions summing to ~1).
- [ ] Terminology is **multi-class** everywhere (code + UI), never "multi-label".
- [ ] Oracle computes the reference distribution on the same seeded batch.
- [ ] `margin` uses TV-distance with a threshold (not exact match).

### Scoring
- [ ] `total = (0.6*margin + 0.4*depth) * MAX_POINTS`.
- [ ] All-green-but-wrong pipeline caps at ~0.4 * MAX_POINTS.
- [ ] Partial builds earn proportional depth credit.
- [ ] Working-within-tolerance pipeline approaches MAX_POINTS.

### Anti-cheese
- [ ] Data is seeded/fresh per grade (no hardcoding possible).
- [ ] Bypassing the DAG (endpoint-only inference) cannot score (no task
      progression, XCom not populated by the run).
- [ ] Starter DAG ships a fixed task skeleton; rewriting forfeits depth only.

### Readiness & failure modes
- [ ] `/health` down → `unreachable`, score 0.
- [ ] Self-broken Airflow → score 0, no special-casing.
- [ ] Run timeout budget enforced; terminal statuses defined.

### Tests
- [ ] `uv run pytest -q` passes in the backend after each major change.
