"""toxic-pie grade flow: readiness -> land batch -> trigger DAG -> poll -> depth + margin.

Forked from the generic base grade on purpose: this challenge drives an Airflow pipeline
through the participant's reverse proxy (one port), not a synchronous /predict. It reuses
the hardened client, the readiness gate, the oracle pattern and the result writer. The
grader never loads the model, truth is the holdout's labels (see oracle).

Score = w_final * margin + w_depth * depth, scaled to the point budget:
  - depth  = fraction of the fixed task skeleton that reached `success` (how far it ran),
  - margin = how close the final distribution is to the expected one (TV distance).
A run that errors partway still earns depth; only a correct distribution earns the margin.

NOTE: the Airflow REST specifics (auth, request/response shapes, xcom value encoding) are
PROVISIONAL and must be verified against the AMI's Airflow 3 once it exists.
"""
import asyncio
from dataclasses import dataclass
from typing import Callable

from ...shared.grader import config
from ...shared.grader.client import HardenedClient
from . import contract


@dataclass
class GradeConfig:
    target_url: str
    seed: int
    oracle: object
    batch_n: int
    noise_rate: float
    distribution_floor: float       # irreducible TV a correct pipeline still has vs labels
    distribution_tolerance: float   # extra TV (beyond the floor) at which margin reaches 0
    run_timeout_s: float
    run_poll_s: float
    # Airflow REST auth: a pre-supplied bearer token, OR a user/password we log in with.
    airflow_token: str
    airflow_user: str
    airflow_password: str
    score_fn: Callable              # (margin, depth) -> points


async def _wait_ready(client) -> bool:
    loop = asyncio.get_event_loop()
    deadline = loop.time() + config.READINESS_TIMEOUT
    while loop.time() < deadline:
        if await client.health():
            return True
        await asyncio.sleep(config.READINESS_POLL)
    return False


def _api(path: str) -> str:
    return f"/api/v2/dags/{contract.DAG_ID}{path}"


async def _auth_headers(client, cfg):
    """Resolve the Authorization header for Airflow's REST API.

    Airflow 3 (SimpleAuthManager) uses JWT: log in at POST /auth/token with
    username/password to get an access_token, then send it as a Bearer. A pre-supplied
    token short-circuits the login. Returns {} when no auth is configured (e.g. a test
    env with auth disabled), or None when a configured login fails.
    """
    if cfg.airflow_token:
        return {"Authorization": f"Bearer {cfg.airflow_token}"}
    if cfg.airflow_user and cfg.airflow_password:
        r = await client.request(
            "POST", "/auth/token",
            {"username": cfg.airflow_user, "password": cfg.airflow_password},
        )
        if r.ok and r.status in (200, 201) and isinstance(r.json, dict):
            tok = r.json.get("access_token")
            if tok:
                return {"Authorization": f"Bearer {tok}"}
        return None
    return {}


async def _poll_run(client, run_id, headers, timeout_s, poll_s):
    loop = asyncio.get_event_loop()
    deadline = loop.time() + timeout_s
    last = None
    while loop.time() < deadline:
        r = await client.request("GET", _api(f"/dagRuns/{run_id}"), headers=headers)
        if r.ok and r.status == 200:
            last = contract.parse_run_state(r.json)
            if last in ("success", "failed"):
                return last
        await asyncio.sleep(poll_s)
    return last  # None / "running" -> ran out of budget; still read partial progress below


async def run_grade(cfg: GradeConfig) -> dict:
    base = {"seed": cfg.seed, "score": 0.0}
    run_id = f"grade-{cfg.seed}"
    comments, expected = cfg.oracle.generate(cfg.seed, cfg.batch_n, cfg.noise_rate)

    async with HardenedClient(cfg.target_url) as client:
        if not await _wait_ready(client):
            return {**base, "status": "unreachable"}

        # authenticate to Airflow's REST API (JWT login unless a token was supplied)
        headers = await _auth_headers(client, cfg)
        if headers is None:
            return {**base, "status": "auth_failed"}

        # land the batch
        store = await client.request(
            "POST", "/store-data", contract.store_payload(run_id, comments)
        )
        if not (store.ok and store.status in (200, 201, 204)):
            return {**base, "status": "store_failed",
                    "http_status": store.status, "error": store.error}

        # unpause the DAG (new DAGs are paused at creation; a paused run never executes).
        # best-effort: if the DAG isn't registered (import error) this 404s and the trigger
        # below reports trigger_failed.
        await client.request(
            "PATCH", _api("?update_mask=is_paused"), {"is_paused": False}, headers=headers
        )

        # trigger the DAG (a DAG that fails to import isn't registered -> non-2xx here)
        trig = await client.request(
            "POST", _api("/dagRuns"),
            contract.trigger_body(run_id, run_id), headers=headers,
        )
        if not (trig.ok and trig.status in (200, 201)):
            return {**base, "status": "trigger_failed",
                    "http_status": trig.status, "error": trig.error}

        # poll to a terminal state (a `failed` run is fine -> partial depth)
        state = await _poll_run(
            client, run_id, headers, cfg.run_timeout_s, cfg.run_poll_s
        )

        # depth from per-task states
        depth, states = 0.0, {}
        ti = await client.request(
            "GET", _api(f"/dagRuns/{run_id}/taskInstances"), headers=headers
        )
        if ti.ok and ti.status == 200:
            try:
                depth, states = contract.depth_from_task_instances(ti.json)
            except Exception:
                pass

        # final distribution from the last task's XCom
        margin, participant = 0.0, None
        xc = await client.request(
            "GET",
            _api(f"/dagRuns/{run_id}/taskInstances/{contract.FINAL_TASK}/xcomEntries/return_value"),
            headers=headers,
        )
        if xc.ok and xc.status == 200:
            try:
                participant = contract.parse_distribution(xc.json)
                tv = contract.tv_distance(participant, expected)
                # grade relative to the irreducible floor: a correct pipeline sits ~floor
                # away from the label-truth (model error + multi-hot reduction), so only
                # excess beyond the floor costs margin.
                excess = max(0.0, tv - cfg.distribution_floor)
                if cfg.distribution_tolerance > 0:
                    margin = max(0.0, min(1.0, 1.0 - excess / cfg.distribution_tolerance))
            except Exception:
                pass

        return {
            **base,
            "status": "graded",
            "score": cfg.score_fn(margin, depth),
            "run_state": state,
            "depth": round(depth, 6),
            "margin": round(margin, 6),
            "expected_distribution": expected,
            "participant_distribution": participant,
            "task_states": states,
        }
