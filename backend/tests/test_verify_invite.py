import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.src.auth.limiter import limiter
from app.src.db.client import get_db_client
from app.src.routers import auth as auth_router
from app.src.settings.settings import settings


class _FakeQuery:
    def __init__(self, rows):
        self._rows = rows
        self._filters = {}

    def select(self, *args, **kwargs):
        return self

    def eq(self, col, val):
        self._filters[col] = val
        return self

    def limit(self, _n):
        return self

    async def execute(self):
        data = [
            row
            for row in self._rows
            if all(row.get(k) == v for k, v in self._filters.items())
        ]

        class _Resp:
            pass

        resp = _Resp()
        resp.data = data
        return resp


class _FakeDb:
    def __init__(self, rows):
        self._rows = rows

    def table(self, _name):
        return _FakeQuery(self._rows)


def _make_client(rows, monkeypatch):
    monkeypatch.setattr(settings, "datasc_code", "DATASC123")
    monkeypatch.setattr(settings, "mlops_code", "MLOPS456")

    app = FastAPI()
    app.state.limiter = limiter
    limiter.enabled = False
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.include_router(auth_router.router)

    async def _fake_db():
        return _FakeDb(rows)

    app.dependency_overrides[get_db_client] = _fake_db
    return TestClient(app)


def test_unknown_code_returns_400(monkeypatch):
    client = _make_client([], monkeypatch)
    r = client.post("/auth/verify-invite", json={"code": "nope", "email": "a@b.com"})
    assert r.status_code == 400


def test_valid_code_but_email_not_whitelisted_returns_403(monkeypatch):
    # email is whitelisted for mlops, but the datasc code is entered
    rows = [{"email": "a@b.com", "competition": "mlops"}]
    client = _make_client(rows, monkeypatch)
    r = client.post("/auth/verify-invite", json={"code": "DATASC123", "email": "a@b.com"})
    assert r.status_code == 403


def test_valid_code_and_whitelisted_returns_competition(monkeypatch):
    rows = [{"email": "a@b.com", "competition": "datasc"}]
    client = _make_client(rows, monkeypatch)
    r = client.post("/auth/verify-invite", json={"code": "DATASC123", "email": "A@B.com"})
    assert r.status_code == 200
    assert r.json() == {"competition": "datasc"}
