"""boto3 side of provisioning: read-and-wait only (Terraform owns create/destroy).

- readiness waiters (status-OK, not merely "running")
- live status/IP queries
- expiry detection for the reaper (by TTL tag + launch time)
"""

import boto3

from app.src.mlops.shared.infra.accounts import Account
from app.src.mlops.shared.settings import mlops_settings
from app.utils.logger import get_logger

logger = get_logger(__name__)


def _ec2(account: Account | None = None):
    """EC2 client for a specific account. account=None falls back to the ambient
    credential chain (used only by tests that stub this out)."""
    creds = account.boto_creds if account else {}
    return boto3.client("ec2", region_name=mlops_settings.aws_region, **creds)


def wait_until_ready(instance_id: str, account: Account | None = None) -> None:
    """Block until the OS is actually reachable, not just 'running'."""
    waiter = _ec2(account).get_waiter("instance_status_ok")
    logger.info("[mlops][aws] waiting for status-ok: %s", instance_id)
    waiter.wait(InstanceIds=[instance_id])


def disable_imds(instance_id: str, account: Account | None = None) -> None:
    """Turn the metadata endpoint OFF at the AWS layer — root-proof and irreversible
    from the guest (re-enabling needs ec2 creds the box doesn't have). Call it only
    AFTER cloud-init has injected the SSH key (i.e. post status-ok); from then on
    nothing on the box, root or otherwise, can read 169.254.169.254."""
    _ec2(account).modify_instance_metadata_options(
        InstanceId=instance_id, HttpEndpoint="disabled"
    )
    logger.info("[mlops][aws] IMDS endpoint disabled on %s", instance_id)


def describe(instance_id: str, account: Account | None = None) -> dict:
    res = _ec2(account).describe_instances(InstanceIds=[instance_id])
    inst = res["Reservations"][0]["Instances"][0]
    return {
        "state": inst["State"]["Name"],
        "public_ip": inst.get("PublicIpAddress"),
        "private_ip": inst.get("PrivateIpAddress"),
    }


def terminate(instance_ids: list[str], account: Account | None = None) -> None:
    """Kill instances directly by id — no terraform/state needed, so this also reaps
    orphans whose DB row or tf state is gone. EBS dies with them (delete_on_termination)."""
    if not instance_ids:
        return
    _ec2(account).terminate_instances(InstanceIds=instance_ids)
    logger.info("[mlops][aws] terminated %s", instance_ids)


def find_expired(
    account: Account | None = None,
    closed_challenges: set[str] | None = None,
    include_all: bool = False,
) -> list[dict]:
    """Live mlops VMs in one account whose challenge window has closed (or all of them
    when include_all, for the competition-end sweep). Tag-based, so it catches orphans
    with no DB row too — the backstop to the DB-driven reaper. Callers sweep every
    account. `closed_challenges` are underscore slugs (e.g. 'serve_sla'); the instance
    Challenge tag uses hyphens, so we normalize. Returns [{instance_id, team_id}]."""
    closed = closed_challenges or set()
    filters = [
        {"Name": "tag:Project", "Values": ["evalda"]},
        {"Name": "tag:Component", "Values": ["mlops"]},
        {"Name": "tag:ManagedBy", "Values": ["terraform"]},
        {"Name": "instance-state-name", "Values": ["pending", "running"]},
    ]

    expired: list[dict] = []
    for res in _ec2(account).describe_instances(Filters=filters)["Reservations"]:
        for inst in res["Instances"]:
            tags = {t["Key"]: t["Value"] for t in inst.get("Tags", [])}
            challenge = (tags.get("Challenge") or "").replace("-", "_")
            if include_all or challenge in closed:
                expired.append(
                    {"instance_id": inst["InstanceId"], "team_id": tags.get("TeamId")}
                )
    return expired
