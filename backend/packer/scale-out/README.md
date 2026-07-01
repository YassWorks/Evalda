# Challenge: Inference Engine, Optimize & Scale-Out

> **Your role:** Platform / MLOps Engineer @ **PitWall Analytics**
> **Your job:** take a model the data-science team just shipped and stand it up as a
> live race-day service that stays *correct* and *fast* when traffic stops being polite,
> across many replicas, with shared state that has to agree.

---

## The story

PitWall sells one thing to race teams and broadcasters: a live read on **which cars are
about to pit**. During a session, telemetry streams off the timing feed lap by lap, for
every car on track, across practice, qualifying and the race, and the replays the
broadcast desk fires off on top. The data-science team finally landed a model that calls
the pit decision well. They tagged a release, dropped a repo in your lap, posted a single
🏁 in the channel, and went to get a coffee they'd earned.

That repo is in [`repo/`](repo/). It has the trained model, the code that built it, and
their notes. What it does **not** have is anything resembling a service. There's a
`predict_frame()` function and a pile of pickles. That's it.

The timing feed doesn't call Python functions. It opens **many connections at once**, it
fires lap events **in bursts**, and it expects an answer back before the car crosses the
next line. One box running the script single-threaded will drown in the first heavy lap.
Closing that gap, turning a batch script into a serving stack that survives race-day
load across **multiple replicas**, is on you.

This is not a modeling problem. The model is done, frozen, and not your concern to
improve. Your problem is **serving at scale**: stand the model up behind one ingress,
spread it across replicas, and make it hold its numbers, its latency, **and its shared
state** when the feed opens up.

---

## What you're handed

A fresh VM (specs identical for every team, open internet, install whatever stack you
like, nginx, k3s, raw replicas, your call) and the team's repo:

| Path | What it is |
|------|------------|
| [`repo/`](repo/) | The data-science handover, exactly as they left it |
| [`repo/predict.py`](repo/predict.py) | `predict_frame(df) -> np.ndarray`, **the reference scoring path**. The source of truth. |
| [`repo/models/`](repo/models/) | The trained bundle (5 XGBoost folds + the compound encoder) |
| [`repo/requirements.txt`](repo/requirements.txt) | The **exact** library versions the bundle was built with |
| [`repo/data/`](repo/data/) | `train.csv` + the data dictionary (for reference; the model is already trained) |
| [`repo/README.md`](repo/README.md), [`repo/DATA.md`](repo/DATA.md), [`repo/TODO.md`](repo/TODO.md) | The team's own docs and breadcrumbs |
| [`contracts/`](contracts/) | The API contract the grader will hold you to (see below) |

Start by reading [`repo/README.md`](repo/README.md) and running the predict self-check
(`python predict.py`). Once you can reproduce a score from the function, the engineering
job begins.

> **Reproduce, don't re-train.** The grader checks your answers against *this exact
> shipped model*. If you re-train, fine-tune, or "improve" it, your outputs will drift
> from the reference and you'll fail correctness. Serve the bundle as given. Because the
> artifacts are pickled, you must run them under the versions in
> [`repo/requirements.txt`](repo/requirements.txt) to get identical predictions.

### The repo is a starting point, not a finished service

What the team handed you is an honest, unpolished **baseline**, dead-ends and all. The
serving path is deliberately naive: `predict_frame` **reloads the entire model bundle
from disk on every call** and scores single-threaded. Fine for a one-off batch script,
fatal for a live feed.

**This code is yours to tear apart.** Load the models once at startup, batch, parallelise
across cores, run many replicas, swap in a faster runtime, whatever makes it hold up.
Nothing in `repo/` is sacred *except the answers*: your predictions must stay faithful to
`predict_frame`. Optimize the **how**, preserve the **what**. The correctness check
allows a small tolerance.

---

## What you build: four endpoints

Everything sits behind **one HTTP port** on your VM. The grader speaks only to these four
endpoints, it never reads, runs, or trusts anything else on the box.

### `GET /health`
Returns `200` with `{"status": "ok"}` once the service is up and ready to serve. The
grader polls this before it starts; if `/health` isn't green, grading doesn't begin.
See [`contracts/example_health.json`](contracts/example_health.json).

### `POST /predict`
Takes a batch of lap events, returns a pit probability for each, **and folds each
event's value into the shared ledger** (see below).

**Request**, `{"instances": [ {event}, ... ]}`. Each event carries the **feature columns
from `train.csv`** (minus the target `PitNextLap`) plus four fields the feed stamps on
every event:

| Field | Meaning |
|-------|---------|
| `ID` | A per-batch identifier. Used to match your response rows; **not a model feature**. |
| `eid` | A globally unique, **monotonically increasing integer**, the reconciliation sequence number for the ledger (see *The shared ledger*). |
| `k` | The ledger **key** this event reports against. |
| `v` | A **signed integer** value reported for that key. |

Full example: [`contracts/example_request.json`](contracts/example_request.json).

**Response**, `{"predictions": [ {"ID": <id>, "prediction": <float>}, ... ]}`. One object
per input event, **keyed by `ID`** so matching never depends on ordering. `prediction` is
`P(the car pits on the next lap)`, a float in `[0, 1]`. It is **per-row**: an event's
score never depends on the other events in the batch.
Full example: [`contracts/example_response.json`](contracts/example_response.json).

### `GET /query`
Returns the **current consolidated ledger**, the shared state, read at a point you can't
predict. See *The shared ledger* for exactly what it must contain.
Full example: [`contracts/example_query.json`](contracts/example_query.json).

### `POST /reset`
Clears your shared ledger, **every key and the distinct-`eid` count**, back to empty and
returns `200` with `{"status": "ok"}`. The grader calls this **once at the start of every
grading run**, before it polls `/health` or sends any load, so each grade begins from a
clean slate. Your VM is long-lived and gets graded many times; if `/reset` is missing or
doesn't truly clear your shared store, state from a previous run leaks into the next and
the ledger barrier fails on every attempt after the first.
See [`contracts/example_reset.json`](contracts/example_reset.json).

---

## The shared ledger

This is what makes a single in-memory counter fatal.

Every `/predict` event reports a signed value `v` against a key `k`, stamped with a
sequence number `eid`. As corrections flow off the feed, the same key gets reported more
than once, and **the authoritative value for a key is always the one from the highest
`eid` seen for it.** Last writer wins, where "last" is defined by `eid`, not by when the
request happened to land.

`GET /query` returns that consolidated ledger:

```json
{ "buckets": { "<k>": <value for k>, ... }, "count": <distinct eids accepted> }
```

- `buckets[k]` = the `v` of the event with the **largest `eid`** your service has accepted
  for key `k`.
- `count` = the number of **distinct `eid`s** you've accepted overall.

### The rules

- **Resolve by `eid`, never by arrival order.** Events fan out across your replicas and
  arrive interleaved. A replica that receives `eid=900` for a key *after* another replica
  already wrote `eid=1200` for it must **not** overwrite, the higher sequence stands.
  This is a compare-and-set on the stored sequence, in shared state, not a blind write.
- **Dedup by `eid`.** The same `eid` may arrive more than once. Accepting it twice must
  not change anything.
- **It's cumulative within a grade.** The ledger spans the **whole grading run**, across
  every phase, and never resets *mid-run*. State that lives in one replica's memory, or
  that you reset between bursts, will be wrong the moment a read lands on a replica that
  never saw the writes. (The grader clears it **once at the very start** of each run via
  `POST /reset`, then leaves it untouched until the run ends, see `/reset` above.)
- **Only what you acknowledged counts.** An event contributes to the ledger only if you
  returned `200` for its request. Events you dropped or timed out are not expected in the
  ledger (you already lose them as load loss, see grading).

If your replicas don't share state, `/query` from one of them returns a partial,
disagreeing ledger, and the read fails. A shared store (Redis or similar) with
compare-and-set on `eid` is the intended shape.

---

## How you're graded

The grader treats your VM as a **black box**. It calls `/predict` and `/query` and judges
three things: **were the predictions right**, **does the shared ledger agree exactly**,
and **did the service stay up and fast under load**.

Grading runs in **escalating phases**. Each phase pours a fixed, sustained burst of
concurrent `/predict` traffic at your ingress for a fixed window, under a tight
per-request timeout, and each successive phase raises the load. The phase ladder is
identical and seeded for every team, so the phase a team reaches is directly comparable.

A request counts as **lost** if it errors, times out, or returns a wrong prediction.
Correctness is checked against the reference `predict_frame` within a small tolerance, a
deterministic function, so the grader computes ground truth by applying it.

At the **end of each phase** the grader drains the in-flight requests, then calls
`GET /query` **once** and checks the **entire ledger exactly** against the values it sent
and got `200` for, cumulative over everything so far. The ledger read is judged on
**correctness alone**, there's no latency budget on it; the timeouts live on the
`/predict` load.

A phase **passes** only when **all three** hold at once:

1. predictions stay correct under the load,
2. the `/query` ledger matches exactly, and
3. the loss rate stays under the bar.

### Scoring

```
score  =  highest phase fully passed   (tiebreak: how close you got at the phase you failed)
```

The phase you reach is the score, how far up the load ladder your stack held all three
gates. The tiebreak separates teams that stall at the same phase by how close they were
to clearing it. The ladder climbs to a generous ceiling, set high enough that **your VM's
capacity, not the cap, is the binding limit.**

---

## The grading flow, step by step

**1. Reset.** The grader calls `POST /reset` once to wipe any ledger state left over from a
previous grade, so this run starts from an empty, agreed-upon slate. If this doesn't return
`200`, grading aborts, your `/reset` is part of the contract.

**2. Readiness.** The grader polls `GET /health` until it returns `{"status": "ok"}` (or
times out and aborts). Nothing starts until you're green, don't answer `ok` before the
model is loaded and the shared store is reachable.

**3. Escalating load.** For each phase, the grader opens many clients at once and fires
`POST /predict` bursts for a fixed window, each request a batch of lap events carrying
features + `eid`/`k`/`v`. It measures, on its own side of the wire, your throughput, your
tail latency (via the timeout), and your error rate. A random fraction of responses is
re-checked against the reference, so you **can't drop accuracy once load arrives**.

**4. Ledger barrier.** At the end of the phase the grader quiesces (lets every in-flight
response drain), then calls `GET /query` once and checks the full ledger exactly. A
single wrong or missing key fails the phase.

**5. Escalate or stop.** Clear all three gates and the grader steps up to the next, heavier
phase. Fail any one and grading stops; your score is the last phase you fully passed.

---

## Rules

- **The VM is yours.** Open internet, install any serving stack and any orchestrator
  (nginx + replicas, single-node k3s/k8s, your call). The hardware envelope is identical
  for every team, so the result measures engineering, not budget.
- **Serve the given model.** Reproduce the shipped bundle's outputs; don't retrain.
- **One port, four endpoints.** `/health`, `/predict`, `/query`, `/reset`, as specified
  above. Serve on the port the grader is told to reach, that's the only port it touches.
- **Limited submissions.** Each grade costs you one of a fixed number of tries (per team).
  Don't burn them on what a local `curl` would have caught.

---

## Definition of done

A service on your VM where:

1. `GET /health` returns `{"status": "ok"}` when ready, and `POST /reset` clears your
   shared ledger to empty on demand, and
2. `POST /predict` reproduces the reference model's pit probabilities for any valid batch,
   and folds each event into the shared ledger, and
3. `GET /query` returns the exact last-writer-wins ledger, consistent across every
   replica, and
4. it holds correctness, the ledger, and its latency while the grader escalates concurrent
   traffic onto it.

Get all four and you've done what every real ML platform team eventually has to: taken
something that "works on my machine" and made it survive a race weekend. Good luck. 🏁
