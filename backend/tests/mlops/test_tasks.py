import json

import pytest

from app.src.mlops.shared import tasks
from app.src.mlops.shared.worker import celery_app
from app.src.mlops.shared.grader.result import RESULT_FILENAME


class _Resp:
    def __init__(self, data):
        self.data = data


class _FakeTable:
    def __init__(self, sink):
        self.sink = sink
        self._mode = None

    def select(self, *a, **k):
        self._mode = "select"
        return self

    def update(self, payload):
        self._mode = "update"
        self.sink["updates"].append(payload)
        return self

    def eq(self, *a, **k):
        return self

    def single(self):
        return self

    def execute(self):
        if self._mode == "select":
            return _Resp({"challenge": "serve_sla", "endpoint_url": "http://vm:8000"})
        return _Resp(None)


class _FakeDb:
    def __init__(self, sink):
        self.sink = sink

    def table(self, name):
        return _FakeTable(self.sink)


@pytest.fixture
def eager():
    celery_app.conf.task_always_eager = True
    celery_app.conf.task_eager_propagates = True
    yield
    celery_app.conf.task_always_eager = False
    celery_app.conf.task_eager_propagates = False


def _wire(monkeypatch, tmp_path, run_grade_impl):
    sink = {"updates": [], "streams": []}
    monkeypatch.setattr(tasks, "get_sync_client", lambda: _FakeDb(sink))
    monkeypatch.setattr(tasks.redis_client, "xadd", lambda *a, **k: sink["streams"].append((a, k)))
    monkeypatch.setattr(tasks.redis_client, "expire", lambda *a, **k: None)
    monkeypatch.setattr(tasks.mlops_settings, "result_base_dir", str(tmp_path))
    monkeypatch.setattr(tasks, "run_grade", run_grade_impl)
    return sink


def test_grade_happy_path(eager, tmp_path, monkeypatch):
    def fake_run_grade(challenge, target_url, seed, submission_id):
        d = tmp_path / submission_id
        d.mkdir(parents=True, exist_ok=True)
        (d / RESULT_FILENAME).write_text(
            json.dumps({"status": "graded", "score": 0.7, "correctness": 1.0})
        )
        return 0

    sink = _wire(monkeypatch, tmp_path, fake_run_grade)
    res = tasks.grade_submission.apply(args=["sub1"]).get()

    assert res["status"] == "graded" and res["score"] == 0.7
    last = sink["updates"][-1]
    assert last["status"] == "graded"
    assert last["metrics"] == {"status": "graded", "score": 0.7, "correctness": 1.0}  # JSONB dict
    assert isinstance(last["seed"], int)
    assert sink["streams"], "verdict stream should have been written"
    assert not (tmp_path / "sub1").exists()  # result dir cleaned up


def test_grade_missing_result_file_marks_error(eager, tmp_path, monkeypatch):
    def fake_run_grade(challenge, target_url, seed, submission_id):
        return 0  # writes no result file

    sink = _wire(monkeypatch, tmp_path, fake_run_grade)
    with pytest.raises(Exception):
        tasks.grade_submission.apply(args=["sub2"]).get()
    assert sink["updates"][-1]["status"] == "error"
