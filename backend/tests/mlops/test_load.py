import asyncio

from app.src.mlops.challenges.serve_sla import contract
from app.src.mlops.shared.grader.client import Reply
from app.src.mlops.shared.grader.load import run_load


class FakeClient:
    """Echoes truth back (optionally wrong / failing) for the requested batch."""

    def __init__(self, truth, *, fail=False, wrong=False):
        self.truth = truth
        self.fail = fail
        self.wrong = wrong

    async def predict(self, payload):
        if self.fail:
            return Reply(False, None, 0.001, None, "timeout")
        preds = [
            {"ID": b["ID"], "prediction": self.truth[b["ID"]] + (1.0 if self.wrong else 0.0)}
            for b in payload["instances"]
        ]
        return Reply(True, 200, 0.005, {"predictions": preds}, None)


def _pool(n=8):
    instances = [{"ID": i, "x": i} for i in range(n)]
    truth = {i: float(i) / 10 for i in range(n)}
    return instances, truth


def _run(client, instances, truth, **kw):
    defaults = dict(
        contract=contract, tolerance=1e-9, concurrency=2, window_s=0.2,
        batch_size=4, verify_fraction=1.0, seed=1,
    )
    defaults.update(kw)
    return asyncio.run(run_load(client, instances=instances, truth=truth, **defaults))


def test_healthy_load_aggregates_metrics():
    inst, truth = _pool()
    stats = _run(FakeClient(truth), inst, truth)
    assert stats["requests"] > 0
    assert stats["errors"] == 0
    assert stats["error_rate"] == 0.0
    assert stats["throughput_rps"] > 0
    assert stats["p50_ms"] >= 0 and stats["p99_ms"] >= stats["p50_ms"]
    assert stats["correctness_under_load"] == 1.0
    assert stats["checked_under_load"] > 0


def test_failing_endpoint_counts_errors():
    inst, truth = _pool()
    stats = _run(FakeClient(truth, fail=True), inst, truth)
    assert stats["error_rate"] == 1.0
    assert stats["throughput_rps"] == 0.0


def test_wrong_answers_drop_correctness_under_load():
    inst, truth = _pool()
    stats = _run(FakeClient(truth, wrong=True), inst, truth)
    assert stats["correctness_under_load"] == 0.0
