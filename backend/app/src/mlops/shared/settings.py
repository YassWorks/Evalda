"""Backend-side MLOps settings. Separate from DS; reuses only the Redis endpoint.

Redis is the *same instance* as DS but a different logical DB + key prefix + queue,
so the two competitions never collide. Only the trusted worker/backend read this;
the sandbox never does.
"""

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.src.settings.settings import settings as _base

# mlops tree root (this file is .../mlops/shared/settings.py)
MLOPS_ROOT = Path(__file__).resolve().parents[1]


class MlopsSettings:
    # --- redis (shared instance, isolated namespace) ---
    redis_db_index: int = int(os.getenv("MLOPS_REDIS_DB", "1"))
    key_prefix: str = "mlops:"
    queue: str = "mlops_grade"
    # provisioning blocks for minutes (boot wait); keep it off the grade queue so a
    # launch herd never starves grading. Run a separate worker for this queue.
    provision_queue: str = "mlops_provision"

    @property
    def redis_url(self) -> str:
        pw = _base.redis_password
        return (
            f"redis://:{pw}@{_base.redis_host}:{_base.redis_port}/{self.redis_db_index}"
        )

    def stream_key(self, submission_id: str) -> str:
        return f"{self.key_prefix}verdict_stream:{submission_id}"

    def vm_stream_key(self, vm_id: str) -> str:
        return f"{self.key_prefix}vm_stream:{vm_id}"

    # --- grader images (one per challenge) ---
    image_prefix: str = "mlops-grader-"
    build_context: Path = MLOPS_ROOT  # docker build context

    def image_name(self, challenge: str) -> str:
        return f"{self.image_prefix}{challenge}"

    def dockerfile(self, challenge: str) -> str:
        return f"challenges/{challenge}/Dockerfile"

    # --- sandbox limits ---
    sandbox_mem_limit: str = os.getenv("MLOPS_SANDBOX_MEM", "2g")
    sandbox_nano_cpus: int = int(
        os.getenv("MLOPS_SANDBOX_NANO_CPUS", str(2 * 10**9))
    )  # 2 cores

    sandbox_pids_limit: int = int(os.getenv("MLOPS_SANDBOX_PIDS", "256"))
    sandbox_network: str = os.getenv("MLOPS_SANDBOX_NETWORK", "mlops_grader_net")

    # hard wall-clock cap for a whole grade container
    sandbox_timeout_s: int = int(os.getenv("MLOPS_SANDBOX_TIMEOUT_S", "600"))

    # named volume shared (subdir-per-grade) between worker and the sandbox, plus
    # the worker's own mount point of it.
    result_volume: str = os.getenv("MLOPS_RESULT_VOLUME", "mlops_results_vol")
    result_base_dir: str = os.getenv("MLOPS_RESULT_BASE_DIR", "/mnt/mlops_results")

    # --- VM provisioning (Terraform-driven, boto3-watched) ---
    aws_region: str = os.getenv("AWS_REGION", "eu-north-1")
    serve_port: int = int(os.getenv("MLOPS_SERVE_PORT", "8080"))
    # biggest free-tier-eligible VM (2 vCPU / 8 GB); bump if quota/budget allows
    instance_type: str = os.getenv("MLOPS_INSTANCE_TYPE", "m7i-flex.large")
    # Fallback VM lifetime ONLY when a challenge has no schedule window (dev/unscheduled).
    # In prod a VM lives until its challenge's closes_at (mlops_challenge_windows); this
    # TTL is not used then, so it never force-stops a VM mid-window.
    vm_ttl_hours: int = int(os.getenv("MLOPS_VM_TTL_HOURS", "3"))

    # --- multi-account fan-out (the fleet spans N accounts to dodge the per-account
    # vCPU quota; accounts + their VPC/subnet come from accounts.discover()) ---
    # vCPUs a single VM consumes — drives the capacity-aware account balancer.
    instance_vcpus: int = int(os.getenv("MLOPS_INSTANCE_VCPUS", "2"))
    # On-Demand Standard vCPU ceiling per account (the quota we can't raise on the
    # free trial). slots_per_account = account_vcpu_limit // instance_vcpus.
    account_vcpu_limit: int = int(os.getenv("MLOPS_ACCOUNT_VCPU_LIMIT", "8"))

    @property
    def slots_per_account(self) -> int:
        """How many VMs fit in one account under its vCPU quota."""
        return self.account_vcpu_limit // self.instance_vcpus

    # CIDR allowed to reach the VM's serving port — the backend's stable egress IP/32.
    # Replaces the old same-account source-SG rule (dead across accounts). Defaults
    # open for non-prod; lock to the backend EIP in prod.
    backend_cidr: str = os.getenv("MLOPS_BACKEND_CIDR", "0.0.0.0/0")

    # --- competition rules (mirrors datasc_*; gates launch + submit + leaderboard) ---
    competition_start: str = os.getenv("MLOPS_COMPETITION_START", "")
    competition_end: str = os.getenv("MLOPS_COMPETITION_END", "")
    blind_duration_hours: float = float(os.getenv("MLOPS_BLIND_DURATION_HOURS", "1"))

    # per-challenge attempt quota (only accepted attempts count) + concurrency cap
    max_attempts_per_challenge: int = int(os.getenv("MLOPS_MAX_ATTEMPTS_PER_CHALLENGE", "20"))
    max_concurrent_challenges: int = int(os.getenv("MLOPS_MAX_CONCURRENT_CHALLENGES", "3"))

    # max concurrent WS streams per user — must cover all challenge cards that can
    # provision/grade at once (>= max_concurrent_challenges).
    ws_max_connections: int = int(os.getenv("MLOPS_WS_MAX_CONNECTIONS", "4"))

    # how often the reaper sweeps for expired VMs (celery beat cadence)
    reap_interval_seconds: int = int(os.getenv("MLOPS_REAP_INTERVAL_S", "30"))

    # a 'provisioning' row stuck longer than this (lost task / dead worker) is reclaimed
    # so the team can relaunch. Must exceed the worst-case provision time (status-ok wait).
    provision_timeout_minutes: int = int(os.getenv("MLOPS_PROVISION_TIMEOUT_MIN", "10"))

    # the fixed challenge catalog (tied to built packer/terraform artifacts)
    challenges: tuple[str, ...] = ("serve_sla", "scale_out", "toxic_pie")

    # terraform binary + per-challenge config; state is isolated per team under state_root
    terraform_bin: str = os.getenv("TERRAFORM_BIN", "terraform")
    tf_dir_root: Path = MLOPS_ROOT.parents[2] / "terraform"  # backend/terraform
    tf_state_root: Path = Path(
        os.getenv("MLOPS_TF_STATE_ROOT", "/mnt/mlops_tfstate")
    )

    def tf_config_dir(self, challenge: str) -> Path:
        return self.tf_dir_root / challenge.replace("_", "-")

    def packer_manifest(self, challenge: str, account_id: str = "1") -> Path:
        # AMIs are account-scoped, so each account gets its own manifest, named with
        # the same suffix convention as the env creds (account 1 -> manifest.json,
        # account 2 -> manifest2.json, ...). generate-AMIs.sh --account N writes these.
        suffix = "" if account_id == "1" else account_id
        name = f"manifest{suffix}.json"
        return self.tf_dir_root.parent / "packer" / challenge.replace("_", "-") / name

    @staticmethod
    def _parse_iso(value: str) -> datetime | None:
        """ISO-8601 string -> tz-aware datetime (assumes UTC if naive), or None."""
        if not value:
            return None
        dt = datetime.fromisoformat(value)
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt

    def competition_window(self, now: datetime | None = None) -> dict:
        """(start, end, blind_start, is_open, in_blind) for the current moment.

        is_open is True only inside [start, end]; when start/end aren't configured the
        window is treated as always-open so non-prod environments aren't locked out.
        """
        now = now or datetime.now(timezone.utc)
        start = self._parse_iso(self.competition_start)
        end = self._parse_iso(self.competition_end)
        blind_start = end - timedelta(hours=self.blind_duration_hours) if end else None
        is_open = (start is None or now >= start) and (end is None or now < end)
        in_blind = blind_start is not None and now >= blind_start
        return {
            "start": start,
            "end": end,
            "blind_start": blind_start,
            "is_open": is_open,
            "in_blind": in_blind,
        }


mlops_settings = MlopsSettings()
