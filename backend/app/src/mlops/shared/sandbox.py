"""Launches a grader sandbox (Docker-out-of-Docker), mirroring the DS pattern.

Hardening at the container boundary: drop all caps, no-new-privileges, read-only
rootfs (only /out and a tmpfs /tmp are writable), pids/mem/cpu caps, a dedicated
network, non-root user (from the image). The sandbox's *only* job is to reach the
team VM and drop a result file in /out — it has no Redis/DB/backend path.

NOTE: egress restricted to the team VM only is enforced at the infra/firewall layer
(security group on the worker host / network policy). Docker alone can't do per-IP
egress cleanly; this launcher gives the dedicated network to hang that rule on.
"""

import os

import docker
from docker.errors import ImageNotFound, NotFound

from app.utils.logger import get_logger
from app.src.mlops.shared.settings import mlops_settings

logger = get_logger(__name__)

# Grader tuning knobs read by the in-sandbox grader (challenges/*/grader.py + the shared
# grader/config.py). Forwarded from the worker env (.env) so they can be changed without
# rebuilding the grader image.
_FORWARDED_ENV = (
    # correctness gate + tolerance
    "MLOPS_CORRECTNESS_N",
    "MLOPS_CORRECTNESS_GATE",
    "MLOPS_TOLERANCE",
    # load profile
    "MLOPS_LOAD_POOL_N",
    "MLOPS_CONCURRENCY",
    "MLOPS_WINDOW_S",
    "MLOPS_BATCH_SIZE",
    "MLOPS_VERIFY_FRACTION",
    # SLA scoring targets
    "MLOPS_TARGET_RPS",
    "MLOPS_P99_BUDGET_MS",
    "MLOPS_MAX_ERROR_RATE",
    "MLOPS_SERVE_SLA_MAX_POINTS",
    # scale-out: prediction gate + ledger value space
    "MLOPS_SO_CORRECTNESS_N",
    "MLOPS_SO_CORRECTNESS_GATE",
    "MLOPS_SO_TOLERANCE",
    "MLOPS_SO_KEYSPACE",
    "MLOPS_SO_VALUE_LOW",
    "MLOPS_SO_VALUE_HIGH",
    "MLOPS_SO_REPLAY_FRACTION",
    # scale-out: load pool + batch
    "MLOPS_SO_POOL_N",
    "MLOPS_SO_BATCH_SIZE",
    "MLOPS_SO_VERIFY_FRACTION",
    # scale-out: escalating burst-phase ladder
    "MLOPS_SO_N_PHASES",
    "MLOPS_SO_BASE_CONCURRENCY",
    "MLOPS_SO_CONCURRENCY_GROWTH",
    "MLOPS_SO_BURSTS_PER_PHASE",
    "MLOPS_SO_DEADLINE_MS",
    "MLOPS_SO_MAX_LOSS",
    "MLOPS_SO_MAX_POINTS",
    # toxic-pie: batch + noise
    "MLOPS_TP_BATCH_N",
    "MLOPS_TP_NOISE_RATE",
    # toxic-pie: depth+margin scoring
    "MLOPS_TP_DIST_FLOOR",
    "MLOPS_TP_DIST_TOLERANCE",
    "MLOPS_TP_W_FINAL",
    "MLOPS_TP_W_DEPTH",
    "MLOPS_TP_MAX_POINTS",
    # toxic-pie: DAG run polling
    "MLOPS_TP_RUN_TIMEOUT_S",
    "MLOPS_TP_RUN_POLL_S",
    # toxic-pie: Airflow REST auth (PROVISIONAL)
    "MLOPS_TP_AIRFLOW_TOKEN",
    "MLOPS_TP_AIRFLOW_USER",
    "MLOPS_TP_AIRFLOW_PASSWORD",
    # HTTP client hardening / timeouts (grader/config.py)
    "MLOPS_CONNECT_TIMEOUT",
    "MLOPS_READ_TIMEOUT",
    "MLOPS_WRITE_TIMEOUT",
    "MLOPS_POOL_TIMEOUT",
    "MLOPS_REQUEST_DEADLINE",
    "MLOPS_MAX_RESPONSE_BYTES",
    "MLOPS_MAX_CONNECTIONS",
    # readiness gate
    "MLOPS_HEALTH_TIMEOUT",
    "MLOPS_READINESS_TIMEOUT",
    "MLOPS_READINESS_POLL",
)


class GradeSandboxError(Exception):
    pass


def _client():
    return docker.from_env()


def ensure_network(client) -> str:
    name = mlops_settings.sandbox_network
    try:
        client.networks.get(name)
    except NotFound:
        logger.info(f"[mlops] creating grader network {name}")
        client.networks.create(name, driver="bridge")
    return name


def _volume_mountpoint(client, name: str) -> str:
    """Host path of a named volume — needed because the grader is a *sibling*
    container on the host daemon, so its bind source must be a host path."""
    try:
        return client.volumes.get(name).attrs["Mountpoint"]
    except NotFound as exc:
        raise GradeSandboxError(f"results volume '{name}' not found") from exc


def ensure_image(client, challenge: str) -> str:
    image = mlops_settings.image_name(challenge)
    try:
        client.images.get(image)
    except ImageNotFound:
        logger.info(f"[mlops] building grader image {image}")
        client.images.build(
            path=str(mlops_settings.build_context),
            dockerfile=mlops_settings.dockerfile(challenge),
            tag=image,
            rm=True,
        )
    return image


def run_grade(challenge: str, target_url: str, seed: int, submission_id: str) -> int:
    """Run one grade to completion. Result lands in the submission's subdir of the
    results volume as <obfuscated>.json.

    Returns the container exit code. Raises GradeSandboxError on infra failure.
    """
    client = _client()
    image = ensure_image(client, challenge)
    network = ensure_network(client)

    # bind only this grade's subdir (host path) into the sandbox — never the whole volume
    host_dir = f"{_volume_mountpoint(client, mlops_settings.result_volume)}/{submission_id}"

    container = None
    try:
        container = client.containers.run(
            image,
            detach=True,
            network=network,
            environment={
                "MLOPS_TARGET_URL": target_url,
                "MLOPS_SEED": str(seed),
                "MLOPS_RESULT_DIR": "/out",
                **{k: os.environ[k] for k in _FORWARDED_ENV if k in os.environ},
            },
            volumes={host_dir: {"bind": "/out", "mode": "rw"}},
            mem_limit=mlops_settings.sandbox_mem_limit,
            nano_cpus=mlops_settings.sandbox_nano_cpus,
            pids_limit=mlops_settings.sandbox_pids_limit,
            cap_drop=["ALL"],
            security_opt=["no-new-privileges:true"],
            read_only=True,
            tmpfs={"/tmp": "size=512m,noexec,nosuid,nodev"},
            network_disabled=False,
        )

        result = container.wait(timeout=mlops_settings.sandbox_timeout_s)
        exit_code = result.get("StatusCode", -1)
        if exit_code != 0:
            tail = container.logs(stderr=True, stdout=True).decode(errors="replace")[
                -1500:
            ]
            logger.warning(f"[mlops] grader exited {exit_code}: {tail}")
        return exit_code

    except Exception as exc:
        logger.error(f"[mlops] sandbox failure: {exc}", exc_info=True)
        raise GradeSandboxError(str(exc)) from exc
    finally:
        if container is not None:
            try:
                container.remove(force=True)
            except Exception:
                logger.error("[mlops] failed to remove grader container", exc_info=True)
