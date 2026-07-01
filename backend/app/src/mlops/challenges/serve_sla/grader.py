"""serve-sla grader entrypoint (runs inside the sandbox).

    python -m mlops.challenges.serve_sla.grader

Reads target + seed + output dir from env, runs the generic grade with serve-sla's
parameters, and writes the obfuscated result file the worker will read.
"""

import asyncio
import os
import traceback

from ...shared.grader.base import GradeConfig, run_grade
from ...shared.grader.result import write_result
from . import contract
from .oracle import ServeSlaOracle


def _f(env, d):
    return float(os.getenv(env, d))


def _i(env, d):
    return int(os.getenv(env, d))


# correctness gate
CORRECTNESS_N = _i("MLOPS_CORRECTNESS_N", 512)
CORRECTNESS_GATE = _f("MLOPS_CORRECTNESS_GATE", 0.999)
TOLERANCE = _f("MLOPS_TOLERANCE", 1e-6)

# load profile  (PROVISIONAL — finalized after the VM is benchmarked)
LOAD_POOL_N = _i("MLOPS_LOAD_POOL_N", 4096)
CONCURRENCY = _i("MLOPS_CONCURRENCY", 64)
WINDOW_S = _f("MLOPS_WINDOW_S", 30.0)
BATCH_SIZE = _i("MLOPS_BATCH_SIZE", 32)
VERIFY_FRACTION = _f("MLOPS_VERIFY_FRACTION", 0.1)

# scoring targets  (PROVISIONAL)
TARGET_RPS = _f("MLOPS_TARGET_RPS", 200.0)
P99_BUDGET_MS = _f("MLOPS_P99_BUDGET_MS", 200.0)
MAX_ERROR_RATE = _f("MLOPS_MAX_ERROR_RATE", 0.02)

# the challenge's point budget — quality in [0, 1] is scaled to points (PROVISIONAL)
MAX_POINTS = _f("MLOPS_SERVE_SLA_MAX_POINTS", 1000.0)


def score_fn(correctness: float, stats: dict) -> float:
    """quality (correctness x latency_factor, in [0, 1]) scaled to the point budget."""
    if (
        stats["correctness_under_load"] is not None
        and stats["correctness_under_load"] < CORRECTNESS_GATE
    ):
        return 0.0  # served wrong answers once load arrived

    loss = max(0.0, 1.0 - stats["error_rate"] / MAX_ERROR_RATE)
    throughput = min(1.0, stats["throughput_rps"] / TARGET_RPS)
    p99 = stats["p99_ms"] or 1e9
    tail = min(1.0, P99_BUDGET_MS / p99)

    quality = correctness * loss * throughput * tail
    return round(quality * MAX_POINTS, 2)


def main():
    result_dir = os.environ["MLOPS_RESULT_DIR"]
    try:
        cfg = GradeConfig(
            target_url=os.environ["MLOPS_TARGET_URL"],
            seed=int(os.environ["MLOPS_SEED"]),
            oracle=ServeSlaOracle(),
            contract=contract,
            tolerance=TOLERANCE,
            correctness_n=CORRECTNESS_N,
            correctness_gate=CORRECTNESS_GATE,
            load_pool_n=LOAD_POOL_N,
            concurrency=CONCURRENCY,
            window_s=WINDOW_S,
            batch_size=BATCH_SIZE,
            verify_fraction=VERIFY_FRACTION,
            score_fn=score_fn,
        )
        result = asyncio.run(run_grade(cfg))
    except Exception as exc:
        # always leave a result file so the worker never hangs waiting
        result = {
            "status": "grader_error",
            "score": 0.0,
            "detail": str(exc)[:300],
            "trace": traceback.format_exc()[-1000:],
        }
    write_result(result, result_dir)


if __name__ == "__main__":
    main()
