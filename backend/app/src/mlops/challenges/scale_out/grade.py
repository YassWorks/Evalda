"""scale-out grade flow: readiness -> prediction gate -> escalating burst phases.

Forked from serve_sla's generic base grade on purpose: this challenge is *stateful*
(a last-writer-wins ledger checked at a barrier) and *phased* (escalating burst
concurrency), which the single-window base flow doesn't model. It reuses the hardened
client, the oracle pattern, the noise utilities and the result writer.

The load model is synchronized **bursts**: each wave fires `concurrency` requests at
once under a tight per-request deadline. The deadline is a *stopwatch, not a cancel* —
the harness still waits for every request to return (bounded by the client's hard
cap), so a slow-but-eventually-200 request is counted as load loss yet its ledger
effect is known. That keeps the ledger truth unambiguous: a key is in the expected
ledger iff some event for it returned 200, whenever it returned.
"""

import asyncio
from dataclasses import dataclass
from typing import Callable

import numpy as np

from ...shared.grader import config
from ...shared.grader.client import HardenedClient


@dataclass
class GradeConfig:
    target_url: str
    seed: int
    oracle: object
    contract: object
    tolerance: float
    # prediction correctness gate (pre-phase, mirrors serve_sla)
    correctness_n: int
    correctness_gate: float
    # ledger value space
    keyspace: int
    value_low: int
    value_high: int
    replay_fraction: float
    # load pool + per-request batch
    pool_n: int
    batch_size: int
    verify_fraction: float
    # escalating phase ladder
    n_phases: int
    base_concurrency: int
    concurrency_growth: float
    bursts_per_phase: int
    deadline_s: float
    max_loss: float
    # scoring: (highest_phase_passed, n_phases, margin_into_failed_phase) -> points
    score_fn: Callable


# --------------------------------------------------------------------------- state


class _Grade:
    """Mutable grader-side session state: the eid clock, the expected LWW ledger, the
    distinct acked-eid set, and the issued-event log used to manufacture replays."""

    def __init__(self, cfg: GradeConfig):
        self.cfg = cfg
        self._eid = 0
        self.ledger: dict[int, tuple[int, int]] = {}   # k -> (eid, v)
        self.acked_eids: set[int] = set()
        self.issued: list[tuple[int, int, int]] = []   # (eid, k, v)

    def _next_eid(self) -> int:
        self._eid += 1
        return self._eid

    def _stamp(self, rng) -> tuple[int, int, int]:
        """A fresh (eid, k, v), or — with replay_fraction — a previously issued one
        (re-sent verbatim to exercise dedup / stale-write rejection)."""
        if self.issued and rng.random() < self.cfg.replay_fraction:
            return self.issued[int(rng.integers(0, len(self.issued)))]
        eid = self._next_eid()
        k = int(rng.integers(0, self.cfg.keyspace))
        v = int(rng.integers(self.cfg.value_low, self.cfg.value_high + 1))
        self.issued.append((eid, k, v))
        return eid, k, v

    def build(self, rng, pool, truth, n):
        """One request of `n` events: features drawn from the pool, stamped with
        ledger fields. Per-request unique ID for response matching."""
        insts, truth_map, events = [], {}, []
        for j in range(n):
            eid, k, v = self._stamp(rng)
            ridx = int(rng.integers(0, len(pool)))
            inst = dict(pool[ridx])
            inst["ID"] = j
            inst["eid"], inst["k"], inst["v"] = eid, k, v
            insts.append(inst)
            truth_map[j] = truth[ridx]
            events.append((eid, k, v))
        return insts, truth_map, events

    def ack(self, events):
        """Fold acknowledged (200) events into the expected ledger. Order-independent:
        max eid wins per key, so applying acks in any order is correct."""
        for eid, k, v in events:
            self.acked_eids.add(eid)
            cur = self.ledger.get(k)
            if cur is None or eid > cur[0]:
                self.ledger[k] = (eid, v)

    def expected(self) -> dict:
        return {str(k): v for k, (eid, v) in self.ledger.items()}


# --------------------------------------------------------------------------- helpers


async def _wait_ready(client) -> bool:
    loop = asyncio.get_event_loop()
    deadline = loop.time() + config.READINESS_TIMEOUT
    while loop.time() < deadline:
        if await client.health():
            return True
        await asyncio.sleep(config.READINESS_POLL)
    return False


def _phase_concurrency(cfg: GradeConfig, p: int) -> int:
    return max(1, round(cfg.base_concurrency * (cfg.concurrency_growth ** (p - 1))))


def _verify_request(cfg, reply, truth_map):
    """Parse + check one 200 reply. Returns (acked, n_checked, n_correct). acked is
    False if the body is malformed (a 200 with garbage is not a valid ack)."""
    try:
        preds = cfg.contract.parse_predictions(reply.json, list(truth_map.keys()))
    except Exception:
        return False, 0, 0
    checked = correct = 0
    for ID, t in truth_map.items():
        checked += 1
        if abs(preds[ID] - t) <= cfg.tolerance:
            correct += 1
    return True, checked, correct


async def _run_phase(client, cfg, grade, pool, truth, concurrency, rng):
    """Fire `bursts_per_phase` waves of `concurrency` simultaneous requests. Returns a
    stats dict and applies acks to the ledger. A request is 'lost' if it errored,
    came back slower than the deadline, or returned a wrong prediction (on a checked
    row)."""
    sent = lost = checked = correct = 0
    latencies: list[float] = []

    for _ in range(cfg.bursts_per_phase):
        # build sequentially (the eid clock is shared mutable state), then fire at once
        built = [grade.build(rng, pool, truth, cfg.batch_size) for _ in range(concurrency)]
        verify = [rng.random() < cfg.verify_fraction for _ in built]
        replies = await asyncio.gather(
            *(client.predict(cfg.contract.build_payload(insts)) for insts, _, _ in built)
        )

        acked_events = []
        for (insts, truth_map, events), reply, do_verify in zip(built, replies, verify):
            sent += 1
            got200 = bool(reply.ok and reply.status == 200)
            wrong = False
            if got200:
                acked, c, ok = _verify_request(cfg, reply, truth_map) if do_verify else (True, 0, 0)
                if not acked:
                    got200 = False
                else:
                    acked_events.extend(events)
                    latencies.append(reply.elapsed)
                    checked += c
                    correct += ok
                    wrong = do_verify and ok < c
            if (not got200) or wrong or (got200 and reply.elapsed > cfg.deadline_s):
                lost += 1
        grade.ack(acked_events)   # order-independent; applied after the wave

    lat = np.array(latencies) if latencies else np.array([0.0])
    return {
        "concurrency": concurrency,
        "requests": sent,
        "lost": lost,
        "loss": round(lost / sent, 6) if sent else 1.0,
        "checked": checked,
        "correctness_under_load": round(correct / checked, 6) if checked else None,
        "p50_ms": round(float(np.percentile(lat, 50)) * 1000, 3),
        "p99_ms": round(float(np.percentile(lat, 99)) * 1000, 3),
    }


def _ledger_ok(cfg, grade, qreply) -> bool:
    if not (qreply.ok and qreply.status == 200):
        return False
    try:
        buckets, count = cfg.contract.parse_query(qreply.json)
    except Exception:
        return False
    return buckets == grade.expected() and count == len(grade.acked_eids)


# --------------------------------------------------------------------------- entry


async def run_grade(cfg: GradeConfig) -> dict:
    base = {"seed": cfg.seed, "score": 0.0, "phases_total": cfg.n_phases}
    rng = np.random.default_rng(cfg.seed)
    grade = _Grade(cfg)

    async with HardenedClient(cfg.target_url) as client:
        if not await _wait_ready(client):
            return {**base, "status": "unreachable"}

        # --- per-grade reset boundary ---
        # The VM is long-lived across submissions; the ledger is cumulative WITHIN a grade
        # but must start empty for each one. Without this, a fresh grade's eid clock (from
        # 0) collides with the prior grade's accumulated state and the barrier fails. A
        # server that hasn't implemented /reset can't be graded deterministically — fail
        # loud rather than silently mark every repeat attempt wrong.
        rreply = await client.reset()
        if not (rreply.ok and rreply.status == 200):
            return {**base, "status": "reset_failed",
                    "http_status": rreply.status, "error": rreply.error}

        # --- prediction correctness gate (single batch; also seeds the ledger) ---
        g_inst, g_truth = cfg.oracle.generate(cfg.seed, cfg.correctness_n)
        g_insts, g_map, g_events = grade.build(
            rng, g_inst, g_truth, cfg.correctness_n
        )
        reply = await client.predict(cfg.contract.build_payload(g_insts))
        if not (reply.ok and reply.status == 200):
            return {**base, "status": "predict_failed",
                    "error": reply.error, "http_status": reply.status}
        try:
            preds = cfg.contract.parse_predictions(reply.json, list(g_map.keys()))
        except Exception as exc:
            return {**base, "status": "bad_response", "detail": str(exc)[:200]}

        hits = sum(1 for i, t in g_map.items() if abs(preds[i] - t) <= cfg.tolerance)
        correctness = hits / len(g_map) if g_map else 0.0
        if correctness < cfg.correctness_gate:
            return {**base, "status": "failed_correctness",
                    "correctness": round(correctness, 6)}
        grade.ack(g_events)

        # --- escalating burst phases over a disjoint load pool ---
        pool, pool_truth = cfg.oracle.generate(cfg.seed + 1, cfg.pool_n)
        highest_passed = 0
        margin = 0.0
        phase_results = []
        for p in range(1, cfg.n_phases + 1):
            concurrency = _phase_concurrency(cfg, p)
            stats = await _run_phase(
                client, cfg, grade, pool, pool_truth, concurrency, rng
            )
            qreply = await client.query()                       # barrier (quiesced)
            ledger_ok = _ledger_ok(cfg, grade, qreply)
            cul = stats["correctness_under_load"]
            correctness_ok = cul is None or cul >= cfg.correctness_gate
            loss_ok = stats["loss"] <= cfg.max_loss
            passed = ledger_ok and correctness_ok and loss_ok

            stats.update(phase=p, ledger_ok=ledger_ok, passed=passed)
            phase_results.append(stats)

            if passed:
                highest_passed = p
                continue
            # tiebreak margin: how far into this (failed) phase's loss budget they got,
            # but only when the failure was load (ledger + predictions held).
            if ledger_ok and correctness_ok and cfg.max_loss > 0:
                margin = max(0.0, min(1.0, 1.0 - stats["loss"] / cfg.max_loss))
            break

        score = cfg.score_fn(highest_passed, cfg.n_phases, margin)
        return {
            **base,
            "status": "graded",
            "score": score,
            "correctness": round(correctness, 6),
            "highest_phase": highest_passed,
            "tiebreak_margin": round(margin, 6),
            "phases": phase_results,
        }
