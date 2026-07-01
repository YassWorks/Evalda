# Grading & Infra — Decisions Log

Companion to [INFRA.md](INFRA.md). Captures the design decisions from brainstorming.
Status tags: **Decided** / **Deferred** / **Open**.

---

## Grading model

- **Black-box, single endpoint.** The participant builds/fixes one service endpoint.
  The grader judges only what the endpoint *returns* and how fast — it never trusts,
  reads, or runs anything on the VM. **Decided.**
- **Why it wins:** with nothing on the VM trusted, agent/daemon tampering and VM
  access level (root or not) become irrelevant to fairness. There is nothing on the
  box for the grader to be fooled by. **Decided.**
- **Authoring constraint:** every challenge's success — including the "prod is broken"
  archetype — must manifest as *observable endpoint behavior* (5xx, wrong output,
  latency creep). Internal-only failures count only if they surface at the endpoint.

## Fairness / anti-cheat

- **Inputs should be fresh per grade — pick the mechanism that fits the challenge.**
  Freshness is what stops a static set from being gamed; how you get it is open:
  - **Generate from a known distribution** — the generator *is* the oracle; truth is
    exact and there's nothing to leak.
  - **One hidden holdout + per-grade perturbation** — keep a single real dataset
    server-side and apply schema-aware noise each grade so exact repeats are vanishingly
    unlikely. Effectively infinite draws from one set, with real-data realism.

  Both are fine. **Guidance, not a rule.**
- **What freshness actually buys depends on whether the model is public.** When the
  participant already has the model (e.g. serve-sla), recovering inputs gains them
  nothing — so freshness mainly defeats a *precomputed finite lookup table* (serving a
  dict of answers instead of running the model). When the model is hidden, freshness is
  load-bearing against log-and-hardcode.
- **Ground truth = run the reference model on the exact input sent.** The model is a
  deterministic function, so truth is `model(x)` for whatever `x` is graded, *including*
  a perturbed `x`. Perturbation can't break correctness — truth is recomputed on the
  perturbed input. Keep noise small only for in-distribution realism and dedup, not for
  correctness.
- **Properties that matter** (not "true randomness"): in-distribution,
  difficulty-balanced across draws, reproducible-from-seed (log seed + the holdout/seed
  for disputes), secret stays server-side.
- **Limited tries** per team per challenge (correct + incorrect counted). **Decided.**
- **Metrics are grader-measured, not VM-reported.** Latency/throughput are timed by
  the grader on its side of the call. The VM returns only the raw payload. **Decided.**

## Architecture (flow)

1. Participant clicks Submit (frontend → backend).
2. Grader requests a fresh dataset + answers from the challenge module.
3. Grader calls the VM's endpoint with the inputs.
4. Grader computes correctness (vs answers) **and** behavior (its own timing) → score.

## The challenge-module interface (the seam)

The grader is generic. Each challenge is a pluggable module:
`input source` (generated *or* perturbed-holdout) → `source-of-truth` → `comparator` →
`scoring` → `endpoint contract` → `readiness check`. **This interface is the first
artifact to pin down** — grader and all challenge authoring depend on it. **Open.**

## Security posture

- **Open internet on the VM is a feature, not a risk.** Participants install the tools
  they actually use. Keeping it. **Decided.**
- **Real threat ≠ "VM touches internet."** It's "VM reaches *our control plane, other
  teams, or our cloud credentials*." Fix surgically:
  - **IMDSv2 with hop-limit 1, or attach no instance role at all** (strongest — no
    credentials to steal). Note: removing root does **not** stop IMDS theft; any
    user-level process can curl the metadata endpoint.
  - **Network segmentation** so VMs can't route to the backend or each other.
- **Blocking LLM endpoints via firewall = theater.** Open-weights local models need no
  endpoint; tunnels/proxies defeat domain blocks; the participant's own laptop is
  unreachable by any firewall. Won't pursue as anti-cheat. **Deferred** (full AI stance
  revisited later).

## AI assistance

- **Assume frontier AI is always available** (their own Claude Code, local models).
  Challenges must be defensible *despite* it. The grading moat (hidden generated
  holdouts + grader-measured behavior) already survives AI help — AI can't hand over
  the answers or fake the timing. **Leaning decided; revisit later.**
- Provided in-VM helper agent (read-only, limited turns, ~10k context) is a UX
  convenience, not a guardrail. If built, route its LLM calls **through the backend as
  a metered proxy** so no API key lives on the VM. **Open.**

## Next, in dependency order

1. **Challenge-module interface** — the spine; pure design, no AWS spend. *(start here)*
2. **Control-plane data model** — `team ↔ challenge ↔ instance ↔ tf-state ↔ submission(tries, scores)`.
   INFRA.md covers plumbing but not this orchestrator; it is the actual backend product.
3. **Provisioning lifecycle + reaping** — when VMs spin up (registration / challenge-start /
   pre-warmed pool), TTL, reaper, peak concurrency = teams × challenges = cost ceiling.
   Readiness takes minutes → provisioning must be async, off the request path.

## Open questions

- Is the deliverable **always an HTTP endpoint**, or do protocols/shapes vary (gRPC,
  batch, model artifact)? Decides how general the challenge contract must be.
- Submission state machine under async grading (queued → grading → graded/failed;
  timeouts; one grade at a time per VM; try-count idempotency).
- Participant target level (bootcamp vs experienced MLOps) → challenge difficulty calibration.
