import importlib

from app.src.mlops.shared.grader import config as cfg


def test_defaults_present_and_typed():
    assert cfg.CONNECT_TIMEOUT > 0
    assert cfg.REQUEST_DEADLINE > 0
    assert isinstance(cfg.MAX_RESPONSE_BYTES, int) and cfg.MAX_RESPONSE_BYTES > 0
    assert cfg.READINESS_TIMEOUT > 0


def test_env_overrides(monkeypatch):
    monkeypatch.setenv("MLOPS_REQUEST_DEADLINE", "3.5")
    monkeypatch.setenv("MLOPS_MAX_RESPONSE_BYTES", "123")
    try:
        importlib.reload(cfg)
        assert cfg.REQUEST_DEADLINE == 3.5
        assert cfg.MAX_RESPONSE_BYTES == 123
    finally:
        monkeypatch.undo()
        importlib.reload(cfg)  # restore defaults for other tests
