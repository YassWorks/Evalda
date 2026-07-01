"""Hardened async HTTP client for talking to a participant-controlled endpoint.

We connect *out* to a server the attacker controls. They can't run code in us by
returning JSON we parse to floats — but they can try to exhaust or stall us. Guards:

  - strict connect/read/write/pool timeouts;
  - a hard per-request deadline (anti-slowloris: bounds total time even if the
    server trickles bytes to keep resetting the read clock);
  - a response-body byte cap streamed and aborted early (anti oversize/zip bomb);
  - follow_redirects=False (anti-SSRF: no 302 -> 169.254.169.254 / internal hosts).
"""

import asyncio
import json
import time
from dataclasses import dataclass

import httpx

from . import config


@dataclass
class Reply:
    ok: bool            # transport succeeded and body parsed within limits
    status: int | None
    elapsed: float      # seconds, measured by us
    json: object | None
    error: str | None   # "timeout" | "too_large" | "transport" | "bad_json" | None


class _TooLarge(Exception):
    pass


class HardenedClient:
    def __init__(self, base_url: str):
        self._client = httpx.AsyncClient(
            base_url=base_url,
            follow_redirects=False,
            timeout=httpx.Timeout(
                connect=config.CONNECT_TIMEOUT,
                read=config.READ_TIMEOUT,
                write=config.WRITE_TIMEOUT,
                pool=config.POOL_TIMEOUT,
            ),
            limits=httpx.Limits(
                max_connections=config.MAX_CONNECTIONS,
                max_keepalive_connections=config.MAX_CONNECTIONS,
            ),
        )

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        await self._client.aclose()

    async def _read_capped(
        self, method: str, path: str, json_body, headers=None
    ) -> tuple[int, object]:
        cap = config.MAX_RESPONSE_BYTES
        async with self._client.stream(method, path, json=json_body, headers=headers) as r:
            cl = r.headers.get("content-length")
            if cl is not None and cl.isdigit() and int(cl) > cap:
                raise _TooLarge()
            buf = bytearray()
            async for chunk in r.aiter_bytes():
                buf += chunk
                if len(buf) > cap:
                    raise _TooLarge()
            return r.status_code, json.loads(buf) if buf else None

    async def _request(self, method: str, path: str, json_body=None, headers=None) -> Reply:
        t0 = time.perf_counter()
        try:
            status, parsed = await asyncio.wait_for(
                self._read_capped(method, path, json_body, headers),
                timeout=config.REQUEST_DEADLINE,
            )
            return Reply(True, status, time.perf_counter() - t0, parsed, None)
        except _TooLarge:
            return Reply(False, None, time.perf_counter() - t0, None, "too_large")
        except (asyncio.TimeoutError, httpx.TimeoutException):
            return Reply(False, None, time.perf_counter() - t0, None, "timeout")
        except json.JSONDecodeError:
            return Reply(False, None, time.perf_counter() - t0, None, "bad_json")
        except httpx.HTTPError:
            return Reply(False, None, time.perf_counter() - t0, None, "transport")

    async def request(self, method: str, path: str, json_body=None, headers=None) -> Reply:
        """Generic hardened request, for challenges that talk to more than the fixed
        /health + /predict surface (e.g. an Airflow REST API behind a proxy)."""
        return await self._request(method, path, json_body, headers)

    async def health(self) -> bool:
        r = await self._request("GET", "/health")
        return bool(
            r.ok
            and r.status == 200
            and isinstance(r.json, dict)
            and r.json.get("status") == "ok"
        )

    async def predict(self, payload: dict) -> Reply:
        return await self._request("POST", "/predict", payload)

    async def query(self) -> Reply:
        return await self._request("GET", "/query")

    async def reset(self) -> Reply:
        return await self._request("POST", "/reset")
