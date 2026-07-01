# Challenge: Model-Serving under SLA

Full participant brief: [backend/packer/serve-sla](../backend/packer/serve-sla/README.md)

## Premise

The participant is given a trained model artifact and a documented IO/preprocessing
contract. Their task is to stand up an HTTP inference endpoint on their VM that:

1. **Correctness** — reproduces the reference outputs for the model, exactly (within a
   numerical tolerance), across a freshly generated batch of inputs.
2. **Behavior** — meets a latency / throughput target under the grader's load.

This is a serving and ops task, not a modeling one. The model is given; the work is
making it serve correctly and fast.

## What the participant receives

- The model artifact (e.g. a serialized model).
- The **endpoint contract**: request shape, response shape, the preprocessing the model
  expects, and the SLA target.
- A VM with open internet — they install and run whatever serving stack they choose.

## How grading works

The grader treats the VM as a black box. It never reads, runs, or trusts anything on the
machine — it only calls the endpoint and judges the response and the timing.

1. The challenge generator draws a fresh batch of inputs **and the exact answers**. The
   model is a deterministic function, so the generator computes ground truth by applying
   that function — the generator *is* the oracle. No hidden static set, nothing to leak.
2. The grader sends the inputs to the participant's endpoint.
3. It compares the returned outputs against ground truth → **correctness**.
4. It measures latency / throughput itself, on its own side of the call → **behavior**.
   The VM reports no metrics; only the grader's measurements count.

Inputs are generated per grade and seeded, so any submission is reproducible from its
seed for dispute resolution.

## Scoring

```
score = correctness_factor × latency_factor
```

- `correctness_factor` — agreement between endpoint outputs and ground truth.
- `latency_factor` — how the measured latency / throughput compares to the SLA target,
  bounded so a fast-but-wrong endpoint can't win.

A wrong endpoint cannot be rescued by speed, and a correct-but-slow endpoint is penalized
but not zeroed.

## Why it holds up

- **Exact ground truth by construction.** Correctness is absolute, not relative to a
  fuzzy reference — the answer is whatever the given model deterministically produces.
- **Cheating doesn't pay.** Inputs are fresh each grade, so logging-and-hardcoding fails.
  Latency is measured by the grader, so it can't be faked from the VM.
- **AI-resistant.** Even with frontier AI on hand, the participant still has to make a
  real service return correct outputs fast — the grading moat survives assistance.
- **Tunable difficulty.** Loosen or tighten the SLA, and add concurrency, to scale from
  entry-level (serve it at all) to hard (tight tail latency under load).

## Failure surfaces

Every way to fail shows up at the endpoint: wrong preprocessing → wrong outputs, a down
or crashing service → 5xx / timeouts, an under-resourced stack → latency creep. Nothing
internal to the VM matters unless it changes what the endpoint returns or how fast.
