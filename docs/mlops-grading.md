# MLOps Grading

This document explains the second half of the platform: the MLOps track, where teams don't upload files — they get handed a live VM and are graded on what they build on it. It is the companion to [architecture.md](./architecture.md), which covers the data science track's container pipeline.

---

## The core idea

The data science track judges an *artifact* (a zip of code and a model). The MLOps track judges a *running system*. Each team receives a dedicated cloud VM pre-loaded with a broken or naive starting point — an unserved model, a dead Airflow pipeline, a single-threaded inference script — and their job is to turn it into a service that survives the grader.

The grader treats the VM as a **black box**. It never reads, runs, or trusts anything on the machine. It only calls the team's HTTP endpoints and judges two things it can measure on its own side of the wire: **are the answers correct**, and **does the service hold up under load**. The VM reports no metrics; nothing self-reported counts.

This is the same trust-boundary philosophy as the data science track (see [architecture.md — The Trust Boundary](./architecture.md#the-trust-boundary)), applied at a different scale: instead of "the verdict mechanism never runs inside the container," it's "the verdict mechanism never runs inside the team's machine."

---

## VM lifecycle

```
launch request → atomic slot claim → Terraform apply → boto3 readiness watch
              → running (TTL clock starts) → graded 1..N times → TTL reaper → Terraform destroy
```

1. **Launch.** A team requests a VM for the currently open challenge. The service enforces the rules via an atomic claim RPC in Postgres: one VM per team per challenge, no regeneration once played, one challenge at a time, and a per-account vCPU cap. Because the claim is a single atomic database operation, two teammates clicking launch at the same instant cannot double-provision — this was verified with a dedicated concurrency test before the event.

2. **Provision.** A Celery task runs `terraform apply` against a per-VM state directory. Terraform stamps the instance out of a pre-baked AMI (see [infrastructure.md](./infrastructure.md) for the Packer/Ansible build pipeline). boto3 then watches the instance until it's reachable, and the VM row flips to `running` with its endpoint URL and a per-team SSH key.

3. **Grade.** Each grade request enqueues a task on the dedicated MLOps Celery worker. The worker launches a **grader sandbox** — a hardened Docker container (all capabilities dropped, `no-new-privileges`, read-only rootfs, pid/memory/CPU caps, dedicated network) whose *only* job is to reach the team's VM and drop a result file into a shared volume. The sandbox has no Redis, database, or backend access. The trusted worker task is the only thing that reads the result file and writes the verdict — exactly mirroring the data science track's scorer separation.

4. **Reap.** VMs carry a TTL. A background reaper terminates expired instances via `terraform destroy`, so a forgotten VM can't idle a cloud bill upward or hold vCPU quota hostage.

Progress at every step — provisioning, grading phases, verdicts — streams to the participant in real time over the same Redis Streams + WebSocket machinery the data science track uses.

---

## Determinism and dispute resolution

Every grade run is **seeded**. The load generator draws its inputs from the seed, and because each challenge's model is a deterministic function, the grader computes exact ground truth by applying the reference implementation itself — the generator *is* the oracle. There is no static answer set to leak, and any disputed grade can be replayed bit-for-bit from the seed stored on the submission row.

Grader behavior is tuned entirely through environment variables (correctness gates, tolerances, load concurrency, SLA targets, phase ladders) forwarded from the worker into the sandbox — so difficulty can be recalibrated between events without rebuilding the grader image.

---

## Multi-account load balancing

VM capacity is spread across **multiple AWS accounts**, each with its own vCPU quota, VPC, and subnet configuration. The provisioning layer picks the account with free capacity at claim time, and every downstream operation (Terraform workspace, boto3 session, security-group rules, the teardown scripts) is account-aware. At AINS 4.0 this ran 15 VMs across two accounts with zero provisioning failures.

---

## The challenges

Three challenges shipped with this platform, each with a design doc and a full participant brief:

| Challenge | One-liner | Design doc | Participant brief |
|-----------|-----------|------------|-------------------|
| **Serve-SLA** | Serve a frozen model behind an HTTP endpoint, correct and fast under a latency SLA | [challenge-serve-sla.md](./challenge-serve-sla.md) | [backend/packer/serve-sla](../backend/packer/serve-sla/README.md) |
| **Scale-Out** | Turn a naive inference script into a replicated serving stack with consistent shared state, graded on an escalating load ladder | [challenge-scale-out.md](./challenge-scale-out.md) | [backend/packer/scale-out](../backend/packer/scale-out/README.md) |
| **Toxic-Pie** | Repair and complete a broken Airflow pipeline around a frozen toxicity model, behind one service door | [challenge-toxic-pie.md](./challenge-toxic-pie.md) | [backend/packer/toxic-pie](../backend/packer/toxic-pie/README.md) |

Challenges open **sequentially** — a schedule table gates which challenge is launchable, with a grace gap between windows so the previous challenge's VMs are torn down (and their vCPU quota freed) before the next provisioning burst.

Each challenge is a self-contained folder: a Packer template + Ansible roles that bake its AMI, the participant repo that gets placed on the VM, the API contracts, and a grader package (contract, oracle, load logic) that runs in the sandbox. Adding a fourth challenge means adding a folder, not touching the platform.

> **Note on artifacts:** the trained model binaries and datasets (`.pkl`, `train.csv`, holdout CSVs) are not tracked in this repository. Each challenge repo ships a `train.py` that regenerates them deterministically.
