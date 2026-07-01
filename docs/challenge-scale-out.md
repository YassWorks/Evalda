# Challenge: Inference Engine — Optimize & Scale-Out

Full participant brief: [backend/packer/scale-out](../backend/packer/scale-out/README.md)

## Premise

The participant is handed a deliberately naive inference service and a model artifact.
The starter service works but is slow by design: it reloads the model from disk on every
request, does no batching, and serves single-threaded from a dev server. The task is to
turn it into a serving stack that survives heavy, escalating load.

The work is optimization and ops, not modeling. The model is given; the challenge is
making it serve correctly under pressure.

## What the participant receives

- The model artifact and the naive baseline service.
- The **endpoint contract**: request shape, response shape, and the preprocessing the
  model expects.
- A single fixed VM, identical for every team, with open internet — they install and run
  whatever serving stack they choose.

## The task

1. **Optimize the engine** — load the model once, add dynamic batching, serve
   asynchronously across a worker pool, drop the dev server.
2. **Containerize it.**
3. **Scale horizontally** — run multiple replicas behind a single ingress (an nginx load
   balancer, or single-node k3s/k8s for the ambitious). Everything sits behind one port.

The hardware envelope is fixed and the same for all teams, so the result measures
engineering — batching, concurrency, replication, resource use — not budget.

## How grading works

The grader treats the VM as a black box. It never reads, runs, or trusts anything on the
machine — it only calls the ingress and judges the responses and the timing.

Grading runs in **escalating phases**. Each phase applies a fixed offered load (a target
throughput) sustained for a fixed window, with a per-request timeout. Successive phases
raise the load. The phase ladder is identical and seeded for every team, so the phase a
team reaches is directly comparable.

A request counts as **lost** if it errors, times out, or returns a wrong answer.
Correctness is checked against a constructible oracle — the model is a deterministic
function, so the generator computes ground truth by applying it. A phase **passes** when
the fraction of correct, in-time responses stays above a threshold.

Load includes realistic repeat traffic, so a cache is a legitimate and rewarded
optimization — but every response, cached or not, must still be the correct one, so a
cache can never trade correctness for speed.

The escalation continues up to a generous ceiling, set high enough that the VM's capacity
— not the cap — is the binding limit.

## Scoring

```
score = (highest phase fully passed, tiebreak margin)
```

- **Highest phase passed** is the primary score — how far up the load ladder the stack
  held both gates (correctness and loss).
- **Tiebreak** is the margin at the first failed phase: how close to the loss threshold
  it got, or peak sustained throughput before collapse — so teams that cluster at the
  same phase still separate cleanly.

## Why it holds up

- **Correctness is non-negotiable.** Speed can't rescue wrong answers; every phase
  re-checks outputs against exact ground truth.
- **Fixed envelope, identical ladder.** Same hardware and the same escalation for
  everyone means the phase reached reflects engineering, not spend or luck.
- **Behavior is grader-measured.** Throughput, latency (via the timeout), and loss are
  all measured by the grader on its own side — the VM reports nothing that counts.
- **AI-resistant.** Frontier AI can suggest a stack, but the participant still has to make
  a real service hold up under real load — the moat survives assistance.
- **Tunable difficulty.** Adjust the starting load, the step size, and the ceiling to
  scale from "get past the naive baseline" to "saturate the box."

## Failure surfaces

Every failure shows up at the ingress: an unoptimized engine bleeds losses early, a
crash or restart shows as errors and timeouts, a memory blowup under load shows as
dropped requests, and wrong preprocessing shows as wrong answers. Nothing internal to the
VM matters unless it changes what the ingress returns or how fast.
