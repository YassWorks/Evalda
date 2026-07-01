"""toxic-pie grader entrypoint (runs inside the sandbox).

    python -m mlops.challenges.toxic_pie.grader

Reads target + seed + output dir from env, runs the Airflow-driven grade with toxic-pie's
parameters, and writes the obfuscated result file the worker will read. All knobs are
env-overridable and forwarded from the worker, so difficulty can be retuned without
rebuilding the image. Defaults are PROVISIONAL, calibrate the distribution tolerance and
batch size once the AMI exists.
"""
import asyncio
import os
import traceback

from .grade import GradeConfig, run_grade
from .oracle import ToxicPieOracle
from ...shared.grader.result import write_result


def _f(env, d):
    return float(os.getenv(env, d))


def _i(env, d):
    return int(os.getenv(env, d))


# batch + noise
BATCH_N = _i("MLOPS_TP_BATCH_N", 400)
NOISE_RATE = _f("MLOPS_TP_NOISE_RATE", 0.05)

# scoring: margin = 1 - max(0, TV - floor)/tolerance; depth = success tasks / total.
# floor 0.05 is just above the measured perfect-pipeline floor (~0.04 max over seeds);
# both PROVISIONAL, recalibrate against the real VM.
DISTRIBUTION_FLOOR = _f("MLOPS_TP_DIST_FLOOR", 0.05)
DISTRIBUTION_TOLERANCE = _f("MLOPS_TP_DIST_TOLERANCE", 0.15)
W_FINAL = _f("MLOPS_TP_W_FINAL", 0.6)
W_DEPTH = _f("MLOPS_TP_W_DEPTH", 0.4)
MAX_POINTS = _f("MLOPS_TP_MAX_POINTS", 1000.0)

# run polling
RUN_TIMEOUT_S = _f("MLOPS_TP_RUN_TIMEOUT_S", 300.0)
RUN_POLL_S = _f("MLOPS_TP_RUN_POLL_S", 3.0)

# Airflow REST auth (verified against Airflow 3.0.3: SimpleAuthManager issues a JWT via
# POST /auth/token; the grade flow logs in with user/password unless a token is supplied).
AIRFLOW_TOKEN = os.getenv("MLOPS_TP_AIRFLOW_TOKEN", "")
AIRFLOW_USER = os.getenv("MLOPS_TP_AIRFLOW_USER", "")
AIRFLOW_PASSWORD = os.getenv("MLOPS_TP_AIRFLOW_PASSWORD", "")


def score_fn(margin: float, depth: float) -> float:
    return round(MAX_POINTS * (W_FINAL * margin + W_DEPTH * depth), 2)


def main():
    result_dir = os.environ["MLOPS_RESULT_DIR"]
    try:
        cfg = GradeConfig(
            target_url=os.environ["MLOPS_TARGET_URL"],
            seed=int(os.environ["MLOPS_SEED"]),
            oracle=ToxicPieOracle(),
            batch_n=BATCH_N,
            noise_rate=NOISE_RATE,
            distribution_floor=DISTRIBUTION_FLOOR,
            distribution_tolerance=DISTRIBUTION_TOLERANCE,
            run_timeout_s=RUN_TIMEOUT_S,
            run_poll_s=RUN_POLL_S,
            airflow_token=AIRFLOW_TOKEN,
            airflow_user=AIRFLOW_USER,
            airflow_password=AIRFLOW_PASSWORD,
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
