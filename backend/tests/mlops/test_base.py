import asyncio

from app.src.mlops.challenges.serve_sla import contract
from app.src.mlops.shared.grader import base
from app.src.mlops.shared.grader.client import Reply


class FakeOracle:
    """Deterministic instances + a constant truth per row."""

    def generate(self, seed, n):
        instances = [{"ID": i} for i in range(n)]
        truth = {i: 0.42 for i in range(n)}
        return instances, truth


class FakeClient:
    def __init__(self, base_url, *, healthy=True, mode="ok"):
        self._healthy = healthy
        self._mode = mode

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def health(self):
        return self._healthy

    async def predict(self, payload):
        if self._mode == "fail":
            return Reply(False, None, 0.001, None, "timeout")
        if self._mode == "bad_json":
            return Reply(True, 200, 0.001, {"unexpected": 1}, None)
        offset = 1.0 if self._mode == "wrong" else 0.0
        preds = [{"ID": b["ID"], "prediction": 0.42 + offset} for b in payload["instances"]]
        return Reply(True, 200, 0.003, {"predictions": preds}, None)


def _cfg(**kw):
    defaults = dict(
        target_url="http://fake", seed=1, oracle=FakeOracle(), contract=contract,
        tolerance=1e-9, correctness_n=8, correctness_gate=0.99,
        load_pool_n=8, concurrency=1, window_s=0.1, batch_size=2,
        verify_fraction=1.0, score_fn=lambda c, s: 0.9,
    )
    defaults.update(kw)
    return base.GradeConfig(**defaults)


def _patch_client(monkeypatch, **client_kw):
    monkeypatch.setattr(base, "HardenedClient", lambda url: FakeClient(url, **client_kw))


def test_unreachable(monkeypatch):
    monkeypatch.setattr(base.config, "READINESS_TIMEOUT", 0.2)
    monkeypatch.setattr(base.config, "READINESS_POLL", 0.05)
    _patch_client(monkeypatch, healthy=False)
    res = asyncio.run(base.run_grade(_cfg()))
    assert res["status"] == "unreachable" and res["score"] == 0.0


def test_predict_failed(monkeypatch):
    _patch_client(monkeypatch, mode="fail")
    res = asyncio.run(base.run_grade(_cfg()))
    assert res["status"] == "predict_failed" and res["score"] == 0.0


def test_bad_response(monkeypatch):
    _patch_client(monkeypatch, mode="bad_json")
    res = asyncio.run(base.run_grade(_cfg()))
    assert res["status"] == "bad_response" and res["score"] == 0.0


def test_failed_correctness_gate(monkeypatch):
    _patch_client(monkeypatch, mode="wrong")
    res = asyncio.run(base.run_grade(_cfg()))
    assert res["status"] == "failed_correctness" and res["score"] == 0.0


def test_graded_runs_load_and_scores(monkeypatch):
    _patch_client(monkeypatch, mode="ok")
    res = asyncio.run(base.run_grade(_cfg()))
    assert res["status"] == "graded"
    assert res["correctness"] == 1.0
    assert res["score"] == 0.9          # score_fn invoked
    assert "throughput_rps" in res      # load stats merged in
