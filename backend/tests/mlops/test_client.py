"""Security/robustness tests for the hardened client against a hostile local server."""
import asyncio
import json
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app.src.mlops.shared.grader import config
from app.src.mlops.shared.grader.client import HardenedClient


@contextmanager
def _server(handler_cls):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{srv.server_address[1]}"
    finally:
        srv.shutdown()


def _handler(behaviour):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _do(self):
            behaviour(self)

        do_GET = _do
        do_POST = _do

    return H


def _tighten(monkeypatch):
    # shrink limits so the slow/oversize tests run fast
    monkeypatch.setattr(config, "REQUEST_DEADLINE", 1.0)
    monkeypatch.setattr(config, "READ_TIMEOUT", 0.5)
    monkeypatch.setattr(config, "CONNECT_TIMEOUT", 1.0)
    monkeypatch.setattr(config, "MAX_RESPONSE_BYTES", 2048)


def test_health_ok():
    def b(h):
        h.send_response(200)
        h.end_headers()
        h.wfile.write(b'{"status":"ok"}')

    async def go(url):
        async with HardenedClient(url) as c:
            return await c.health()

    with _server(_handler(b)) as url:
        assert asyncio.run(go(url)) is True


def test_health_false_on_wrong_body():
    def b(h):
        h.send_response(200)
        h.end_headers()
        h.wfile.write(b'{"status":"starting"}')

    async def go(url):
        async with HardenedClient(url) as c:
            return await c.health()

    with _server(_handler(b)) as url:
        assert asyncio.run(go(url)) is False


def test_redirect_not_followed(monkeypatch):
    _tighten(monkeypatch)

    def b(h):
        h.send_response(302)
        h.send_header("Location", "http://169.254.169.254/latest/meta-data/")
        h.end_headers()

    async def go(url):
        async with HardenedClient(url) as c:
            return await c._request("GET", "/")

    with _server(_handler(b)) as url:
        r = asyncio.run(go(url))
    assert r.status == 302          # stayed on the redirect, never chased it
    assert r.error is None


def test_oversize_body_rejected(monkeypatch):
    _tighten(monkeypatch)

    def b(h):
        h.send_response(200)
        h.end_headers()
        h.wfile.write(b"x" * 100_000)  # > 2048 cap

    async def go(url):
        async with HardenedClient(url) as c:
            return await c._request("GET", "/")

    with _server(_handler(b)) as url:
        r = asyncio.run(go(url))
    assert r.ok is False and r.error == "too_large"


def test_slow_response_times_out(monkeypatch):
    _tighten(monkeypatch)

    def b(h):
        time.sleep(3)  # > REQUEST_DEADLINE
        h.send_response(200)
        h.end_headers()
        h.wfile.write(b"{}")

    async def go(url):
        async with HardenedClient(url) as c:
            return await c._request("GET", "/")

    with _server(_handler(b)) as url:
        t = time.perf_counter()
        r = asyncio.run(go(url))
        elapsed = time.perf_counter() - t
    assert r.ok is False and r.error == "timeout"
    assert elapsed < 2.5  # bounded, did not hang for the full 3s+


def test_bad_json_flagged(monkeypatch):
    _tighten(monkeypatch)

    def b(h):
        h.send_response(200)
        h.end_headers()
        h.wfile.write(b"not json")

    async def go(url):
        async with HardenedClient(url) as c:
            return await c._request("GET", "/")

    with _server(_handler(b)) as url:
        r = asyncio.run(go(url))
    assert r.ok is False and r.error == "bad_json"


def test_predict_parses_json():
    def b(h):
        length = int(h.headers.get("Content-Length", 0))
        h.rfile.read(length)
        h.send_response(200)
        h.end_headers()
        h.wfile.write(json.dumps({"predictions": []}).encode())

    async def go(url):
        async with HardenedClient(url) as c:
            return await c.predict({"instances": []})

    with _server(_handler(b)) as url:
        r = asyncio.run(go(url))
    assert r.ok and r.status == 200 and r.json == {"predictions": []}
