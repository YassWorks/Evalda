# Scale-Out — Design Decisions (internal spec)

Working spec for the second MLOps challenge. The public framing lives in
[scale-out.md](scale-out.md); this doc is the locked engineering design. The starter
framing is a reference only — we don't abide by it where it conflicts with the below.

## Goal

Force the participant to actually scale horizontally and manage shared state — not
fake it with a single container and an in-memory variable. Three capabilities under test:

1. **Model serving optimization** — a deliberately naive baseline, made fast (load once,
   batch, async worker pool, drop the dev server).
2. **Load balancing / horizontal scaling** — multiple replicas behind one ingress
   (nginx LB, or single-node k3s/k8s), everything behind one port on a single fixed VM.
3. **Shared state under concurrency** — a cross-request aggregate that only resolves
   correctly if state is shared across replicas (Redis or similar), proven by a read at
   an unpredictable point.

## What mirrors serve_sla, what forks

Mirror **all primitives and orchestration**: the hardened HTTP client, load harness,
noise/perturbation, result writer, sandbox launcher, Celery tasks, infra
(one VM per team, per-team Terraform state), settings/registry, frontend catalog + docs.

Fork **the grade flow only**. serve_sla's [base.py](../../backend/app/src/mlops/shared/grader/base.py)
assumes stateless, per-instance, order-independent correctness (`readiness → one
correctness call → load window → score`). Scale-out's grade is stateful and
phase-laddered, a structurally different shape. Scale-out gets its **own grade
orchestrator** reusing the primitives; we do **not** bend `base.py`.

## Endpoint contract

Mandatory endpoints: `GET /health`, `POST /predict`, `GET /query`, `POST /reset`.

`POST /reset` clears the shared ledger (all keys + the distinct-eid count) to empty and
returns `{"status": "ok"}`. The grader calls it **once at the start of every grade**,
before readiness. The VM is long-lived across submissions, so without this boundary a
fresh grade's eid clock (from 0) collides with the prior grade's accumulated ledger and
the barrier fails on every attempt after the first. A non-200 here aborts with
`reset_failed`.

`/predict` is the hot path. Every instance carries the model features **plus** three
grader-assigned fields:

- `eid` — **monotonic integer logical clock**, globally increasing across the whole
  grade. The conflict-resolution timestamp (see Shared state). Also the dedup key.
- `k`   — a key from a moderate keyspace (a few thousand distinct keys).
- `v`   — a **signed** integer value.

```
POST /predict
{ "instances": [ {"ID": 0, "eid": 1734, "k": 88, "v": -12, <features...>}, ... ] }
→ { "predictions": [ {"ID": 0, "prediction": 0.83}, ... ] }
```

`/query` is the occasional aggregate read (the shared-state barrier):

```
GET /query → { "buckets": { "<k>": <v>, ... }, "count": <distinct eids accepted> }
```

`ID` is per-batch (repeats across the pool); `eid` is globally unique. Don't conflate them.

## Shared state — Last-Writer-Wins per key

The `/query` aggregate is **LWW per key, resolved by `eid`**, cumulative over the whole
grade:

> For each key `k`, the value is the `v` of the event with the **largest `eid`** seen
> for that key. `eid` is a logical timestamp — resolve by it, never by arrival order or
> wall-clock.

This is the distributed problem under test: a replica receiving a lower `eid` after a
higher one already wrote must **not** clobber — it needs compare-and-set on the stored
`eid` (`write only if incoming eid > stored eid`), in shared state, across replicas.

### Why LWW (and why `eid` must be ordered)

- The aggregate must be a pure function of the *set* of accepted events — order-independent
  — because requests are concurrent and the grader neither controls nor observes the
  interleaving inside the VM.
- A **sum** is commutative → order-free → a UUID `eid` (dedup only) would suffice. We
  rejected sum for being too easy (a single `INCRBY`).
- **LWW is not commutative** → "last" needs a defined order. Arrival order is
  nondeterministic and invisible to the grader, so the order must be **encoded in the
  event** as an ordered `eid`. That's the only way truth is both buildable by them and
  computable by us. (A UUID gives dedup but not order, so it can't support LWW.)

## Grade flow — escalating phase ladder

A phase = `(concurrency, window_s, per_request_timeout)`, escalating on a seeded,
identical-for-all-teams ladder.

Within a phase:
1. Fire sustained concurrent `/predict` traffic for the window (features + `eid`/`k`/`v`).
2. Verify a fraction of model predictions against the oracle as it goes.
3. Record every acked `(eid, k, v)` (only `200`s count).
4. **At phase end: quiesce** (drain all in-flight responses), then `GET /query` once and
   check the **full LWW map exactly** against the grader's cumulative `acked` set.

Decisions locked:
- **State is cumulative across the whole grade** — `/query` never resets *within* a grade.
  A team that restarts between phases or whose store evicts earlier state fails later
  phases. The only reset boundary is `POST /reset`, which the grader fires **once at grade
  start** (between submissions, not between phases).
- **One barrier per phase**, at phase end. Escalation comes from concurrency, not read
  frequency.
- The `/query` read is judged on **correctness only — no latency budget**. Tight timeouts
  live on the `/predict` traffic (that's the load test).
- **Lost/timed-out rows are excluded** from the expected map — they're already penalized
  as load loss; don't double-count them in shared state.

Phase **passes** iff: prediction correctness ≥ gate **AND** `/query` map exact **AND**
loss rate (errors + timeouts + wrong) ≤ threshold.

### Grader bookkeeping (reference implementation)

The grader runs the same merge rule it expects the VM to run:

```
acked = {}                      # key -> (eid, v), cumulative across phases

# for every /predict returning 200, for each instance (eid, k, v):
for inst in request.instances:
    if inst.k not in acked or inst.eid > acked[inst.k].eid:
        acked[inst.k] = (inst.eid, inst.v)
# non-200 requests apply nothing

# at a phase barrier:
expected = { k: v for k, (eid, v) in acked.items() }
got = GET /query
lww_ok = (got["buckets"] == expected)
```

Grader and VM converge on `argmax(eid)` per key by construction, so their internal
interleavings need not match — only the final map does.

### Worked example

Phase 1 (signed `v`, one replay, one timeout; arrival order irrelevant):

| sent `eid` | `k` | `v` | HTTP |
|---|---|---|---|
| 1 | A | 100 | 200 |
| 2 | A | 200 | 200 |
| 3 | B | 5   | timeout (lost) |
| 4 | A | 150 | 200 |
| 5 | B | 7   | 200 |
| 4 | A | 150 | 200 (replay) |

Grader `expected = {A: 150, B: 7}` (A = max eid 4; B eid 3 excluded), count = 4.
Correct VM returns the same regardless of interleaving. Per-replica in-memory state
returns a partial/wrong map → Phase 1 fails, score 0.

Phase 2 (cumulative): new acked `eid=6 k=A v=999`, `eid=7 k=C v=-20`, stale replay
`eid=2 k=A v=200` (ignored, `2 > 6` false). `expected = {A: 999, B: 7, C: -20}`. The
carried-over `B: 7` fails any team that reset between phases.

## Scoring

```
score = highest phase fully passed   (tiebreak: loss margin / peak sustained rps at first failed phase)
```

## Infra

Same single fixed VM per team as serve_sla, same global `instance_type`. The phase
ladder is tuned so the target is achievable on that box — fairness via identical
envelope + identical ladder. No per-challenge instance sizing.

## New artifacts (all net-new vs serve_sla)

New storyline, objective, dataset, model, constraints, `README.md`, and `contracts/`.
The model is deterministic (oracle = apply the model). The starter service is a
deliberately naive baseline per the public framing.

Per-challenge files to add, mirroring `serve_sla/`:
`challenges/scale_out/{__init__,grader,oracle,contract,Dockerfile}.py`, a stateful
oracle (assigns monotonic `eid`, generates `(k, v)`, tracks the acked set for LWW truth),
`serving/`, a holdout set, `packer/scale-out/` (+ starter `repo/`), `terraform/scale-out/`,
register `scale_out` in [settings.py](../../backend/app/src/mlops/shared/settings.py)
`challenges`, add a catalog entry in [challenges.ts](../../frontend/lib/mlops/challenges.ts)
and a docs/contract page.

## Open / deferred

- **Model + dataset + storyline** — the one genuinely-blocking decision before building
  artifacts. Must be deterministic and cheap-ish to compute; naive serving must be slow.
- Scoring constants (phase ladder steps, gates, thresholds), packer/repo contents, and
  frontend copy — mechanical and tunable; settle during implementation.
