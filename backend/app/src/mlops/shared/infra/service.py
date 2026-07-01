"""Provisioning facade: the one entry point the backend calls.

provision_vm() blocks on a readiness wait (a minute+), so callers must run it off any
request's critical path — from a worker/background job, never inline in a route.
"""

from app.src.mlops.shared.infra import accounts, aws, keys, manifest, terraform
from app.src.mlops.shared.settings import mlops_settings
from app.utils.logger import get_logger

logger = get_logger(__name__)


def _resolve_account(account_id: str):
    account = accounts.get(account_id)
    if account is None:
        raise RuntimeError(f"unknown AWS account {account_id!r} — check the env config")
    if not account.vpc_id or not account.subnet_id:
        raise RuntimeError(
            f"account {account_id} missing MLOPS_VPC_ID/MLOPS_SUBNET_ID for its suffix"
        )
    return account


def provision_vm(
    challenge: str, team_id: str, account_id: str, participant_cidr: str = "0.0.0.0/0"
) -> dict:
    """Stamp out one VM for a team in a specific account and wait until it's reachable.

    We generate the SSH keypair and return the private key for the backend
    to store and hand the participant. Inputs are team + challenge + the chosen
    account; SSH is open to participant_cidr (default any source, key-only auth).

    Returns {endpoint_url, instance_id, public_ip, ssh_user, ssh_private_key,
    ssh_command} — endpoint_url is the VM's PUBLIC ip:port (cross-account: no shared
    private network), reachable only from backend_cidr; ssh_private_key must not be logged.
    """
    account = _resolve_account(account_id)
    keypair = keys.generate_keypair()
    tf_vars = {
        "region": mlops_settings.aws_region,
        "ami_id": manifest.latest_ami(challenge, account_id),
        "instance_type": mlops_settings.instance_type,
        "team_id": team_id,
        "public_key": keypair.public_openssh,
        "participant_cidr": participant_cidr,
        "serve_port": mlops_settings.serve_port,
        "ttl_hours": mlops_settings.vm_ttl_hours,
        "vpc_id": account.vpc_id,
        "subnet_id": account.subnet_id,
        "backend_cidr": mlops_settings.backend_cidr,
    }

    logger.info(
        "[mlops][infra] provisioning %s for team %s on account %s",
        challenge, team_id, account_id,
    )
    out = terraform.apply(challenge, team_id, tf_vars, account)
    aws.wait_until_ready(out["instance_id"], account)
    # cloud-init has the key now; kill IMDS at the AWS layer before anyone gets access.
    aws.disable_imds(out["instance_id"], account)
    logger.info("[mlops][infra] %s ready: %s", team_id, out["endpoint_url"])
    return {
        "endpoint_url": out["endpoint_url"],
        "instance_id": out["instance_id"],
        "public_ip": out["public_ip"],
        "ssh_user": "ubuntu",
        "ssh_private_key": keypair.private_openssh,
        "ssh_command": f"ssh -i <key.pem> ubuntu@{out['public_ip']}",
    }


def teardown_vm(challenge: str, team_id: str, account_id: str | None) -> None:
    """Destroy a team's VM. account_id is None for a row that never got provisioned
    (no resources, no tf state) — destroy is a noop in that case."""
    logger.info("[mlops][infra] tearing down %s for team %s", challenge, team_id)
    terraform.destroy(challenge, team_id, accounts.get(account_id))
