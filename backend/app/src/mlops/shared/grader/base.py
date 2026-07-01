"""The generic grade: readiness -> correctness (gate) -> load -> score.

Challenge specifics (oracle, contract, tolerances, SLA params, scoring) arrive via
GradeConfig. This module knows nothing about any particular model.
"""

import asyncio
from dataclasses import dataclass
from typing import Callable

from . import config
from .client import HardenedClient
from .load import run_load


@dataclass
class GradeConfig:
    target_url: str
    seed: int
    oracle: object            # .generate(seed, n) -> (instances, truth_by_id)
    contract: object          # .build_payload / .parse_predictions
    tolerance: float
    correctness_n: int
    correctness_gate: float   # fraction that must match, else score 0
    load_pool_n: int
    concurrency: int
    window_s: float
    batch_size: int
    verify_fraction: float
    score_fn: Callable        # (correctness, load_stats) -> float


async def _wait_ready(client) -> bool:
    loop = asyncio.get_event_loop()
    deadline = loop.time() + config.READINESS_TIMEOUT
    while loop.time() < deadline:
        if await client.health():
            return True
        await asyncio.sleep(config.READINESS_POLL)
    return False


def _fraction_correct(preds, truth, tol) -> float:
    if not truth:
        return 0.0
    hits = sum(1 for i, t in truth.items() if i in preds and abs(preds[i] - t) <= tol)
    return hits / len(truth)


async def run_grade(cfg: GradeConfig) -> dict:
    base = {"seed": cfg.seed, "score": 0.0}
    async with HardenedClient(cfg.target_url) as client:
        if not await _wait_ready(client):
            return {**base, "status": "unreachable"}

        # --- correctness gate ---
        c_inst, c_truth = cfg.oracle.generate(cfg.seed, cfg.correctness_n)
        reply = await client.predict(cfg.contract.build_payload(c_inst))
        if not reply.ok or reply.status != 200:
            return {
                **base,
                "status": "predict_failed",
                "error": reply.error,
                "http_status": reply.status,
            }
        try:
            preds = cfg.contract.parse_predictions(
                reply.json, [i["ID"] for i in c_inst]
            )
        except Exception as exc:
            return {**base, "status": "bad_response", "detail": str(exc)[:200]}

        correctness = _fraction_correct(preds, c_truth, cfg.tolerance)
        if correctness < cfg.correctness_gate:
            return {
                **base,
                "status": "failed_correctness",
                "correctness": round(correctness, 6),
            }

        # --- load (disjoint pool, derived seed) ---
        l_inst, l_truth = cfg.oracle.generate(cfg.seed + 1, cfg.load_pool_n)
        stats = await run_load(
            client,
            instances=l_inst,
            truth=l_truth,
            contract=cfg.contract,
            tolerance=cfg.tolerance,
            concurrency=cfg.concurrency,
            window_s=cfg.window_s,
            batch_size=cfg.batch_size,
            verify_fraction=cfg.verify_fraction,
            seed=cfg.seed + 1,
        )

        score = cfg.score_fn(correctness, stats)
        return {
            **base,
            "status": "graded",
            "correctness": round(correctness, 6),
            "score": score,
            **stats,
        }
