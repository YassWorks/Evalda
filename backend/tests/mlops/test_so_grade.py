"""scale-out grade flow + the LWW ledger logic (the shared-state core).

No ML deps: a FakeOracle gives constant truth, a FakeClient stands in for the
participant VM and maintains its own server-side ledger so we can drive correct and
incorrect shared-state behaviour deterministically.
"""
import asyncio

import numpy as np

from app.src.mlops.challenges.scale_out import contract, grade
from app.src.mlops.shared.grader.client import Reply


# --------------------------------------------------------------------------- ledger unit


def _grade(**kw):
    defaults = dict(
        target_url="http://fake", seed=1, oracle=None, contract=contract, tolerance=1e-6,
        correctness_n=4, correctness_gate=0.99, keyspace=8, value_low=-5, value_high=5,
        replay_fraction=0.0, pool_n=8, batch_size=2, verify_fraction=1.0,
        n_phases=2, base_concurrency=2, concurrency_growth=2.0, bursts_per_phase=2,
        deadline_s=1.0, max_loss=0.1, score_fn=lambda h, n, m: h + m,
    )
    defaults.update(kw)
    return grade._Grade(grade.GradeConfig(**defaults))


def test_ledger_lww_highest_eid_wins_regardless_of_order():
    g = _grade()
    g.ack([(5, 1, 100)])
    g.ack([(2, 1, 999)])           # lower eid arrives later -> must NOT overwrite
    assert g.expected() == {"1": 100}
    g.ack([(9, 1, 7)])             # higher eid wins
    assert g.expected() == {"1": 7}


def test_ledger_dedup_same_eid_is_idempotent():
    g = _grade()
    g.ack([(5, 1, 100), (5, 1, 100), (5, 1, 100)])
    assert g.expected() == {"1": 100}
    assert len(g.acked_eids) == 1          # distinct eid count


def test_ledger_multiple_keys_and_count():
    g = _grade()
    g.ack([(1, 1, 10), (2, 2, 20), (3, 1, 30)])   # key 1: max eid 3 -> 30
    assert g.expected() == {"1": 30, "2": 20}
    assert len(g.acked_eids) == 3


def test_ledger_signed_values():
    g = _grade()
    g.ack([(1, 4, -41), (2, 5, 12)])
    assert g.expected() == {"4": -41, "5": 12}


# --------------------------------------------------------------------------- flow


class FakeOracle:
    def generate(self, seed, n):
        return [{"ID": i} for i in range(n)], {i: 0.0 for i in range(n)}


class FakeClient:
    """Stands in for a participant VM. `mode` selects correct vs broken behaviour."""

    def __init__(self, base_url, *, mode="ok", elapsed=0.001, healthy=True):
        self.mode = mode
        self.elapsed = elapsed
        self.healthy = healthy
        self.ledger = {}     # k -> (eid, v)
        self.eids = set()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def health(self):
        return self.healthy

    async def reset(self):
        if self.mode == "no_reset":          # server that never implemented /reset
            return Reply(True, 404, 0.001, None, None)
        self.ledger.clear()
        self.eids.clear()
        return Reply(True, 200, 0.001, {"status": "ok"}, None)

    async def predict(self, payload):
        if self.mode == "predict_http_fail":
            return Reply(False, None, self.elapsed, None, "timeout")
        for it in payload["instances"]:
            eid, k, v = it["eid"], it["k"], it["v"]
            self.eids.add(eid)
            if self.mode == "sum":                       # wrong aggregate (not LWW)
                cur = self.ledger.get(k, (eid, 0))
                self.ledger[k] = (eid, cur[1] + v)
            else:
                cur = self.ledger.get(k)
                if cur is None or eid > cur[0]:
                    self.ledger[k] = (eid, v)
        off = 1.0 if self.mode == "predict_wrong" else 0.0
        preds = [{"ID": it["ID"], "prediction": 0.0 + off} for it in payload["instances"]]
        return Reply(True, 200, self.elapsed, {"predictions": preds}, None)

    async def query(self):
        if self.mode == "drop_ledger":
            return Reply(True, 200, 0.001, {"buckets": {}, "count": 0}, None)
        buckets = {str(k): val for k, (eid, val) in self.ledger.items()}
        return Reply(True, 200, 0.001, {"buckets": buckets, "count": len(self.eids)}, None)


def _cfg(**kw):
    defaults = dict(
        target_url="http://fake", seed=1, oracle=FakeOracle(), contract=contract,
        tolerance=1e-6, correctness_n=4, correctness_gate=0.99, keyspace=8,
        value_low=-5, value_high=5, replay_fraction=0.0, pool_n=8, batch_size=2,
        verify_fraction=1.0, n_phases=2, base_concurrency=2, concurrency_growth=2.0,
        bursts_per_phase=2, deadline_s=1.0, max_loss=0.1, score_fn=lambda h, n, m: h + m,
    )
    defaults.update(kw)
    return grade.GradeConfig(**defaults)


def _patch(monkeypatch, **client_kw):
    monkeypatch.setattr(grade, "HardenedClient", lambda url: FakeClient(url, **client_kw))


def _run(cfg):
    return asyncio.run(grade.run_grade(cfg))


def test_correct_server_passes_all_phases(monkeypatch):
    _patch(monkeypatch, mode="ok")
    res = _run(_cfg())
    assert res["status"] == "graded"
    assert res["highest_phase"] == 2
    assert all(p["ledger_ok"] and p["passed"] for p in res["phases"])


def test_wrong_aggregate_fails_ledger(monkeypatch):
    # a server that sums instead of last-writer-wins fails the ledger barrier
    _patch(monkeypatch, mode="sum")
    res = _run(_cfg(keyspace=2))        # force key collisions so sum != LWW
    assert res["status"] == "graded"
    assert res["highest_phase"] == 0
    assert res["phases"][0]["ledger_ok"] is False


def test_dropped_ledger_fails_barrier(monkeypatch):
    _patch(monkeypatch, mode="drop_ledger")
    res = _run(_cfg())
    assert res["highest_phase"] == 0
    assert res["phases"][0]["ledger_ok"] is False


def test_slow_server_loses_on_load_but_ledger_is_acked(monkeypatch):
    # Fork-1 semantics: a slow-but-200 response still acks the ledger (so the barrier
    # passes), yet every request is over the deadline -> phase fails on loss.
    _patch(monkeypatch, mode="ok", elapsed=10.0)
    res = _run(_cfg(deadline_s=0.05))
    assert res["highest_phase"] == 0
    p0 = res["phases"][0]
    assert p0["ledger_ok"] is True and p0["passed"] is False and p0["loss"] == 1.0


def test_wrong_predictions_fail_correctness_gate(monkeypatch):
    _patch(monkeypatch, mode="predict_wrong")
    res = _run(_cfg())
    assert res["status"] == "failed_correctness" and res["score"] == 0.0


def test_predict_http_failure(monkeypatch):
    _patch(monkeypatch, mode="predict_http_fail")
    res = _run(_cfg())
    assert res["status"] == "predict_failed" and res["score"] == 0.0


def test_unreachable(monkeypatch):
    monkeypatch.setattr(grade.config, "READINESS_TIMEOUT", 0.2)
    monkeypatch.setattr(grade.config, "READINESS_POLL", 0.05)
    _patch(monkeypatch, healthy=False)
    res = _run(_cfg())
    assert res["status"] == "unreachable" and res["score"] == 0.0


def test_cumulative_ledger_with_replays(monkeypatch):
    # replays exercise dedup; cumulative state spans both phases. A correct server
    # tracks both, so it still clears every phase.
    _patch(monkeypatch, mode="ok")
    res = _run(_cfg(replay_fraction=0.4, n_phases=2))
    assert res["status"] == "graded" and res["highest_phase"] == 2


# --------------------------------------------------------------- per-grade reset boundary


class PersistentClient(FakeClient):
    """A server whose ledger survives across grades (the real deployment: one long-lived
    VM, many submissions). State is shared per base_url; only /reset clears it."""

    _stores: dict = {}

    def __init__(self, base_url, **kw):
        super().__init__(base_url, **kw)
        store = PersistentClient._stores.setdefault(base_url, {"ledger": {}, "eids": set()})
        self.ledger = store["ledger"]
        self.eids = store["eids"]


def test_repeat_grade_on_persistent_server_isolated_by_reset(monkeypatch):
    # Two grades against the SAME long-lived server. Without a per-grade reset, grade #2's
    # fresh eid clock collides with grade #1's accumulated ledger and the barrier fails.
    PersistentClient._stores.clear()
    monkeypatch.setattr(grade, "HardenedClient", lambda url: PersistentClient(url, mode="ok"))
    r1 = _run(_cfg())
    assert r1["highest_phase"] == 2
    r2 = _run(_cfg())
    assert r2["highest_phase"] == 2, r2["phases"]


def test_missing_reset_endpoint_fails_fast(monkeypatch):
    # A server that doesn't implement /reset can't be graded deterministically — say so
    # instead of letting it silently fail the ledger on the 2nd+ attempt.
    _patch(monkeypatch, mode="no_reset")
    res = _run(_cfg())
    assert res["status"] == "reset_failed" and res["score"] == 0.0
