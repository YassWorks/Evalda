"""scale-out grader entrypoint (runs inside the sandbox).

    python -m mlops.challenges.scale_out.grader

Reads target + seed + output dir from env, runs the phased burst grade with
scale-out's parameters, and writes the obfuscated result file the worker will read.

All knobs are env-overridable and forwarded from the worker (see shared/sandbox.py),
so the difficulty can be retuned without rebuilding the grader image. The defaults
below are PROVISIONAL — the phase ladder is finalized after the VM is benchmarked.
"""

import asyncio
import os
import traceback

from .grade import GradeConfig, run_grade
from .oracle import ScaleOutOracle
from . import contract
from ...shared.grader.result import write_result


def _f(env, d):
    return float(os.getenv(env, d))


def _i(env, d):
    return int(os.getenv(env, d))


# prediction correctness gate
CORRECTNESS_N = _i("MLOPS_SO_CORRECTNESS_N", 512)
CORRECTNESS_GATE = _f("MLOPS_SO_CORRECTNESS_GATE", 0.999)
TOLERANCE = _f("MLOPS_SO_TOLERANCE", 1e-6)

# ledger value space
KEYSPACE = _i("MLOPS_SO_KEYSPACE", 2048)
VALUE_LOW = _i("MLOPS_SO_VALUE_LOW", -1000)
VALUE_HIGH = _i("MLOPS_SO_VALUE_HIGH", 1000)
REPLAY_FRACTION = _f("MLOPS_SO_REPLAY_FRACTION", 0.05)

# load pool + per-request batch
POOL_N = _i("MLOPS_SO_POOL_N", 4096)
BATCH_SIZE = _i("MLOPS_SO_BATCH_SIZE", 16)
VERIFY_FRACTION = _f("MLOPS_SO_VERIFY_FRACTION", 0.2)

# escalating phase ladder (PROVISIONAL — calibrate against the VM)
N_PHASES = _i("MLOPS_SO_N_PHASES", 6)
BASE_CONCURRENCY = _i("MLOPS_SO_BASE_CONCURRENCY", 16)
CONCURRENCY_GROWTH = _f("MLOPS_SO_CONCURRENCY_GROWTH", 2.0)
BURSTS_PER_PHASE = _i("MLOPS_SO_BURSTS_PER_PHASE", 8)
DEADLINE_S = _f("MLOPS_SO_DEADLINE_MS", 250.0) / 1000.0
MAX_LOSS = _f("MLOPS_SO_MAX_LOSS", 0.02)

# the challenge's point budget
MAX_POINTS = _f("MLOPS_SO_MAX_POINTS", 1000.0)


def score_fn(highest_phase: int, n_phases: int, margin: float) -> float:
    """Highest phase fully passed, plus partial credit for how far into the first
    failed phase they got. Scaled to the point budget."""
    if n_phases <= 0:
        return 0.0
    return round(MAX_POINTS * (highest_phase + margin) / n_phases, 2)


def main():
    result_dir = os.environ["MLOPS_RESULT_DIR"]
    try:
        cfg = GradeConfig(
            target_url=os.environ["MLOPS_TARGET_URL"],
            seed=int(os.environ["MLOPS_SEED"]),
            oracle=ScaleOutOracle(),
            contract=contract,
            tolerance=TOLERANCE,
            correctness_n=CORRECTNESS_N,
            correctness_gate=CORRECTNESS_GATE,
            keyspace=KEYSPACE,
            value_low=VALUE_LOW,
            value_high=VALUE_HIGH,
            replay_fraction=REPLAY_FRACTION,
            pool_n=POOL_N,
            batch_size=BATCH_SIZE,
            verify_fraction=VERIFY_FRACTION,
            n_phases=N_PHASES,
            base_concurrency=BASE_CONCURRENCY,
            concurrency_growth=CONCURRENCY_GROWTH,
            bursts_per_phase=BURSTS_PER_PHASE,
            deadline_s=DEADLINE_S,
            max_loss=MAX_LOSS,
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
