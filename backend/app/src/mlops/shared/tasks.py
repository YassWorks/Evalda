"""MLOps grade task. Launches the sandbox, reads its file-based result, reports.

The sandbox never touches Redis/DB — this trusted task is the only thing that reads
the obfuscated result file and writes Redis/DB, exactly like the DS scorer.

NOTE: the `mlops_submissions` columns and the VM endpoint source are assumptive
(endpoint_url, challenge, status, score, seed, metrics) — they pair with a migration +
the provisioning layer that aren't built yet. Marked inline.
"""

import json
import secrets
import shutil
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path

import redis

from app.src.mlops.shared import infra, schedule
from app.src.mlops.shared.infra import accounts, aws
from app.src.mlops.shared.worker import celery_app
from app.src.mlops.shared.settings import mlops_settings
from app.src.mlops.shared.sandbox import run_grade
from app.src.mlops.shared.status import counts_toward_quota
from app.src.mlops.shared.grader.result import RESULT_FILENAME
from app.src.db.client import get_sync_client
from app.src.settings.settings import settings as base_settings
from app.utils.logger import get_logger

logger = get_logger(__name__)

redis_client = redis.Redis(
    host=base_settings.redis_host,
    port=base_settings.redis_port,
    password=base_settings.redis_password,
    db=mlops_settings.redis_db_index,
    decode_responses=True,
)


def _stream(submission_id: str, **payload):
    redis_client.xadd(mlops_settings.stream_key(submission_id), payload)


def _vm_stream(vm_id: str, **payload):
    redis_client.xadd(mlops_settings.vm_stream_key(vm_id), payload)


def _scalars(result: dict) -> dict:
    return {k: str(v) for k, v in result.items() if isinstance(v, (int, float, str))}


@celery_app.task(bind=True)
def grade_submission(self, submission_id: str):
    db = get_sync_client()
    stream_key = mlops_settings.stream_key(submission_id)
    result_dir = Path(mlops_settings.result_base_dir) / submission_id

    try:
        sub = (
            db.table("mlops_submissions")
            .select("*")
            .eq("id", submission_id)
            .single()
            .execute()
            .data
        )
        challenge = sub["challenge"]      # assumptive column
        target_url = sub["endpoint_url"]  # assumptive column (from provisioning)

        seed = secrets.randbelow(2**31)   # logged for dispute reproducibility
        result_dir.mkdir(parents=True, exist_ok=True)
        result_dir.chmod(0o777)           # the non-root sandbox writes its result here

        _stream(
            submission_id, status="grading", message="Grading started...", progress="10"
        )
        logger.info(
            f"[mlops][{submission_id}] grading {challenge} -> {target_url} (seed={seed})"
        )

        run_grade(challenge, target_url, seed, submission_id)

        result_path = result_dir / RESULT_FILENAME
        if not result_path.exists():
            raise RuntimeError("grader produced no result file")
        result = json.loads(result_path.read_text())

        status = result.get("status", "unknown")
        score = result.get("score", 0.0)

        db.table("mlops_submissions").update(
            {
                "status": status,
                "score": score,
                "seed": seed,
                "metrics": result,  # JSONB column — pass the dict, not a JSON string
            }
        ).eq("id", submission_id).execute()

        # an accepted verdict (any score, incl. their-fault failures) feeds the
        # leaderboard; our-side failures don't. Never let a best_score hiccup fail
        # the grade itself.
        if counts_toward_quota(status) and sub.get("team_id"):
            try:
                db.rpc(
                    "mlops_increment_submission_count", {"team_id": sub["team_id"]}
                ).execute()
                db.rpc(
                    "mlops_update_best_score", {"p_team_id": sub["team_id"]}
                ).execute()
            except Exception:
                logger.error(
                    f"[mlops][{submission_id}] team stats update failed", exc_info=True
                )

        # _scalars(result) already carries "status"; don't pass it again
        _stream(submission_id, progress="100", **_scalars(result))
        logger.info(f"[mlops][{submission_id}] graded: {status} score={score}")
        return {"submission_id": submission_id, "status": status, "score": score}

    except Exception as exc:
        logger.error(f"[mlops][{submission_id}] grade failed: {exc}", exc_info=True)
        try:
            db.table("mlops_submissions").update({"status": "error"}).eq(
                "id", submission_id
            ).execute()
        except Exception:
            logger.error(
                f"[mlops][{submission_id}] failed to mark error", exc_info=True
            )
        _stream(submission_id, status="error", message="Grading failed.", progress="0")
        raise

    finally:
        shutil.rmtree(result_dir, ignore_errors=True)
        redis_client.expire(stream_key, 3600)


# --------------------------------------------------------------------------- VM lifecycle
# provision_vm() blocks on a readiness wait (a minute+), so it must run off any request's
# critical path — here, in the worker. The mlops_vms row id is the unit of work.


def _vm_expiry(challenge: str, db, now: datetime | None = None) -> datetime:
    """When this VM must die: its challenge's window close, clamped to the competition
    end. Unscheduled (dev) falls back to now + the TTL safety so VMs don't live forever."""
    now = now or datetime.now(timezone.utc)
    windows = db.table("mlops_challenge_windows").select("*").execute().data
    closes = schedule.closes_at(windows, challenge)
    comp_end = mlops_settings.competition_window(now)["end"]

    candidates = [d for d in (closes, comp_end) if d is not None]
    if candidates:
        return min(candidates)
    return now + timedelta(hours=mlops_settings.vm_ttl_hours)  # unscheduled fallback


def _teardown_row(db, row: dict) -> None:
    """Destroy the VM, then mark the row terminated. If destroy raises, the row stays
    non-terminated and the next reaper sweep retries it."""
    infra.teardown_vm(row["challenge"], str(row["team_id"]), row.get("account"))
    db.table("mlops_vms").update({"status": "terminated"}).eq("id", row["id"]).execute()


def _reclaim_failed_vm(db, row: dict) -> None:
    """A provision that failed or stalled is OUR fault, so it must not cost the team the
    challenge. Tear down any partial resources and remove the row entirely — that frees
    the UNIQUE (team, challenge) slot + the concurrency slot so they can relaunch."""
    try:
        infra.teardown_vm(row["challenge"], str(row["team_id"]), row.get("account"))
    except Exception:
        logger.error(
            f"[mlops][vm {row['id']}] cleanup after failed provision failed",
            exc_info=True,
        )
    db.table("mlops_vms").delete().eq("id", row["id"]).execute()


def _batch_terminate(db, rows: list[dict]) -> list[str]:
    """Capacity-critical teardown: kill all expired VMs with ONE boto3 terminate per
    account, accounts in PARALLEL, so a whole challenge's fleet clears the per-account
    vCPU quota inside the between-windows grace (instead of N serial terraform destroys).

    A row is finalized (marked terminated + its slow terraform/SG/key cleanup dispatched)
    only if its account's terminate succeeded — a failed account's rows stay so the next
    sweep retries them. Rows that never got an instance are safe to finalize directly.
    """
    if not rows:
        return []

    by_acct: dict[str, list[str]] = defaultdict(list)
    for r in rows:
        if r.get("instance_id") and r.get("account"):
            by_acct[r["account"]].append(r["instance_id"])

    succeeded: set[str] = set()
    if by_acct:
        with ThreadPoolExecutor(max_workers=len(by_acct)) as ex:
            futs = {
                ex.submit(aws.terminate, ids, accounts.get(acct)): acct
                for acct, ids in by_acct.items()
            }
            for f in as_completed(futs):
                acct = futs[f]
                try:
                    f.result()
                    succeeded.add(acct)
                except Exception:
                    logger.error(
                        f"[mlops][reap] terminate failed for account {acct}", exc_info=True
                    )

    killed: list[str] = []
    for r in rows:
        acct = r.get("account")
        if r.get("instance_id") and acct not in succeeded:
            continue  # alive VM whose account failed to terminate — retry next sweep
        db.table("mlops_vms").update({"status": "terminated"}).eq("id", r["id"]).execute()
        killed.append(r["id"])
        if acct:
            try:
                cleanup_tf_task.delay(r["challenge"], str(r["team_id"]), acct)
            except Exception:
                logger.error(
                    f"[mlops][reap] could not enqueue tf cleanup for vm {r['id']}",
                    exc_info=True,
                )
    return killed


@celery_app.task(bind=True)
def cleanup_tf_task(self, challenge: str, team_id: str, account_id: str):
    """Off-critical-path hygiene after a batch terminate: terraform destroy removes the
    now-orphaned SG + key pair and the per-team state. The instance is already gone, so
    this never gates vCPU capacity; failures are non-fatal (comp-end / clami backstop)."""
    infra.teardown_vm(challenge, team_id, account_id)


@celery_app.task(bind=True)
def provision_vm_task(self, vm_id: str):
    """Stamp out a team's VM and flip its row to running. On failure, reclaim the slot
    (delete the row + clean partial resources) so the team can relaunch."""
    db = get_sync_client()
    row = db.table("mlops_vms").select("*").eq("id", vm_id).single().execute().data
    challenge, team_id = row["challenge"], str(row["team_id"])

    account_id = row.get("account")
    if not account_id:
        # the launch RPC always stamps an account; a missing one means a corrupt row.
        _vm_stream(vm_id, status="error", message="Provisioning failed.", progress="0")
        _reclaim_failed_vm(db, row)
        raise RuntimeError(f"vm {vm_id} has no account assigned")

    try:
        _vm_stream(vm_id, status="provisioning", message="Provisioning your VM...", progress="20")
        out = infra.provision_vm(challenge, team_id, account_id)
        expires_at = _vm_expiry(challenge, db).isoformat()
        db.table("mlops_vms").update(
            {
                "instance_id": out["instance_id"],
                "endpoint_url": out["endpoint_url"],
                "public_ip": out["public_ip"],
                "ssh_private_key": out["ssh_private_key"],
                "status": "running",
                "expires_at": expires_at,
            }
        ).eq("id", vm_id).execute()
        logger.info(f"[mlops][vm {vm_id}] running: {out['endpoint_url']}")
        # the SSH key is never streamed (stays out of Redis) — the client fetches it
        # once from GET /mlops/vm on reaching 'running'.
        _vm_stream(
            vm_id,
            status="running",
            message="VM is ready.",
            progress="100",
            endpoint_url=out["endpoint_url"],
            public_ip=out["public_ip"],
            expires_at=expires_at,
        )
        return {"vm_id": vm_id, "status": "running"}
    except Exception as exc:
        logger.error(f"[mlops][vm {vm_id}] provision failed: {exc}", exc_info=True)
        _vm_stream(vm_id, status="error", message="Provisioning failed.", progress="0")
        _reclaim_failed_vm(db, row)
        raise
    finally:
        redis_client.expire(mlops_settings.vm_stream_key(vm_id), 3600)


@celery_app.task(bind=True)
def teardown_vm_task(self, vm_id: str):
    """Explicit single-VM teardown (admin / manual). The reaper handles TTL + end."""
    db = get_sync_client()
    row = db.table("mlops_vms").select("*").eq("id", vm_id).single().execute().data
    _teardown_row(db, row)
    logger.info(f"[mlops][vm {vm_id}] torn down")
    return {"vm_id": vm_id, "status": "terminated"}


@celery_app.task(bind=True)
def reap_expired_vms(self):
    """Tear down every VM whose challenge window has closed (expires_at = window close),
    and — once the competition ends — all remaining ones. Capacity-critical teardown goes
    through one parallel batch terminate per account so a whole window's fleet clears the
    vCPU quota inside the between-windows grace. Also reclaims rows stuck in 'provisioning'
    (lost task / dead worker) so a team isn't locked out."""
    db = get_sync_client()
    now = datetime.now(timezone.utc)
    end = mlops_settings.competition_window(now)["end"]
    comp_ended = end is not None and now >= end
    stale_before = now - timedelta(minutes=mlops_settings.provision_timeout_minutes)

    rows = (
        db.table("mlops_vms")
        .select("*")
        .not_.in_("status", ["terminated"])
        .execute()
        .data
    ) or []

    to_kill: list[dict] = []
    stuck: list[dict] = []
    for row in rows:
        expires_at = mlops_settings._parse_iso(row.get("expires_at"))
        if comp_ended or (expires_at is not None and now >= expires_at):
            to_kill.append(row)
            continue
        # a provision stuck past the worst-case provision time is dead — reclaim it
        created = mlops_settings._parse_iso(row.get("created_at"))
        if (
            row.get("status") == "provisioning"
            and created is not None
            and created < stale_before
        ):
            stuck.append(row)

    reaped = _batch_terminate(db, to_kill)

    reclaimed: list[str] = []
    for row in stuck:
        try:
            _reclaim_failed_vm(db, row)
            reclaimed.append(row["id"])
        except Exception:
            logger.error(
                f"[mlops][reap] reclaim failed for vm {row['id']}", exc_info=True
            )

    if reaped:
        logger.info(f"[mlops][reap] terminated {len(reaped)} vm(s)")
    if reclaimed:
        logger.info(f"[mlops][reap] reclaimed {len(reclaimed)} stuck vm(s)")
    return {"reaped": reaped, "reclaimed": reclaimed}
