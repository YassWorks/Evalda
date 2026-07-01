"""Read the latest baked AMI id from a Packer manifest.

The manifest is the build->deploy handoff: `packer build` writes it, provisioning
reads it. This keeps Terraform generic — it just consumes "an image id".
"""

import json
from pathlib import Path

from app.src.mlops.shared.settings import mlops_settings


def latest_ami(challenge: str, account_id: str = "1") -> str:
    # AMIs don't cross accounts, so the id is resolved per account from that
    # account's manifest.
    path: Path = mlops_settings.packer_manifest(challenge, account_id)
    if not path.exists():
        raise FileNotFoundError(
            f"no Packer manifest for {challenge} (account {account_id}) at {path} "
            "— build the AMI in that account first"
        )
    data = json.loads(path.read_text())
    builds = data.get("builds", [])
    if not builds:
        raise ValueError(f"Packer manifest {path} has no builds")

    # last_run_uuid points at the most recent build entry.
    last = data.get("last_run_uuid")
    entry = next((b for b in builds if b.get("packer_run_uuid") == last), builds[-1])

    # artifact_id looks like "eu-west-1:ami-0123abcd"; take the ami id.
    return entry["artifact_id"].split(":")[-1]
